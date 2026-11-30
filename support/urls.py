from django.urls import path
from . import views

app_name = 'support'

urlpatterns = [
    # Виджет чата (для пользователей)
    path('widget/', views.widget_html, name='widget'),
    path('messages/', views.get_messages, name='messages'),
    path('status/', views.get_session_status, name='status'),
    path('send/', views.send_message, name='send'),
    path('faq/select/', views.select_faq, name='select_faq'),
    path('request-manager/', views.request_manager, name='request_manager'),
    path('close/', views.close_session, name='close'),
    path('new/', views.new_session, name='new_session'),
    
    # API для Telegram бота (защищено секретным ключом)
    # Примечание: пути без trailing slash - бот обращается без него
    path('api/bot/accept', views.bot_accept_session, name='bot_accept'),
    path('api/bot/send', views.bot_send_message, name='bot_send'),
    path('api/bot/close', views.bot_close_session, name='bot_close'),
    path('api/bot/messages', views.bot_get_messages, name='bot_messages'),
    path('api/bot/register', views.bot_register_manager, name='bot_register'),
    path('api/bot/add-manager', views.bot_add_manager, name='bot_add_manager'),
    path('api/bot/managers', views.bot_list_managers, name='bot_managers'),
    path('telegram-webhook/', views.telegram_webhook, name='telegram_webhook'),
]
