from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, user_passes_test
from django.template.response import TemplateResponse
from django.http import HttpResponse, JsonResponse
from django.urls import reverse
from django.utils import timezone
from django.contrib import messages
from django.db.models import Q
from .models import ProductModeration, ModerationStatus
from main.models import Product
from users.models import ReviewDispute, Deal, CustomUser
from chats.models import ChatComplaint, Message


def is_moderator(user):
    return user.is_authenticated and (user.is_moderator or user.is_staff or user.is_superuser)


@login_required
@user_passes_test(is_moderator)
def moderator_dashboard(request):
    pending_count = ProductModeration.objects.filter(status=ModerationStatus.PENDING).count()
    approved_count = ProductModeration.objects.filter(status=ModerationStatus.APPROVED).count()
    rejected_count = ProductModeration.objects.filter(status=ModerationStatus.REJECTED).count()
    disputes_count = ReviewDispute.objects.filter(status='pending').count()
    chat_complaints_count = ChatComplaint.objects.filter(status='pending').count()
    deals_count = Deal.objects.filter(status=Deal.DealStatus.COMPLETED).count()
    
    recent_pending = ProductModeration.objects.filter(
        status=ModerationStatus.PENDING
    ).select_related('product', 'product__owner')[:5]
    
    active_tab = request.GET.get('tab', 'pending')
    
    context = {
        'pending_count': pending_count,
        'approved_count': approved_count,
        'rejected_count': rejected_count,
        'disputes_count': disputes_count,
        'chat_complaints_count': chat_complaints_count,
        'deals_count': deals_count,
        'recent_pending': recent_pending,
        'active_tab': active_tab,
    }
    
    if active_tab == 'pending':
        context['pending_listings'] = ProductModeration.objects.filter(
            status=ModerationStatus.PENDING
        ).select_related('product', 'product__owner').order_by('-created_at')
    elif active_tab == 'approved':
        context['approved_listings'] = ProductModeration.objects.filter(
            status=ModerationStatus.APPROVED
        ).select_related('product', 'product__owner').order_by('-moderated_at')
    elif active_tab == 'rejected':
        context['rejected_listings'] = ProductModeration.objects.filter(
            status=ModerationStatus.REJECTED
        ).select_related('product', 'product__owner').order_by('-moderated_at')
    elif active_tab == 'disputes':
        context['disputes'] = ReviewDispute.objects.select_related(
            'review', 'review__reviewer', 'review__seller', 'author'
        ).order_by('-created_at')
    elif active_tab == 'chat-complaints':
        context['complaints'] = ChatComplaint.objects.select_related(
            'chat', 'author', 'reported_user'
        ).order_by('-created_at')
    elif active_tab == 'deals':
        deals = Deal.objects.select_related('product', 'initiator', 'owner').order_by('-created_at')
        context['deals'] = deals
    elif active_tab == 'user-search':
        pass
    
    return TemplateResponse(request, 'moderator/dashboard.html', context)


@login_required
@user_passes_test(is_moderator)
def pending_listings(request):
    listings = ProductModeration.objects.filter(
        status=ModerationStatus.PENDING
    ).select_related('product', 'product__owner').order_by('-created_at')
    
    if request.headers.get('HX-Request'):
        return TemplateResponse(request, 'moderator/partials/pending_listings.html', {
            'listings': listings
        })
    
    return redirect(reverse('moderator:moderator_dashboard') + '?tab=pending')


@login_required
@user_passes_test(is_moderator)
def approved_listings(request):
    listings = ProductModeration.objects.filter(
        status=ModerationStatus.APPROVED
    ).select_related('product', 'product__owner').order_by('-moderated_at')
    
    if request.headers.get('HX-Request'):
        return TemplateResponse(request, 'moderator/partials/approved_listings.html', {
            'listings': listings
        })
    
    return redirect(reverse('moderator:moderator_dashboard') + '?tab=approved')


