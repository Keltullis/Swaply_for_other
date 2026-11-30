from django.urls import path
from . import views

app_name = 'moderator'

urlpatterns = [
    path('', views.moderator_dashboard, name='moderator_dashboard'),
    path('pending/', views.pending_listings, name='pending_listings'),
    path('approved/', views.approved_listings, name='approved_listings'),
    path('rejected/', views.rejected_listings, name='rejected_listings'),
    path('approve/<int:product_id>/', views.approve_listing, name='approve_listing'),
    path('reject/<int:product_id>/', views.reject_listing, name='reject_listing'),
    path('listing/<int:product_id>/', views.listing_detail, name='listing_detail'),
    path('disputes/', views.review_disputes, name='review_disputes'),
    path('disputes/approve/<int:dispute_id>/', views.approve_dispute, name='approve_dispute'),
    path('disputes/reject/<int:dispute_id>/', views.reject_dispute, name='reject_dispute'),
    path('chat-complaints/', views.chat_complaints, name='chat_complaints'),
    path('chat-complaints/review/<int:complaint_id>/', views.review_chat_complaint, name='review_chat_complaint'),
    path('chat-complaints/dismiss/<int:complaint_id>/', views.dismiss_chat_complaint, name='dismiss_chat_complaint'),
    path('chat-complaints/<int:complaint_id>/history/', views.complaint_chat_history, name='complaint_chat_history'),
    path('chat-complaints/block/<int:complaint_id>/', views.block_user_from_complaint, name='block_user_from_complaint'),
    path('deals/', views.all_deals, name='all_deals'),
    path('deals/delete/<int:deal_id>/', views.delete_deal, name='delete_deal'),
    path('users/search/', views.user_search, name='user_search'),
    path('users/<int:user_id>/', views.user_detail, name='user_detail'),
    path('users/<int:user_id>/block/', views.block_user, name='block_user'),
    path('users/<int:user_id>/unblock/', views.unblock_user, name='unblock_user'),
]
