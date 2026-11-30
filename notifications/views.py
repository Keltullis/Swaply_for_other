from django.http import JsonResponse, HttpResponse
from django.template.response import TemplateResponse
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_GET, require_POST

from .models import Notification


@login_required
@require_GET
def notification_list(request):
    notifications = Notification.objects.filter(
        user=request.user
    ).order_by('-created_at')[:20]

    return TemplateResponse(request, 'notifications/notification_list.html', {
        'notifications': notifications,
    })


@login_required
@require_GET
def unread_count(request):
    count = Notification.objects.filter(
        user=request.user,
        is_read=False
    ).count()

    if request.headers.get('Accept') == 'application/json':
        return JsonResponse({'count': count})

    badge_id = request.GET.get('badge_id', 'notification-badge')

    return TemplateResponse(request, 'notifications/unread_badge.html', {
        'unread_count': count,
        'badge_id': badge_id,
    })


@login_required
@require_POST
def mark_read(request, pk):
    notification = Notification.objects.filter(
        pk=pk,
        user=request.user
    ).first()

    if notification:
        if not notification.is_read:
            notification.is_read = True
            notification.save()

        if notification.link and request.headers.get('HX-Request'):
            response = HttpResponse()
            response['HX-Redirect'] = notification.link
            return response

    notifications = Notification.objects.filter(
        user=request.user
    ).order_by('-created_at')[:20]

    response = TemplateResponse(request, 'notifications/notification_list.html', {
        'notifications': notifications,
    })
    response['HX-Trigger-After-Settle'] = 'refreshNotificationBadge'
    return response


@login_required
@require_POST
def mark_all_read(request):
    Notification.objects.filter(
        user=request.user,
        is_read=False
    ).update(is_read=True)

    notifications = Notification.objects.filter(
        user=request.user
    ).order_by('-created_at')[:20]

    response = TemplateResponse(request, 'notifications/notification_list.html', {
        'notifications': notifications,
    })
    response['HX-Trigger-After-Settle'] = 'refreshNotificationBadge'
    return response
