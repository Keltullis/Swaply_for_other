from django.db import models
from avito.image_utils import AutoCompressImagesMixin
from django.conf import settings


class Chat(models.Model):
    """Чат между двумя пользователями"""
    participants = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name='chats')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    typing_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='typing_in_chats'
    )
    typing_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-updated_at']

    def __str__(self):
        users = list(self.participants.all())
        if len(users) >= 2:
            return f"Чат между {users[0].username} и {users[1].username}"
        return f"Чат #{self.id}"

    def get_other_user(self, user):
        return self.participants.exclude(id=user.id).first()

    def get_last_message(self):
        return self.messages.filter(is_deleted=False).first()

    def get_unread_count(self, user):
        return self.messages.filter(is_read=False, is_deleted=False).exclude(sender=user).count()

    def is_other_typing(self, user):
        from django.utils import timezone
        import datetime
        if (
            self.typing_user
            and self.typing_user != user
            and self.typing_at
            and (timezone.now() - self.typing_at) < datetime.timedelta(seconds=4)
        ):
            return True
        return False


class ChatBlock(models.Model):
    chat = models.ForeignKey(Chat, on_delete=models.CASCADE, related_name='blocks')
    blocker = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='chat_blocks_made'
    )
    blocked_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='chat_blocks_received'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('chat', 'blocker')

    def __str__(self):
        return f"{self.blocker} заблокировал {self.blocked_user} в чате #{self.chat.id}"


class ChatHidden(models.Model):
    """Скрытие чата для конкретного пользователя (удаление только для себя)"""
    chat = models.ForeignKey(Chat, on_delete=models.CASCADE, related_name='hidden_for')
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='hidden_chats'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('chat', 'user')

    def __str__(self):
        return f"Чат #{self.chat.id} скрыт для {self.user}"


class ChatComplaint(models.Model):
    STATUSES = [
        ('pending', 'Ожидает рассмотрения'),
        ('reviewed', 'Рассмотрена'),
        ('dismissed', 'Отклонена'),
    ]

    chat = models.ForeignKey(Chat, on_delete=models.CASCADE, related_name='complaints')
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='chat_complaints_made',
        verbose_name='Автор жалобы'
    )
    reported_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='chat_complaints_received',
        verbose_name='На кого жалоба'
    )
    reason = models.TextField(verbose_name='Причина жалобы')
    status = models.CharField(max_length=20, choices=STATUSES, default='pending', verbose_name='Статус')
    moderator_comment = models.TextField(blank=True, null=True, verbose_name='Комментарий модератора')
    created_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Жалоба в чате'
        verbose_name_plural = 'Жалобы в чатах'

    def __str__(self):
        return f"Жалоба от {self.author} на {self.reported_user} в чате #{self.chat.id}"


class Message(models.Model):
    """Сообщение в чате"""
    chat = models.ForeignKey(Chat, on_delete=models.CASCADE, related_name='messages')
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='sent_messages')
    text = models.TextField(max_length=999, blank=True, default='')
    is_read = models.BooleanField(default=False)
    is_system = models.BooleanField(default=False, verbose_name='Системное сообщение')
    is_edited = models.BooleanField(default=False, verbose_name='Изменено')
    is_pinned = models.BooleanField(default=False, verbose_name='Закреплено')
    is_deleted = models.BooleanField(default=False, verbose_name='Удалено')
    reply_to = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='replies',
        verbose_name='Ответ на сообщение'
    )
    deal = models.ForeignKey(
        'users.Deal',
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='chat_messages',
        verbose_name='Связанная сделка'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        if self.is_system:
            return f"[Система] {self.text[:50]}"
        return f"{self.sender.email}: {self.text[:50]}"


def message_image_path(instance, filename):
    import uuid
    ext = filename.rsplit('.', 1)[-1].lower() if '.' in filename else 'jpg'
    return f'chat_images/{instance.message.chat.id}/{uuid.uuid4().hex}.{ext}'


class MessageImage(AutoCompressImagesMixin, models.Model):
    """Изображение, прикреплённое к сообщению (макс 3 на сообщение)"""
    message = models.ForeignKey(Message, on_delete=models.CASCADE, related_name='images')
    image = models.ImageField(upload_to=message_image_path, verbose_name='Изображение')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f"Фото к сообщению #{self.message.id}"


class MessageReaction(models.Model):
    """Реакция на сообщение"""
    message = models.ForeignKey(Message, on_delete=models.CASCADE, related_name='reactions')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='message_reactions')
    emoji = models.CharField(max_length=10)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('message', 'user', 'emoji')
        ordering = ['created_at']

    def __str__(self):
        return f"{self.user} -> {self.emoji} on msg #{self.message.id}"
