from django.db import models
from django.contrib.auth.models import AbstractUser


class User(AbstractUser):
    is_admin = models.BooleanField(default=False)

    class Meta:
        swappable = 'AUTH_USER_MODEL'


class Personality(models.Model):
    name = models.CharField(max_length=100)
    prompt = models.TextField()
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name


class Agent(models.Model):
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    prompt = models.TextField()
    llm_api = models.CharField(max_length=100)  # e.g., 'OpenAI', 'Anthropic'
    is_active = models.BooleanField(default=True)
    order = models.PositiveIntegerField(default=0)  # used for ordering

    class Meta:
        ordering = ['order']

    def __str__(self):
        return self.name


class Chat(models.Model):
    chat_id = models.CharField(max_length=64, unique=True)
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    personality = models.ForeignKey(Personality, on_delete=models.SET_NULL, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    summary = models.TextField(blank=True)

    def __str__(self):
        return f"{self.chat_id} ({self.personality})"


class Message(models.Model):
    chat = models.ForeignKey(Chat, on_delete=models.CASCADE, related_name='messages')
    sender = models.CharField(max_length=10, choices=[('user', 'User'), ('bot', 'Bot')])
    content = models.TextField()
    timestamp = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.sender}: {self.content[:50]}"

    @property
    def model_name(self):
        """Return the class name for template checks."""
        return self.__class__.__name__


class AgentStep(models.Model):
    chat = models.ForeignKey(Chat, on_delete=models.CASCADE, related_name='agent_steps')
    agent = models.ForeignKey(Agent, on_delete=models.SET_NULL, null=True)
    input_text = models.TextField()
    prompt_used = models.TextField()
    output_text = models.TextField()
    timestamp = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        agent_name = self.agent.name if self.agent else "Unknown agent"
        return f"Step: {agent_name} at {self.timestamp}"

    @property
    def model_name(self):
        """Return the class name for template checks."""
        return self.__class__.__name__
