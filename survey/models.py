import uuid
from django.conf import settings
from django.db import models


class Survey(models.Model):
    title = models.CharField(max_length=255, verbose_name='Название')
    description = models.TextField(blank=True, verbose_name='Описание')
    is_active = models.BooleanField(default=True, verbose_name='Активен')
    public_token = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Опрос'
        verbose_name_plural = 'Опросы'

    def __str__(self):
        return self.title


class Question(models.Model):
    TYPES = [
        ('text', 'Короткий текст (одна строка)'),
        ('textarea', 'Длинный текст (несколько строк)'),
        ('radio', 'Выбор одного варианта (радиокнопка)'),
        ('checkbox', 'Выбор нескольких вариантов (галочки)'),
    ]
    survey = models.ForeignKey(Survey, on_delete=models.CASCADE, related_name='questions')
    text = models.CharField(max_length=500, verbose_name='Вопрос')
    question_type = models.CharField(max_length=20, choices=TYPES, default='text', verbose_name='Тип')
    options = models.TextField(blank=True, verbose_name='Варианты')
    is_required = models.BooleanField(default=False, verbose_name='Обязательный')
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['order', 'id']

    def option_list(self):
        if not self.options:
            return []
        return [o.strip() for o in self.options.splitlines() if o.strip()]

    def __str__(self):
        return self.text[:80]


class Response(models.Model):
    survey = models.ForeignKey(Survey, on_delete=models.CASCADE, related_name='responses')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']


class Answer(models.Model):
    response = models.ForeignKey(Response, on_delete=models.CASCADE, related_name='answers')
    question = models.ForeignKey(Question, on_delete=models.CASCADE)
    value = models.TextField(blank=True)
