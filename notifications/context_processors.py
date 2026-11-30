from .models import Notification


def unread_notifications_count(request):
    """
    Context processor для доступа к unread_count во всех шаблонах.
    Это позволяет badge корректно рендериться при первой загрузке страницы.
    """
    if hasattr(request, 'user') and request.user.is_authenticated:
        return {
            'unread_count': Notification.objects.filter(
                user=request.user,
                is_read=False,
            ).count()
        }
    return {'unread_count': 0}