@login_required
@user_passes_test(is_moderator)
def rejected_listings(request):
    listings = ProductModeration.objects.filter(
        status=ModerationStatus.REJECTED
    ).select_related('product', 'product__owner').order_by('-moderated_at')
    
    if request.headers.get('HX-Request'):
        return TemplateResponse(request, 'moderator/partials/rejected_listings.html', {
            'listings': listings
        })
    
    return redirect(reverse('moderator:moderator_dashboard') + '?tab=rejected')


@login_required
@user_passes_test(is_moderator)
def approve_listing(request, product_id):
    moderation = get_object_or_404(
        ProductModeration,
        product_id=product_id,
        status=ModerationStatus.PENDING
    )
    
    moderation.status = ModerationStatus.APPROVED
    moderation.moderator = request.user
    moderation.moderated_at = timezone.now()
    moderation.save()
    
    product = moderation.product
    if product.total_stock > 0:
        product.is_active = True
        product.save()
        messages.success(request, f'Объявление "{product.name}" одобрено и опубликовано')
    else:
        product.is_active = False
        product.save()
        messages.warning(request, f'Объявление "{product.name}" одобрено, но не опубликовано (остаток = 0)')
    
    if request.headers.get('HX-Request'):
        pending_count = ProductModeration.objects.filter(status=ModerationStatus.PENDING).count()
        approved_count = ProductModeration.objects.filter(status=ModerationStatus.APPROVED).count()
        
        listings = ProductModeration.objects.filter(
            status=ModerationStatus.PENDING
        ).select_related('product', 'product__owner').order_by('-created_at')
        
        response = TemplateResponse(request, 'moderator/partials/pending_listings.html', {
            'listings': listings
        })
        response['HX-Trigger'] = f'{{"updateCounts": {{"pending": {pending_count}, "approved": {approved_count}}}}}'
        return response
    
    return redirect('moderator:pending_listings')


@login_required
@user_passes_test(is_moderator)
def reject_listing(request, product_id):
    moderation = get_object_or_404(
        ProductModeration,
        product_id=product_id,
        status=ModerationStatus.PENDING
    )
    
    rejection_reason = request.POST.get('rejection_reason', '')
    
    moderation.status = ModerationStatus.REJECTED
    moderation.moderator = request.user
    moderation.moderated_at = timezone.now()
    moderation.rejection_reason = rejection_reason
    moderation.save()
    
    product = moderation.product
    product.is_active = False
    product.save()
    
    messages.success(request, f'Объявление "{product.name}" отклонено')
    
    if request.headers.get('HX-Request'):
        pending_count = ProductModeration.objects.filter(status=ModerationStatus.PENDING).count()
        rejected_count = ProductModeration.objects.filter(status=ModerationStatus.REJECTED).count()
        
        listings = ProductModeration.objects.filter(
            status=ModerationStatus.PENDING
        ).select_related('product', 'product__owner').order_by('-created_at')
        
        response = TemplateResponse(request, 'moderator/partials/pending_listings.html', {
            'listings': listings
        })
        response['HX-Trigger'] = f'{{"updateCounts": {{"pending": {pending_count}, "rejected": {rejected_count}}}}}'
        return response
    
    return redirect('moderator:pending_listings')


@login_required
@user_passes_test(is_moderator)
def listing_detail(request, product_id):
    moderation = get_object_or_404(
        ProductModeration,
        product_id=product_id
    )
    product = moderation.product
    
    return TemplateResponse(request, 'moderator/partials/listing_detail.html', {
        'moderation': moderation,
        'product': product,
    })


@login_required
@user_passes_test(is_moderator)
def review_disputes(request):
    disputes = ReviewDispute.objects.select_related(
        'review', 'review__reviewer', 'review__seller', 'author'
    ).order_by('-created_at')
    
    if request.headers.get('HX-Request'):
        return TemplateResponse(request, 'moderator/partials/review_disputes.html', {
            'disputes': disputes,
        })
    
    return redirect(reverse('moderator:moderator_dashboard') + '?tab=disputes')


