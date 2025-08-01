import uuid
import random
import json
import csv
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.views import redirect_to_login
from django.http import (
    HttpResponseForbidden,
    JsonResponse,
    HttpResponseBadRequest,
    HttpResponse,
)
from django.urls import reverse
from django.utils.dateparse import parse_date
from django.contrib.auth.decorators import login_required, user_passes_test
from django.views.decorators.csrf import csrf_exempt
from .models import Agent
from .forms import AgentForm
from .models import Personality
from .forms import PersonalityForm
from .models import Chat, Message, AgentStep
from .utils import run_pipeline


def _is_admin(user):
    """Check if the current user is marked as admin."""
    return getattr(user, "is_admin", False)


def landing_page(request):
    """Display a simple landing page with a start button."""
    return render(request, 'core/landing.html')


@login_required(login_url='login')
@user_passes_test(_is_admin, login_url='login')
def admin_home(request):
    """Display main links for the admin panel."""
    context = {
        'features_desc': (
            'Use this section to manage agents, personalities, inspect the '
            'chat database and run debug chats.'
        )
    }
    return render(request, 'core/admin/home.html', context)


@login_required(login_url='login')
@user_passes_test(_is_admin, login_url='login')
def chat_database(request):
    """List chats with optional filtering by personality and date range."""
    chats = Chat.objects.select_related('personality').all()

    personality_id_str = request.GET.get('personality')
    start_date_str = request.GET.get('start_date')
    end_date_str = request.GET.get('end_date')

    personality_id = None
    if personality_id_str not in (None, '', 'None'):
        try:
            personality_id = int(personality_id_str)
        except (ValueError, TypeError):
            personality_id = None

    if personality_id is not None:
        chats = chats.filter(personality_id=personality_id)

    if start_date_str:
        start_date = parse_date(start_date_str)
        if start_date:
            chats = chats.filter(created_at__date__gte=start_date)

    if end_date_str:
        end_date = parse_date(end_date_str)
        if end_date:
            chats = chats.filter(created_at__date__lte=end_date)

    chats = chats.order_by('-created_at')
    personalities = Personality.objects.all()
    context = {
        'chats': chats,
        'personalities': personalities,
        'selected_personality': personality_id_str or '',
        'start_date': start_date_str,
        'end_date': end_date_str,
    }
    return render(request, 'core/admin/database/list.html', context)


@login_required(login_url='login')
@user_passes_test(_is_admin, login_url='login')
def chat_export_csv(request):
    """Export filtered chats as CSV."""
    chats = Chat.objects.select_related('personality').all()

    personality_id_str = request.GET.get('personality')
    start_date_str = request.GET.get('start_date')
    end_date_str = request.GET.get('end_date')

    personality_id = None
    if personality_id_str not in (None, '', 'None'):
        try:
            personality_id = int(personality_id_str)
        except (ValueError, TypeError):
            personality_id = None

    if personality_id is not None:
        chats = chats.filter(personality_id=personality_id)

    if start_date_str:
        start_date = parse_date(start_date_str)
        if start_date:
            chats = chats.filter(created_at__date__gte=start_date)

    if end_date_str:
        end_date = parse_date(end_date_str)
        if end_date:
            chats = chats.filter(created_at__date__lte=end_date)

    chats = chats.order_by('-created_at')

    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="chats.csv"'

    writer = csv.writer(response)
    writer.writerow([
        'Chat ID',
        'Created At',
        'Personality',
        'Summary',
        'Sender',
        'Message Timestamp',
        'Message',
    ])
    for c in chats:
        messages = c.messages.order_by('timestamp')
        for m in messages:
            writer.writerow([
                c.chat_id,
                c.created_at.isoformat(),
                c.personality.name if c.personality else '',
                c.summary,
                m.sender,
                m.timestamp.isoformat(),
                m.content,
            ])

    return response


@login_required(login_url='login')
@user_passes_test(_is_admin, login_url='login')
def chat_detail(request, chat_id):
    chat = get_object_or_404(Chat, chat_id=chat_id)
    messages = chat.messages.order_by('timestamp')
    steps = chat.agent_steps.order_by('timestamp')
    return render(request, 'core/admin/database/detail.html', {
        'chat': chat,
        'messages': messages,
        'steps': steps
    })


