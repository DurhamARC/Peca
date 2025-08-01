from django.test import TestCase, Client
import json
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.utils import timezone
from datetime import timezone as dt_timezone
from unittest.mock import patch, Mock

from .models import Personality, Chat, Message, Agent, AgentStep
from .utils import run_pipeline


class ChatMessageTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.personality = Personality.objects.create(name="Test", prompt="Hi")

    def test_start_chat_creates_chat(self):
        response = self.client.get(reverse('start_chat'))
        self.assertEqual(Chat.objects.count(), 1)
        chat = Chat.objects.first()
        self.assertEqual(chat.personality, self.personality)
        self.assertRedirects(response, reverse('user_chat', args=[chat.chat_id]))

    @patch('core.views.run_pipeline', return_value='ignored')
    def test_post_message_creates_messages(self, mock_run):
        chat = Chat.objects.create(chat_id='abcd', personality=self.personality)
        response = self.client.post(reverse('user_chat', args=[chat.chat_id]), {'message': 'hello'})
        self.assertRedirects(response, reverse('user_chat', args=[chat.chat_id]))
        msgs = list(Message.objects.filter(chat=chat).order_by('timestamp'))
        self.assertEqual(len(msgs), 2)
        self.assertEqual(msgs[0].sender, 'user')
        self.assertEqual(msgs[0].content, 'hello')
        self.assertEqual(msgs[1].sender, 'bot')
        self.assertEqual(msgs[1].content, 'ignored')
        mock_run.assert_called_once_with(chat, 'hello')


class AdminAccessTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_user(username='admin', password='pass', is_admin=True)
        self.user = User.objects.create_user(username='user', password='pass', is_admin=False)
        self.client = Client()
        self.urls = [
            reverse('admin_home'),
            reverse('agent_list'),
            reverse('chat_database'),
            reverse('debug_chat'),
        ]

    def _assert_redirect_to_login(self, response, url):
        login_url = reverse('login')
        self.assertRedirects(response, f'{login_url}?next={url}')

    def test_access_denied_for_anonymous(self):
        for url in self.urls:
            resp = self.client.get(url)
            self._assert_redirect_to_login(resp, url)

    def test_access_denied_for_non_admin_user(self):
        self.client.login(username='user', password='pass')
        for url in self.urls:
            resp = self.client.get(url)
            self._assert_redirect_to_login(resp, url)

    def test_access_allowed_for_admin(self):
        self.client.login(username='admin', password='pass')
        for url in self.urls:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200)


class AgentPipelineTests(TestCase):
    def setUp(self):
        self.personality = Personality.objects.create(name='Pipe', prompt='P')
        self.chat = Chat.objects.create(chat_id='pipechat', personality=self.personality)
        Agent.objects.create(name='A1', description='', prompt='Prompt1', llm_api='api1', order=0)
        Agent.objects.create(name='A2', description='', prompt='Prompt2', llm_api='api2', order=1)

    @patch('core.utils.get_llm_client')
    def test_run_pipeline_records_steps(self, mock_get):
        mock_client = Mock()
        mock_client.generate.side_effect = ['out1', 'out2']
        mock_get.return_value = mock_client
        result = run_pipeline(self.chat, 'hello')
        self.assertEqual(result, 'out2')
        self.assertEqual(mock_client.generate.call_count, 2)
        mock_get.assert_any_call('api1')
        mock_get.assert_any_call('api2')
        mock_client.generate.assert_any_call('Prompt1\n\nP\n\nUser: hello')
        mock_client.generate.assert_any_call('Prompt2\n\nUser: hello\nA1: out1')
        steps = list(AgentStep.objects.filter(chat=self.chat).order_by('timestamp'))
        self.assertEqual(len(steps), 2)
        self.assertEqual(steps[0].input_text, 'User: hello')
        self.assertEqual(steps[0].prompt_used, 'Prompt1\n\nP\n\nUser: hello')
        self.assertEqual(steps[0].output_text, 'out1')
        self.assertEqual(steps[1].input_text, 'User: hello\nA1: out1')
        self.assertEqual(steps[1].prompt_used, 'Prompt2\n\nUser: hello\nA1: out1')
        self.assertEqual(steps[1].output_text, 'out2')

    @patch('core.utils.get_llm_client')
    def test_run_pipeline_updates_summary(self, mock_get):
        mock_client = Mock()
        mock_client.generate.side_effect = ['out1', 'summary']
        mock_get.return_value = mock_client
        result = run_pipeline(self.chat, 'hi')
        self.assertEqual(result, 'summary')
        self.chat.refresh_from_db()
        self.assertEqual(self.chat.summary, 'summary')