@login_required
@user_passes_test(is_moderator)
def approve_dispute(request, dispute_id):
    dispute = get_object_or_404(ReviewDispute, id=dispute_id, status='pending')
    
    dispute.status = 'approved'
    dispute.moderator_comment = request.POST.get('moderator_comment', '')
    dispute.save()
    
    dispute.review.delete()
    
    messages.success(request, 'Обращение одобрено, отзыв удалён')
    
    if request.headers.get('HX-Request'):
        disputes_count = ReviewDispute.objects.filter(status='pending').count()
        disputes = ReviewDispute.objects.select_related(
            'review', 'review__reviewer', 'review__seller', 'author'
        ).order_by('-created_at')
        response = TemplateResponse(request, 'moderator/partials/review_disputes.html', {
            'disputes': disputes,
        })
        response['HX-Trigger'] = f'{{"updateCounts": {{"disputes": {disputes_count}}}}}'
        return response
    return redirect('moderator:review_disputes')


@login_required
@user_passes_test(is_moderator)
def reject_dispute(request, dispute_id):
    dispute = get_object_or_404(ReviewDispute, id=dispute_id, status='pending')
    
    dispute.status = 'rejected'
    dispute.moderator_comment = request.POST.get('moderator_comment', '')
    dispute.save()
    
    messages.success(request, 'Обращение отклонено')
    
    if request.headers.get('HX-Request'):
        disputes_count = ReviewDispute.objects.filter(status='pending').count()
        disputes = ReviewDispute.objects.select_related(
            'review', 'review__reviewer', 'review__seller', 'author'
        ).order_by('-created_at')
        response = TemplateResponse(request, 'moderator/partials/review_disputes.html', {
            'disputes': disputes,
        })
        response['HX-Trigger'] = f'{{"updateCounts": {{"disputes": {disputes_count}}}}}'
        return response
    return redirect('moderator:review_disputes')


@login_required
@user_passes_test(is_moderator)
def chat_complaints(request):
    complaints = ChatComplaint.objects.select_related(
        'chat', 'author', 'reported_user'
    ).order_by('-created_at')

    if request.headers.get('HX-Request'):
        return TemplateResponse(request, 'moderator/partials/chat_complaints.html', {
            'complaints': complaints,
        })

    return redirect(reverse('moderator:moderator_dashboard') + '?tab=chat-complaints')


@login_required
@user_passes_test(is_moderator)
def review_chat_complaint(request, complaint_id):
    complaint = get_object_or_404(ChatComplaint, id=complaint_id, status='pending')

    complaint.status = 'reviewed'
    complaint.moderator_comment = request.POST.get('moderator_comment', '')
    complaint.reviewed_at = timezone.now()
    complaint.save()

    messages.success(request, 'Жалоба отмечена как рассмотренная')

    if request.headers.get('HX-Request'):
        chat_complaints_count = ChatComplaint.objects.filter(status='pending').count()
        complaints = ChatComplaint.objects.select_related(
            'chat', 'author', 'reported_user'
        ).order_by('-created_at')
        response = TemplateResponse(request, 'moderator/partials/chat_complaints.html', {
            'complaints': complaints,
        })
        response['HX-Trigger'] = f'{{"updateCounts": {{"chat_complaints": {chat_complaints_count}}}}}'
        return response
    return redirect('moderator:chat_complaints')


