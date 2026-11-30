from django import forms
from django.contrib import admin, messages
from django.contrib.auth import get_user_model
from django.shortcuts import redirect

from .models import Notification

User = get_user_model()


class AdminNotificationForm(forms.ModelForm):
    """
    Кастомная форма: позволяет выбрать конкретного пользователя
    или отправить всем с помощью чекбокса send_to_all.
    """
    send_to_all = forms.BooleanField(
        required=False,
        label='Отправить всем пользователям',
        help_text='Если отмечено, уведомление будет создано для каждого активного пользователя. Поле "Получатель" игнорируется.'
    )

    class Meta:
        model = Notification
        fields = ['send_to_all', 'user', 'title', 'message', 'notification_type', 'link']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['user'].required = False
        self.fields['user'].widget.attrs.update({
            'style': 'width: 100%;',
        })

    def clean(self):
        cleaned_data = super().clean()
        send_to_all = cleaned_data.get('send_to_all', False)
        user = cleaned_data.get('user')

        if not send_to_all and not user:
            raise forms.ValidationError(
                'Выберите получателя или отметьте "Отправить всем пользователям".'
            )

        return cleaned_data

    def validate_unique(self):
        """При массовой рассылке пропускаем unique-проверки."""
        if self.cleaned_data.get('send_to_all'):
            return
        super().validate_unique()


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    form = AdminNotificationForm

    list_display = ['title', 'user', 'notification_type', 'is_read', 'created_at']
    list_filter = ['notification_type', 'is_read', 'created_at']
    search_fields = ['title', 'message', 'user__username', 'user__email']
    list_editable = ['is_read']
    readonly_fields = ['created_at']

    autocomplete_fields = ['user']

    fieldsets = (
        ('Рассылка', {
            'fields': ('send_to_all',),
            'description': 'Отметьте, чтобы отправить уведомление всем пользователям сразу.',
        }),
        ('Получатель', {
            'fields': ('user',),
        }),
        ('Содержимое', {
            'fields': ('title', 'message', 'notification_type', 'link'),
        }),
        ('Статус', {
            'fields': ('is_read', 'created_at'),
        }),
    )

    def save_model(self, request, obj, form, change):
        send_to_all = form.cleaned_data.get('send_to_all', False)

        if send_to_all:
            users = User.objects.filter(is_active=True)
            notifications = []
            for u in users:
                notifications.append(Notification(
                    user=u,
                    title=obj.title,
                    message=obj.message,
                    notification_type=obj.notification_type,
                    link=obj.link,
                    is_read=False,
                ))
            created = Notification.objects.bulk_create(notifications)
            messages.success(
                request,
                f'Уведомление отправлено {len(created)} пользователям!'
            )
            # Назначаем user чтобы __str__ и log_addition не падали
            # obj НЕ сохраняется в БД, но Django всё равно вызывает str(obj)
            obj.user = request.user
        else:
            super().save_model(request, obj, form, change)

    def save_related(self, request, form, formsets, change):
        """После массовой рассылки obj не в БД — пропускаем."""
        if form.instance.pk is None:
            return
        super().save_related(request, form, formsets, change)

    def log_addition(self, request, obj, message):
        """При массовой рассылке obj не в БД — пропускаем логирование."""
        if not obj.pk:
            return
        return super().log_addition(request, obj, message)

    def response_add(self, request, obj, post_url_continue=None):
        """После массовой рассылки редиректим на список."""
        if not obj.pk:
            return redirect('admin:notifications_notification_changelist')
        return super().response_add(request, obj, post_url_continue)
