from django.db import models
from django.conf import settings
from django.utils import timezone
import math


class Notification(models.Model):
    """
    Модель уведомления.
    Может быть адресовано конкретному пользователю или всем (broadcast).
    """

    class NotificationType(models.TextChoices):
        INFO = 'info', 'Информация'
        TRADE_OFFER = 'trade_offer', 'Заявка на обмен'
        SYSTEM = 'system', 'Системное'
        PROMO = 'promo', 'Акция'

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='notifications',
        verbose_name='Получатель'
    )
    title = models.CharField(max_length=255, verbose_name='Заголовок')
    message = models.TextField(verbose_name='Текст уведомления')
    notification_type = models.CharField(
        max_length=20,
        choices=NotificationType.choices,
        default=NotificationType.INFO,
        verbose_name='Тип уведомления'
    )
    link = models.CharField(
        max_length=500,
        blank=True,
        default='',
        verbose_name='Ссылка при нажатии',
        help_text='URL, на который перейдёт пользователь при клике на уведомление'
    )
    is_read = models.BooleanField(default=False, verbose_name='Прочитано')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата создания')

    class Meta:
        verbose_name = 'Уведомление'
        verbose_name_plural = 'Уведомления'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', 'is_read']),
            models.Index(fields=['-created_at']),
        ]

    def __str__(self):
        try:
            return f'{self.title} \u2192 {self.user}'
        except Exception:
            return self.title or 'Уведомление'

    @property
    def time_ago(self):
        """Возвращает время в формате '5 минут назад' на русском."""
        now = timezone.now()
        diff = now - self.created_at
        seconds = int(diff.total_seconds())

        if seconds < 60:
            return 'только что'

        minutes = seconds // 60
        if minutes < 60:
            return f'{minutes} {self._plural(minutes, "минуту", "минуты", "минут")} назад'

        hours = minutes // 60
        if hours < 24:
            return f'{hours} {self._plural(hours, "час", "часа", "часов")} назад'

        days = hours // 24
        if days < 30:
            return f'{days} {self._plural(days, "день", "дня", "дней")} назад'

        months = days // 30
        if months < 12:
            return f'{months} {self._plural(months, "месяц", "месяца", "месяцев")} назад'

        years = days // 365
        return f'{years} {self._plural(years, "год", "года", "лет")} назад'

    @staticmethod
    def _plural(n, form1, form2, form5):
        """Склонение: 1 минуту, 2 минуты, 5 минут."""
        n = abs(n) % 100
        n1 = n % 10
        if 10 < n < 20:
            return form5
        if 1 < n1 < 5:
            return form2
        if n1 == 1:
            return form1
        return form5