@login_required
@user_passes_test(is_moderator)
def dismiss_chat_complaint(request, complaint_id):
    complaint = get_object_or_404(ChatComplaint, id=complaint_id, status='pending')

    complaint.status = 'dismissed'
    complaint.moderator_comment = request.POST.get('moderator_comment', '')
    complaint.reviewed_at = timezone.now()
    complaint.save()

    messages.success(request, 'Жалоба отклонена')

    if request.headers.get('HX-Request'):
        chat_complaints_count = ChatComplaint.objects.filter(status='pending').count()
        complaints = ChatComplaint.objects.select_related(
            'chat', 'author', 'reported_user'
        ).order_by('-created_at')
        response = TemplateResponse(request, 'moderator/partials/chat_complaints.html', {
            'complaints': complaints,
        })
        response['HX-Trigger'] = f'{{"updateCounts": {{"chat_complaints": {chat_complaints_count}}}}}'
        return response
    return redirect('moderator:chat_complaints')


@login_required
@user_passes_test(is_moderator)
def complaint_chat_history(request, complaint_id):
    complaint = get_object_or_404(
        ChatComplaint.objects.select_related('chat', 'author', 'reported_user'),
        id=complaint_id
    )
    
    chat_messages = Message.objects.filter(
        chat=complaint.chat
    ).select_related('sender').prefetch_related('images').order_by('created_at')
    
    return TemplateResponse(request, 'moderator/complaint_chat_history.html', {
        'complaint': complaint,
        'messages': chat_messages,
    })


@login_required
@user_passes_test(is_moderator)
def block_user_from_complaint(request, complaint_id):
    complaint = get_object_or_404(ChatComplaint, id=complaint_id, status='pending')
    user_to_block = complaint.reported_user
    
    user_to_block.is_blocked = True
    user_to_block.block_reason = f'Заблокирован модератором {request.user.email} после жалобы #{complaint_id}'
    user_to_block.blocked_at = timezone.now()
    user_to_block.is_active = False
    user_to_block.save()
    
    complaint.status = 'reviewed'
    complaint.moderator_comment = f'Пользователь заблокирован. {request.POST.get("moderator_comment", "")}'
    complaint.reviewed_at = timezone.now()
    complaint.save()
    
    messages.success(request, f'Пользователь {user_to_block.email} заблокирован')
    
    if request.headers.get('HX-Request'):
        chat_complaints_count = ChatComplaint.objects.filter(status='pending').count()
        complaints = ChatComplaint.objects.select_related(
            'chat', 'author', 'reported_user'
        ).order_by('-created_at')
        response = TemplateResponse(request, 'moderator/partials/chat_complaints.html', {
            'complaints': complaints,
        })
        response['HX-Trigger'] = f'{{"updateCounts": {{"chat_complaints": {chat_complaints_count}}}}}'
        return response
    return redirect('moderator:chat_complaints')


@login_required
@user_passes_test(is_moderator)
def all_deals(request):
    status_filter = request.GET.get('status', 'all')
    
    deals = Deal.objects.select_related('product', 'initiator', 'owner').order_by('-created_at')
    
    if status_filter == 'active':
        deals = deals.filter(status=Deal.DealStatus.ACTIVE)
    elif status_filter == 'completed':
        deals = deals.filter(status=Deal.DealStatus.COMPLETED)
    elif status_filter == 'cancelled':
        deals = deals.filter(status=Deal.DealStatus.CANCELLED)
    
    if request.headers.get('HX-Request'):
        return TemplateResponse(request, 'moderator/partials/all_deals.html', {
            'deals': deals,
            'current_status': status_filter,
        })
    
    return redirect(reverse('moderator:moderator_dashboard') + '?tab=deals')


@login_required
@user_passes_test(is_moderator)
def delete_deal(request, deal_id):
    deal = get_object_or_404(Deal, id=deal_id)
    
    product = deal.product
    product_sizes = product.product_sizes.all()
    if product_sizes.exists():
        ps = product_sizes.first()
        ps.stock += 1
        ps.save()
        product.total_stock = sum(p.stock for p in product.product_sizes.all())
        if not product.is_active and product.total_stock > 0:
            product.is_active = True
        product.save()
    
    deal.delete()
    
    messages.success(request, 'Сделка удалена')
    
    if request.headers.get('HX-Request'):
        deals = Deal.objects.select_related('product', 'initiator', 'owner').order_by('-created_at')
        return TemplateResponse(request, 'moderator/partials/all_deals.html', {
            'deals': deals,
            'current_status': 'all',
        })
    
    return redirect('moderator:all_deals')


