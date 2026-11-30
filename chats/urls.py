from django.urls import path
from . import views

app_name = 'chats'

urlpatterns = [
    path('', views.chat_list, name='chat_list'),
    path('list-partial/', views.chat_list_partial, name='chat_list_partial'),
    path('<int:chat_id>/', views.chat_detail, name='chat_detail'),
    path('<int:chat_id>/send/', views.send_message, name='send_message'),
    path('<int:chat_id>/messages/', views.get_messages, name='get_messages'),
    path('<int:chat_id>/typing/', views.set_typing, name='set_typing'),
    path('<int:chat_id>/check-typing/', views.check_typing, name='check_typing'),
    path('<int:chat_id>/toggle-block/', views.toggle_block, name='toggle_block'),
    path('<int:chat_id>/report/', views.report_chat, name='report_chat'),
    path('<int:chat_id>/message/<int:message_id>/edit/', views.edit_message, name='edit_message'),
    path('<int:chat_id>/message/<int:message_id>/pin/', views.toggle_pin_message, name='toggle_pin_message'),
    path('<int:chat_id>/message/<int:message_id>/unpin/', views.unpin_message, name='unpin_message'),
    path('<int:chat_id>/message/<int:message_id>/react/', views.toggle_reaction, name='toggle_reaction'),
    path('<int:chat_id>/message/<int:message_id>/delete/', views.delete_message, name='delete_message'),
    path('<int:chat_id>/pinned/', views.get_pinned_messages, name='get_pinned_messages'),
    path('<int:chat_id>/delete/', views.delete_chat, name='delete_chat'),
    path('unread-count/', views.unread_count, name='unread_count'),
    path('unread-badge/', views.unread_badge, name='unread_badge'),
    path('start/<slug:product_slug>/', views.start_chat_with_owner, name='start_chat_with_owner'),
    path('from-deal/<int:deal_id>/', views.start_chat_from_deal, name='start_chat_from_deal'),  

]