@login_required(login_url='login')
@user_passes_test(_is_admin, login_url='login')
def personality_list(request):
    personalities = Personality.objects.all()
    return render(request, 'core/admin/personalities/list.html', {'personalities': personalities})


@login_required(login_url='login')
@user_passes_test(_is_admin, login_url='login')
def personality_add(request):
    form = PersonalityForm(request.POST or None)
    if form.is_valid():
        form.save()
        return redirect('personality_list')
    return render(
        request,
        'core/admin/personalities/form.html',
        {'form': form, 'is_edit': False},
    )


@login_required(login_url='login')
@user_passes_test(_is_admin, login_url='login')
def personality_edit(request, personality_id):
    personality = get_object_or_404(Personality, pk=personality_id)
    form = PersonalityForm(request.POST or None, instance=personality)
    if form.is_valid():
        form.save()
        return redirect('personality_list')
    return render(request, 'core/admin/personalities/form.html', {'form': form, 'is_edit': True})


@login_required(login_url='login')
@user_passes_test(_is_admin, login_url='login')
def personality_delete(request, personality_id):
    """Delete a personality after confirmation."""
    personality = get_object_or_404(Personality, pk=personality_id)
    if request.method == 'POST':
        personality.delete()
        return redirect('personality_list')
    return render(
        request,
        'core/admin/personalities/confirm_delete.html',
        {'personality': personality},
    )


@login_required(login_url='login')
@user_passes_test(_is_admin, login_url='login')
def personality_toggle(request, personality_id):
    """Toggle the active status of a personality."""
    if request.method == 'POST':
        personality = get_object_or_404(Personality, pk=personality_id)
        personality.is_active = not personality.is_active
        personality.save()
    return redirect('personality_list')


@login_required(login_url='login')
@user_passes_test(_is_admin, login_url='login')
def agent_list(request):
    agents = Agent.objects.all()
    return render(request, 'core/admin/agents/list.html', {'agents': agents})


@login_required(login_url='login')
@user_passes_test(_is_admin, login_url='login')
def agent_order_update(request):
    """Save new ordering for agents sent from the list page."""
    if request.method == 'POST':
        order = request.POST.get('order', '')
        ids = [int(pk) for pk in order.split(',') if pk]
        for idx, agent_id in enumerate(ids):
            Agent.objects.filter(pk=agent_id).update(order=idx)
    return redirect('agent_list')


@login_required(login_url='login')
@user_passes_test(_is_admin, login_url='login')
def agent_add(request):
    if request.method == 'POST':
        form = AgentForm(request.POST)
        if form.is_valid():
            agent = form.save(commit=False)
            agent.is_active = True
            agent.order = Agent.objects.count()
            agent.save()
            return redirect('agent_list')
    else:
        form = AgentForm()
    return render(request, 'core/admin/agents/form.html', {'form': form, 'is_edit': False})


@login_required(login_url='login')
@user_passes_test(_is_admin, login_url='login')
def agent_edit(request, agent_id):
    agent = get_object_or_404(Agent, pk=agent_id)
    if request.method == 'POST':
        form = AgentForm(request.POST, instance=agent)
        if form.is_valid():
            form.save()
            return redirect('agent_list')
    else:
        form = AgentForm(instance=agent)
    return render(request, 'core/admin/agents/form.html', {'form': form, 'is_edit': True})


@login_required(login_url='login')
@user_passes_test(_is_admin, login_url='login')
def agent_toggle(request, agent_id):
    """Toggle the active status of an agent."""
    if request.method == 'POST':
        agent = get_object_or_404(Agent, pk=agent_id)
        agent.is_active = not agent.is_active
        agent.save()
    return redirect('agent_list')


@login_required(login_url='login')
@user_passes_test(_is_admin, login_url='login')
def agent_delete(request, agent_id):
    """Delete an agent after confirmation."""
    agent = get_object_or_404(Agent, pk=agent_id)
    if request.method == 'POST':
        agent.delete()
        return redirect('agent_list')
    return render(
        request,
        'core/admin/agents/confirm_delete.html',
        {'agent': agent},
    )