@login_required
@user_passes_test(is_moderator)
def user_search(request):
    query = request.GET.get('q', '').strip()
    users = []
    
    if query:
        users = CustomUser.objects.filter(
            Q(email__icontains=query) |
            Q(first_name__icontains=query) |
            Q(last_name__icontains=query)
        ).order_by('email')
    
    if request.headers.get('HX-Request'):
        return TemplateResponse(request, 'moderator/partials/user_search_results.html', {
            'users': users,
            'query': query,
        })
    
    return redirect(reverse('moderator:moderator_dashboard') + '?tab=user-search')


@login_required
@user_passes_test(is_moderator)
def user_detail(request, user_id):
    user = get_object_or_404(CustomUser, id=user_id)
    
    deals_as_initiator = Deal.objects.filter(initiator=user).select_related('product', 'owner')
    deals_as_owner = Deal.objects.filter(owner=user).select_related('product', 'initiator')
    listings = Product.objects.filter(owner=user).select_related('category')
    reviews_received = ReviewDispute.objects.filter(review__seller=user)
    
    return TemplateResponse(request, 'moderator/partials/user_detail.html', {
        'viewed_user': user,
        'deals_as_initiator': deals_as_initiator,
        'deals_as_owner': deals_as_owner,
        'listings': listings,
        'reviews_received': reviews_received,
    })


@login_required
@user_passes_test(is_moderator)
def block_user(request, user_id):
    user_to_block = get_object_or_404(CustomUser, id=user_id)
    
    user_to_block.is_blocked = True
    user_to_block.block_reason = request.POST.get('block_reason', f'Заблокирован модератором {request.user.email}')
    user_to_block.blocked_at = timezone.now()
    user_to_block.is_active = False
    user_to_block.save()
    
    messages.success(request, f'Пользователь {user_to_block.email} заблокирован')
    
    if request.headers.get('HX-Request'):
        return TemplateResponse(request, 'moderator/partials/user_detail.html', {
            'viewed_user': user_to_block,
            'deals_as_initiator': Deal.objects.filter(initiator=user_to_block).select_related('product', 'owner'),
            'deals_as_owner': Deal.objects.filter(owner=user_to_block).select_related('product', 'initiator'),
            'listings': Product.objects.filter(owner=user_to_block).select_related('category'),
            'reviews_received': ReviewDispute.objects.filter(review__seller=user_to_block),
        })
    
    return redirect('moderator:user_detail', user_id=user_id)


@login_required
@user_passes_test(is_moderator)
def unblock_user(request, user_id):
    user_to_unblock = get_object_or_404(CustomUser, id=user_id)
    
    user_to_unblock.is_blocked = False
    user_to_unblock.block_reason = ''
    user_to_unblock.blocked_at = None
    user_to_unblock.is_active = True
    user_to_unblock.save()
    
    messages.success(request, f'Пользователь {user_to_unblock.email} разблокирован')
    
    if request.headers.get('HX-Request'):
        return TemplateResponse(request, 'moderator/partials/user_detail.html', {
            'viewed_user': user_to_unblock,
            'deals_as_initiator': Deal.objects.filter(initiator=user_to_unblock).select_related('product', 'owner'),
            'deals_as_owner': Deal.objects.filter(owner=user_to_unblock).select_related('product', 'initiator'),
            'listings': Product.objects.filter(owner=user_to_unblock).select_related('category'),
            'reviews_received': ReviewDispute.objects.filter(review__seller=user_to_unblock),
        })
    
    return redirect('moderator:user_detail', user_id=user_id)
