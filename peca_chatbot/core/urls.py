from django.urls import path
from django.contrib.auth import views as auth_views
from . import views
from .forms import LoginForm

urlpatterns = [
    path('', views.landing_page, name='home'),
    path(
        'login/',
        auth_views.LoginView.as_view(
            template_name='core/login.html',
            authentication_form=LoginForm,
        ),
        name='login',
    ),
    path('logout/', auth_views.LogoutView.as_view(next_page='login'), name='logout'),
    path('chat/<str:chat_id>/', views.user_chat, name='user_chat'),
    path('start/', views.start_user_chat, name='start_chat'),

    # Admin views
    path('admin-panel/', views.admin_home, name='admin_home'),
    path('admin-panel/agents/', views.agent_list, name='agent_list'),
    path('admin-panel/agents/order/', views.agent_order_update, name='agent_order_update'),
    path('admin-panel/agents/add/', views.agent_add, name='agent_add'),
    path('admin-panel/agents/edit/<int:agent_id>/', views.agent_edit, name='agent_edit'),
    path('admin-panel/agents/toggle/<int:agent_id>/', views.agent_toggle, name='agent_toggle'),
    path('admin-panel/agents/delete/<int:agent_id>/', views.agent_delete, name='agent_delete'),

    path('admin-panel/personalities/', views.personality_list, name='personality_list'),
    path('admin-panel/personalities/add/', views.personality_add, name='personality_add'),
    path('admin-panel/personalities/edit/<int:personality_id>/', views.personality_edit, name='personality_edit'),
    path('admin-panel/personalities/delete/<int:personality_id>/', views.personality_delete, name='personality_delete'),
    path('admin-panel/personalities/toggle/<int:personality_id>/', views.personality_toggle, name='personality_toggle'),

    path('admin-panel/database/', views.chat_database, name='chat_database'),
    path('admin-panel/database/export/', views.chat_export_csv, name='chat_export_csv'),
    path('admin-panel/database/view/<str:chat_id>/', views.chat_detail, name='chat_detail'),
    path('debug-chat/', views.debug_chat, name='debug_chat'),

    # API endpoints
    path('api/start/', views.api_start_chat, name='api_start_chat'),
    path('api/chat/<str:chat_id>/', views.api_chat, name='api_chat'),
]
