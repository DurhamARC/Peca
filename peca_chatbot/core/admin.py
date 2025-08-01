from django.contrib import admin
from .models import User, Personality, Agent, Chat, Message, AgentStep

admin.site.register(User)
admin.site.register(Personality)
admin.site.register(Agent)
admin.site.register(Chat)
admin.site.register(Message)
admin.site.register(AgentStep)
