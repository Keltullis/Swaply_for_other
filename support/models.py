from django.db import models
from django.conf import settings
from django.utils import timezone


class Manager(models.Model):
    """Менеджеры техподдержки, которые могут отвечать через Telegram"""
    telegram_username = models.CharField(
        max_length=100, 
        unique=True, 
        verbose_name="Telegram username",
        help_text="Без @, например: ivan_petrov"
    )
    telegram_chat_id = models.BigIntegerField(
        null=True, 
        blank=True,
        verbose_name="Telegram Chat ID",
        help_text="Заполняется автоматически при первом сообщении боту"
    )
    display_name = models.CharField(
        max_length=100, 
        verbose_name="Отображаемое имя",
        help_text="Имя, которое увидит пользователь"
    )
    avatar_url = models.URLField(
        blank=True, 
        null=True,
        verbose_name="URL аватара",
        help_text="Ссылка на изображение аватара"
    )
    is_owner = models.BooleanField(
        default=False,
        verbose_name="Владелец",
        help_text="Может добавлять других менеджеров"
    )
    is_active = models.BooleanField(
        default=True,
        verbose_name="Активен"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        verbose_name = "Менеджер"
        verbose_name_plural = "Менеджеры"
    
    def __str__(self):
        return f"{self.display_name} (@{self.telegram_username})"


class FAQCategory(models.Model):
    """Категории FAQ"""
    name = models.CharField(max_length=100, verbose_name="Название")
    order = models.PositiveIntegerField(default=0, verbose_name="Порядок")
    
    class Meta:
        verbose_name = "Категория FAQ"
        verbose_name_plural = "Категории FAQ"
        ordering = ['order', 'name']
    
    def __str__(self):
        return self.name


class FAQ(models.Model):
    """Часто задаваемые вопросы с готовыми ответами"""
    category = models.ForeignKey(
        FAQCategory, 
        on_delete=models.CASCADE,
        related_name='faqs',
        verbose_name="Категория",
        null=True,
        blank=True
    )
    question = models.CharField(max_length=500, verbose_name="Вопрос")
    answer = models.TextField(verbose_name="Ответ")
    keywords = models.TextField(
        blank=True,
        verbose_name="Ключевые слова",
        help_text="Слова для поиска, через запятую"
    )
    order = models.PositiveIntegerField(default=0, verbose_name="Порядок")
    is_active = models.BooleanField(default=True, verbose_name="Активен")
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        verbose_name = "FAQ"
        verbose_name_plural = "FAQ"
        ordering = ['category__order', 'order', 'question']
    
    def __str__(self):
        return self.question[:50]


class SupportSession(models.Model):
    """Сессия поддержки с пользователем"""
    STATUS_CHOICES = [
        ('bot', 'Общение с ботом'),
        ('waiting', 'Ожидает менеджера'),
        ('active', 'Менеджер подключён'),
        ('closed', 'Завершена'),
    ]
    
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='support_sessions',
        verbose_name="Пользователь"
    )
    manager = models.ForeignKey(
        Manager,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='sessions',
        verbose_name="Менеджер"
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='bot',
        verbose_name="Статус"
    )
    telegram_notification_sent = models.BooleanField(
        default=False,
        verbose_name="Уведомление отправлено"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        verbose_name = "Сессия поддержки"
        verbose_name_plural = "Сессии поддержки"
        ordering = ['-created_at']
    
    def __str__(self):
        return f"Сессия #{self.id} - {self.user}"
    
    def close(self):
        self.status = 'closed'
        self.closed_at = timezone.now()
        self.save()


class SupportMessage(models.Model):
    """Сообщения в сессии поддержки"""
    SENDER_CHOICES = [
        ('user', 'Пользователь'),
        ('bot', 'Бот'),
        ('manager', 'Менеджер'),
        ('system', 'Система'),
    ]
    
    session = models.ForeignKey(
        SupportSession,
        on_delete=models.CASCADE,
        related_name='messages',
        verbose_name="Сессия"
    )
    sender = models.CharField(
        max_length=20,
        choices=SENDER_CHOICES,
        verbose_name="Отправитель"
    )
    text = models.TextField(verbose_name="Текст")
    manager = models.ForeignKey(
        Manager,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name="Менеджер"
    )
    is_read = models.BooleanField(default=False, verbose_name="Прочитано")
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        verbose_name = "Сообщение"
        verbose_name_plural = "Сообщения"
        ordering = ['created_at']
    
    def __str__(self):
        return f"{self.sender}: {self.text[:30]}"