class AgentStepModelTests(TestCase):
    def test_str_handles_none_agent(self):
        personality = Personality.objects.create(name='Per', prompt='pr')
        chat = Chat.objects.create(chat_id='cid', personality=personality)
        step = AgentStep.objects.create(
            chat=chat,
            agent=None,
            input_text='hi',
            prompt_used='prompt',
            output_text='out',
        )
        expected = f"Step: Unknown agent at {step.timestamp}"
        self.assertEqual(str(step), expected)


class ChatAccessTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(username='owner', password='pass')
        self.other = User.objects.create_user(username='other', password='pass')
        self.personality = Personality.objects.create(name='Access', prompt='p')
        self.chat = Chat.objects.create(chat_id='chat123', personality=self.personality, user=self.owner)
        self.client = Client()

    def test_other_user_cannot_access_chat(self):
        self.client.login(username='other', password='pass')
        resp = self.client.get(reverse('user_chat', args=[self.chat.chat_id]))
        self.assertEqual(resp.status_code, 403)

    def test_anonymous_redirected_to_login(self):
        url = reverse('user_chat', args=[self.chat.chat_id])
        resp = self.client.get(url)
        login_url = reverse('login')
        self.assertRedirects(resp, f'{login_url}?next={url}')


class ChatDatabaseFilterTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_user(username='admin', password='pass', is_admin=True)
        self.client = Client()
        self.p1 = Personality.objects.create(name='P1', prompt='p1')
        self.p2 = Personality.objects.create(name='P2', prompt='p2')

        c1 = Chat.objects.create(chat_id='c1', personality=self.p1)
        c2 = Chat.objects.create(chat_id='c2', personality=self.p2)

        Chat.objects.filter(pk=c1.pk).update(created_at=timezone.datetime(2023, 5, 1, tzinfo=dt_timezone.utc))
        Chat.objects.filter(pk=c2.pk).update(created_at=timezone.datetime(2023, 6, 1, tzinfo=dt_timezone.utc))

        self.client.login(username='admin', password='pass')

    def _get(self, **params):
        url = reverse('chat_database')
        return self.client.get(url, params)

    def test_filter_by_personality(self):
        resp = self._get(personality=str(self.p1.id))
        chats = resp.context['chats']
        self.assertEqual(list(chats), list(Chat.objects.filter(personality=self.p1)))

    def test_filter_by_date_range(self):
        resp = self._get(start_date='2023-05-15', end_date='2023-06-15')
        chats = resp.context['chats']
        expected = Chat.objects.filter(created_at__date__gte=timezone.datetime(2023, 5, 15).date(),
                                       created_at__date__lte=timezone.datetime(2023, 6, 15).date())
        self.assertEqual(list(chats), list(expected))

    def test_export_csv_returns_file(self):
        url = reverse('chat_export_csv')
        chat = Chat.objects.get(chat_id='c1')
        Message.objects.create(chat=chat, sender='user', content='hi')
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp['Content-Type'], 'text/csv')
        csv_text = resp.content.decode('utf-8')
        lines = csv_text.splitlines()
        self.assertTrue(lines[0].startswith('Chat ID,Created At'))
        self.assertTrue('hi' in csv_text)


class ChatDetailViewTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_user(username='admin', password='pass', is_admin=True)
        self.client = Client()
        self.personality = Personality.objects.create(name='Sum', prompt='p')
        self.chat = Chat.objects.create(chat_id='det1', personality=self.personality, summary='summary text')
        self.client.login(username='admin', password='pass')

    def test_summary_displayed_in_detail(self):
        url = reverse('chat_detail', args=[self.chat.chat_id])
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'summary text')


class LandingAndDebugPageTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_user(username='admin', password='pass', is_admin=True)
        Personality.objects.create(name='L', prompt='p')
        self.client = Client()

    def test_homepage_loads(self):
        resp = self.client.get(reverse('home'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Start Chatting')

    def test_debug_chat_dropdown_for_admin(self):
        self.client.login(username='admin', password='pass')
        resp = self.client.get(reverse('debug_chat'))
        self.assertContains(resp, '<select', html=False)

    def test_debug_chat_redirects_for_anonymous(self):
        url = reverse('debug_chat')
        resp = self.client.get(url)
        login_url = reverse('login')
        self.assertRedirects(resp, f'{login_url}?next={url}')



class ApiChatTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.personality = Personality.objects.create(name='API', prompt='hello')
        self.chat = Chat.objects.create(chat_id='api1', personality=self.personality)

    @patch('core.views.run_pipeline', return_value='world')
    def test_api_chat_returns_reply(self, mock_run):
        url = reverse('api_chat', args=[self.chat.chat_id])
        resp = self.client.post(url, data=json.dumps({'message': 'hi'}), content_type='application/json')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json(), {'reply': 'world'})
        mock_run.assert_called_once_with(self.chat, 'hi')

    def test_api_start_chat_creates_chat(self):
        url = reverse('api_start_chat')
        resp = self.client.post(url)
        self.assertEqual(resp.status_code, 200)
        chat_id = resp.json()['chat_id']
        self.assertTrue(Chat.objects.filter(chat_id=chat_id).exists())


class PersonalityAdminFormTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_user(
            username='admin', password='pass', is_admin=True
        )
        self.client = Client()
        self.client.login(username='admin', password='pass')

    def test_add_personality_inactive(self):
        url = reverse('personality_add')
        resp = self.client.post(url, {
            'name': 'NewP',
            'prompt': 'pr',
            # omit is_active to create inactive personality
        })
        self.assertRedirects(resp, reverse('personality_list'))
        p = Personality.objects.get(name='NewP')
        self.assertFalse(p.is_active)

    def test_edit_personality_toggle_active(self):
        p = Personality.objects.create(name='Old', prompt='p', is_active=False)
        url = reverse('personality_edit', args=[p.id])
        resp = self.client.post(url, {
            'name': 'Old',
            'prompt': 'p',
            'is_active': 'on',
        })
        self.assertRedirects(resp, reverse('personality_list'))
        p.refresh_from_db()
        self.assertTrue(p.is_active)


class AgentOrderingTests(TestCase):
    """Verify agent order changes propagate to debug chat."""

    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_user(
            username='admin', password='pass', is_admin=True
        )
        self.client = Client()
        self.client.login(username='admin', password='pass')

        self.personality = Personality.objects.create(name='P', prompt='pr')
        self.a1 = Agent.objects.create(name='A1', description='', prompt='1', llm_api='openai', order=0)
        self.a2 = Agent.objects.create(name='A2', description='', prompt='2', llm_api='openai', order=1)
        self.a3 = Agent.objects.create(name='A3', description='', prompt='3', llm_api='openai', order=2)

    def test_debug_chat_uses_updated_order(self):
        order = f"{self.a3.id},{self.a1.id},{self.a2.id}"
        self.client.post(reverse('agent_order_update'), {'order': order})

        resp = self.client.get(reverse('debug_chat'))
        agents = list(resp.context['agents'])
        self.assertEqual([a.id for a in agents], [self.a3.id, self.a1.id, self.a2.id])

    def test_agent_list_shows_saved_order(self):
        """Ordering persists when returning to the list page."""
        new_order = f"{self.a2.id},{self.a3.id},{self.a1.id}"
        self.client.post(reverse('agent_order_update'), {'order': new_order})

        resp = self.client.get(reverse('agent_list'))
        agents = list(resp.context['agents'])
        self.assertEqual([a.id for a in agents], [self.a2.id, self.a3.id, self.a1.id])


class UtilityFunctionTests(TestCase):
    """Tests for helper functions in utils.py."""

    def setUp(self):
        self.personality = Personality.objects.create(name="U", prompt="p")
        self.chat = Chat.objects.create(chat_id="util", personality=self.personality)

    def test_chat_history_formats_messages(self):
        Message.objects.create(chat=self.chat, sender="user", content="hi")
        Message.objects.create(chat=self.chat, sender="bot", content="there")
        from .utils import _chat_history
        history = _chat_history(self.chat)
        self.assertEqual(history, "User: hi\nBot: there")

    def test_get_llm_client_fallback(self):
        from .utils import get_llm_client
        client = get_llm_client("unknown")
        reply = client.generate("test")
        self.assertIn("unknown response to: test", reply)

