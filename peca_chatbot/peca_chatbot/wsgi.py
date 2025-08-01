"""
WSGI config for peca_chatbot project.

It exposes the WSGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/5.2/howto/deployment/wsgi/
"""

import os

from peca_chatbot.load_env import load_env

from django.core.wsgi import get_wsgi_application

load_env()
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'peca_chatbot.settings')

application = get_wsgi_application()
