from django.urls import path
from . import views

from .views_listing_ai import create_listing_view as create_listing_ai_view
from .views_listing_ai import edit_listing_view
from .views_eco_stats import eco_stats_view

app_name = 'users'

urlpatterns = [
    path('register/', views.register, name='register'),
    path('verify-email/', views.verify_email, name='verify_email'),
    path('resend-verification/', views.resend_verification_code, name='resend_verification'),
    path('login/', views.login_view, name='login'),
    path('verify-login/', views.verify_login, name='verify_login'),
    path('resend-login-verification/', views.resend_login_verification_code, name='resend_login_verification'),
    path('forgot-password/', views.forgot_password_view, name='forgot_password'),
    path('change-password/', views.change_password_view, name='change_password'),
    path('profile/', views.profile_view, name='profile'),
    path('profile/content/', views.profile_content_view, name='profile_content'),
    path('account-details/', views.account_details, name='account_details'),
    path('edit-account-details/', views.edit_account_details, name='edit_account_details'),
    path('update-account-details/', views.update_account_details, name='update_account_details'),
    path('my-profile/', views.my_profile_view, name='my_profile'),
    path('my-profile/remove-avatar/', views.remove_avatar, name='remove_avatar'),
    path('user/<int:user_id>/', views.public_profile_view, name='public_profile'),
    path('logout/', views.logout_view, name='logout'),
    path('order-history/', views.order_history, name='order_history'),
    path('order/<int:order_id>/', views.order_detail, name='order_detail'),
    path('wishlist/', views.wishlist_view, name='wishlist'),
    path('wishlist/add/<slug:product_slug>/', views.add_to_wishlist, name='add_to_wishlist'),
    path('wishlist/remove/<int:wishlist_id>/', views.remove_from_wishlist, name='remove_from_wishlist'),
    path('wishlist/check/<slug:product_slug>/', views.check_wishlist_status, name='check_wishlist_status'),

    path('create-listing/', create_listing_ai_view, name='create_listing'),
    path('listing/edit/<int:product_id>/', edit_listing_view, name='edit_listing'),

    path('my-listings/', views.my_listings_view, name='my_listings'),
    path('listing/delete/<int:product_id>/', views.delete_listing, name='delete_listing'),
    path('reviews/', views.my_reviews_view, name='my_reviews'),
    path('reviews/leave/', views.leave_review_view, name='leave_review'),
    path('reviews/create/<int:order_id>/', views.create_review, name='create_review'),
    path('reviews/modal/<int:order_id>/', views.review_modal, name='review_modal'),
    path('seller-reviews/<int:seller_id>/', views.seller_reviews, name='seller_reviews'),
    path('reviews/dispute/modal/<int:review_id>/', views.dispute_review_modal, name='dispute_review_modal'),
    path('reviews/dispute/create/<int:review_id>/', views.create_dispute, name='create_dispute'),

    path('deals/', views.deal_history, name='deal_history'),
    path('deals/create/<slug:product_slug>/', views.create_deal, name='create_deal'),
    path('deals/<int:deal_id>/', views.deal_detail, name='deal_detail'),
    path('deals/<int:deal_id>/confirm/', views.confirm_deal, name='confirm_deal'),
    path('deals/<int:deal_id>/cancel/', views.cancel_deal, name='cancel_deal'),
    path('deals/<int:deal_id>/review/', views.deal_review_modal, name='deal_review_modal'),
    path('deals/<int:deal_id>/review/create/', views.create_deal_review, name='create_deal_review'),
    
    path('eco-stats/', eco_stats_view, name='eco_stats'),
]
