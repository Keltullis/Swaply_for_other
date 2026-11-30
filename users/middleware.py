from django.utils import timezone


class UpdateLastSeenMiddleware:
    """Обновляет last_seen профиля пользователя при каждом запросе (не чаще 1 раза в 60 секунд)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)

        if request.user.is_authenticated:
            from users.models import UserProfile
            try:
                profile = UserProfile.objects.filter(user=request.user).first()
                if profile:
                    now = timezone.now()
                    # Обновляем не чаще чем раз в 60 секунд, чтобы не нагружать БД
                    if profile.last_seen is None or (now - profile.last_seen).total_seconds() > 60:
                        profile.last_seen = now
                        profile.save(update_fields=['last_seen'])
            except Exception:
                pass

        return response
