#!/bin/bash

# Always run from the project directory containing manage.py
cd "$(dirname "$0")/.."

echo "📦 Creating virtual environment..."
python3 -m venv venv
source venv/bin/activate

echo "⬇️ Installing dependencies..."
pip install --upgrade pip
pip install -r requirements.txt

echo "⚙️ Setting up Django project environment..."
export DJANGO_SETTINGS_MODULE=peca_chatbot.settings

echo "🧱 Running migrations..."
python manage.py makemigrations
python manage.py migrate

echo "👤 Creating superuser (follow the prompt)..."
python manage.py createadmin

echo "🚀 Starting development server..."
python manage.py runserver