def user_chat(request, chat_id):
    chat = get_object_or_404(Chat, chat_id=chat_id)

    if chat.user is not None:
        if not request.user.is_authenticated:
            return redirect_to_login(request.path)
        if request.user != chat.user and not _is_admin(request.user):
            return HttpResponseForbidden()

    if request.method == 'POST':
        msg = request.POST.get('message')
        if msg:
            Message.objects.create(
                chat=chat,
                sender='user',
                content=msg
            )
            # Run the agent pipeline and use its output as the bot reply
            bot_reply = run_pipeline(chat, msg)
            Message.objects.create(
                chat=chat,
                sender='bot',
                content=bot_reply
            )
        return redirect('user_chat', chat_id=chat.chat_id)

    messages = chat.messages.order_by('timestamp')
    return render(request, 'core/chat.html', {
        'chat': chat,
        'messages': messages
    })


def start_user_chat(request):
    personalities = Personality.objects.filter(is_active=True)

    if not personalities.exists():
        return render(request, 'core/error.html', {'error': 'No active personalities found.'})

    personality = random.choice(personalities)
    new_chat = Chat.objects.create(
        chat_id=str(uuid.uuid4())[:8],
        user=request.user if request.user.is_authenticated else None,
        personality=personality
    )
    return redirect('user_chat', chat_id=new_chat.chat_id)


@login_required(login_url='login')
@user_passes_test(_is_admin, login_url='login')
def debug_chat(request):
    """Debug chat view showing agent pipeline outputs."""
    chat_id = request.GET.get('chat_id')

    if chat_id:
        chat = get_object_or_404(Chat, chat_id=chat_id)

        if request.method == 'POST':
            msg = request.POST.get('message')
            if msg:
                Message.objects.create(
                    chat=chat,
                    sender='user',
                    content=msg
                )
                bot_reply = run_pipeline(chat, msg)
                Message.objects.create(
                    chat=chat,
                    sender='bot',
                    content=bot_reply
                )
            return redirect(f"{reverse('debug_chat')}?chat_id={chat.chat_id}")

        messages = list(chat.messages.all())
        steps = list(chat.agent_steps.all())
        events = sorted(messages + steps, key=lambda x: x.timestamp)
        return render(request, 'core/admin/debug_chat.html', {
            'chat': chat,
            'events': events,
        })

    # Starting state: choose personality and show agent chain
    personalities = Personality.objects.filter(is_active=True)
    # Display active agents according to their configured order. Including
    # ``id`` ensures a stable ordering if any agents share the same value.
    agents = Agent.objects.filter(is_active=True).order_by('order', 'id')

    if request.method == 'POST':
        personality_id = request.POST.get('personality')
        if personality_id and request.user.is_authenticated and _is_admin(request.user):
            personality = get_object_or_404(Personality, pk=personality_id)
        else:
            personality = random.choice(personalities)
        new_chat = Chat.objects.create(
            chat_id=str(uuid.uuid4())[:8],
            user=request.user if request.user.is_authenticated else None,
            personality=personality
        )
        return redirect(f"{reverse('debug_chat')}?chat_id={new_chat.chat_id}")

    return render(request, 'core/admin/debug_chat.html', {
        'personalities': personalities,
        'agents': agents,
        'chat': None,
    })


@csrf_exempt
def api_start_chat(request):
    """API endpoint to create a new chat and return its ID."""
    if request.method != 'POST':
        return HttpResponseBadRequest('POST required')

    personalities = Personality.objects.filter(is_active=True)
    if not personalities.exists():
        return JsonResponse({'error': 'No active personalities found.'}, status=400)

    personality = random.choice(personalities)
    chat = Chat.objects.create(
        chat_id=str(uuid.uuid4())[:8],
        personality=personality,
        user=None,
    )
    return JsonResponse({'chat_id': chat.chat_id})


@csrf_exempt
def api_chat(request, chat_id):
    """API endpoint to post a message and receive the bot reply."""
    if request.method != 'POST':
        return HttpResponseBadRequest('POST required')

    chat = get_object_or_404(Chat, chat_id=chat_id)
    try:
        payload = json.loads(request.body.decode('utf-8'))
    except Exception:
        payload = {}

    msg = payload.get('message')
    if not msg:
        return HttpResponseBadRequest('Missing message')

    Message.objects.create(chat=chat, sender='user', content=msg)
    bot_reply = run_pipeline(chat, msg)
    Message.objects.create(chat=chat, sender='bot', content=bot_reply)
    return JsonResponse({'reply': bot_reply})
