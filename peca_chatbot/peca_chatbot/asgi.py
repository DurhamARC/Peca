"""
ASGI config for peca_chatbot project.

It exposes the ASGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/5.2/howto/deployment/asgi/
"""

import os

from peca_chatbot.load_env import load_env

from django.core.asgi import get_asgi_application

load_env()
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'peca_chatbot.settings')

application = get_asgi_application()
