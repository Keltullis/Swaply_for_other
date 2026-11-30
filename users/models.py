from django.db import models
from avito.image_utils import AutoCompressImagesMixin
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.utils.html import strip_tags

from django.conf import settings
from django.utils import timezone
from datetime import timedelta
from io import BytesIO
from PIL import Image as PILImage
from django.core.files.uploadedfile import InMemoryUploadedFile

import random
import sys


def _pluralize_ru(n, form1, form2, form5):
    """
    Русское склонение числительных.
    form1 = именительный ед. (1 минуту)
    form2 = родительный ед. (2 минуты)
    form5 = родительный мн. (5 минут)
    """
    n_abs = abs(n) % 100
    n1 = n_abs % 10
    if 11 <= n_abs <= 19:
        return f'{n} {form5}'
    elif n1 == 1:
        return f'{n} {form1}'
    elif 2 <= n1 <= 4:
        return f'{n} {form2}'
    else:
        return f'{n} {form5}'


class CustomUserManager(BaseUserManager):
    def create_user(self, email, first_name, last_name, password=None, **extra_fields):
        if not email:
            raise ValueError("The Email field must be set.")
        email = self.normalize_email(email)
        user = self.model(email=email, first_name=first_name, last_name=last_name, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user
    

    def create_superuser(self, email, first_name, last_name, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)

        if extra_fields.get('is_staff') is not True:
            raise ValueError('Superuser must have is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Superuser must have is_superuser=True.')
        
        return self.create_user(email, first_name, last_name, password, **extra_fields)


class CustomUser(AbstractUser):
    email = models.EmailField(unique=True, max_length=254)
    first_name = models.CharField(max_length=50)
    last_name = models.CharField(max_length=50)
    company = models.CharField(max_length=100, blank=True, null=True)
    address1 = models.CharField(max_length=255, blank=True, null=True)
    address2 = models.CharField(max_length=255, blank=True, null=True)
    city = models.CharField(max_length=100, blank=True, null=True)
    country = models.CharField(max_length=100, blank=True, null=True)
    province = models.CharField(max_length=100, blank=True, null=True)
    postal_code = models.CharField(max_length=20, blank=True, null=True)
    phone = models.CharField(max_length=150, unique=True, null=True, blank=True)
    is_moderator = models.BooleanField(default=False, verbose_name='Модератор')
    is_blocked = models.BooleanField(default=False, verbose_name='Заблокирован')
    block_reason = models.TextField(blank=True, null=True, verbose_name='Причина блокировки')
    blocked_at = models.DateTimeField(blank=True, null=True, verbose_name='Дата блокировки')

    objects = CustomUserManager()
    username = None  # We don't use username field

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['first_name', 'last_name']

    
    def __str__(self):
        return self.email
    

    def clean(self):
        for field in ['company', 'address1', 'address2', 'city',
                      'country', 'province', 'postal_code', 'phone']:
            value = getattr(self, field)
            if value:
                setattr(self, field, strip_tags(value))
    
    def get_average_rating(self):
        """Получить средний рейтинг пользователя как продавца"""
        reviews = Review.objects.filter(seller=self)
        if reviews.exists():
            return round(reviews.aggregate(models.Avg('rating'))['rating__avg'], 1)
        return None
    
    def get_reviews_count(self):
        """Получить количество отзывов о пользователе как продавце"""
        return Review.objects.filter(seller=self).count()

    def check_auto_block(self):
        """
        Проверяет, нужно ли автоматически заблокировать пользователя.
        Условие: 3+ отзывов и средний рейтинг <= 2.0
        """
        reviews_count = self.get_reviews_count()
        avg_rating = self.get_average_rating()
        
        if reviews_count >= 3 and avg_rating is not None and avg_rating <= 2.0:
            if not self.is_blocked:
                self.is_blocked = True
                self.block_reason = (
                    f'Автоматическая блокировка: средний рейтинг {avg_rating} '
                    f'при {reviews_count} отзывах. '
                    f'Для разблокировки обратитесь лично в управление.'
                )
                self.blocked_at = timezone.now()
                self.save()
                return True
        return False


class UserProfile(AutoCompressImagesMixin, models.Model):
    """Публичный профиль пользователя — bio, аватар, дата рождения и т.д."""

    IMAGE_COMPRESSION_RULES = {"avatar": {"max_size": (300, 300), "quality": 75}}

    GENDER_CHOICES = [
        ('', 'Не указан'),
        ('male', 'Мужской'),
        ('female', 'Женский'),
    ]

    user = models.OneToOneField(
        CustomUser,
        on_delete=models.CASCADE,
        related_name='profile',
        verbose_name='Пользователь'
    )
    avatar = models.ImageField(
        upload_to='avatars/',
        blank=True,
        null=True,
        verbose_name='Аватар'
    )
    bio = models.TextField(
        max_length=500,
        blank=True,
        verbose_name='О себе'
    )
    birth_date = models.DateField(
        blank=True,
        null=True,
        verbose_name='Дата рождения'
    )
    location = models.CharField(
        max_length=100,
        blank=True,
        verbose_name='Местоположение'
    )
    gender = models.CharField(
        max_length=10,
        choices=GENDER_CHOICES,
        blank=True,
        default='',
        verbose_name='Пол'
    )
    telegram = models.CharField(
        max_length=100,
        blank=True,
        verbose_name='Telegram'
    )
    vk = models.CharField(
        max_length=100,
        blank=True,
        verbose_name='ВКонтакте'
    )
    last_seen = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='Последний визит'
    )
    hide_online = models.BooleanField(
        default=False,
        verbose_name='Скрыть онлайн-статус'
    )

    class Meta:
        verbose_name = 'Профиль пользователя'
        verbose_name_plural = 'Профили пользователей'

    def __str__(self):
        return f"Профиль {self.user.email}"


    def is_online(self):
        """Считаем пользователя онлайн, если last_seen < 5 минут назад."""
        if self.hide_online:
            return False
        if self.last_seen is None:
            return False
        return (timezone.now() - self.last_seen).total_seconds() < 300

    def get_last_seen_display(self):
        """Возвращает человекочитаемую строку 'Был(а) X назад'."""
        if self.hide_online:
            return 'Был(а) недавно'

        if self.last_seen is None:
            return ''

        now = timezone.now()
        diff = now - self.last_seen
        seconds = int(diff.total_seconds())

        # Если пользователь онлайн (< 5 минут) — не показываем last_seen
        if seconds < 300:
            return ''
        elif seconds < 3600:
            minutes = seconds // 60
            return f'Был(а) {_pluralize_ru(minutes, "минуту", "минуты", "минут")} назад'
        elif seconds < 86400:
            hours = seconds // 3600
            return f'Был(а) {_pluralize_ru(hours, "час", "часа", "часов")} назад'
        elif seconds < 2592000:  # 30 дней
            days = seconds // 86400
            return f'Был(а) {_pluralize_ru(days, "день", "дня", "дней")} назад'
        else:
            return f'Был(а) {self.last_seen.strftime("%d.%m.%Y")}'

    def get_online_status_for_viewer(self, viewer_profile=None):
        """
        Возвращает (is_online, last_seen_display) с учётом приватности.
        Если у МЕНЯ скрыт онлайн — все для меня тоже 'Был(а) недавно'.
        Если у собеседника скрыт онлайн — он тоже 'Был(а) недавно'.
        """
        # Если собеседник скрыл свой онлайн
        if self.hide_online:
            return False, 'Был(а) недавно'

        # Если зритель сам скрыл свой онлайн — для него все тоже "Был(а) недавно"
        if viewer_profile and viewer_profile.hide_online:
            return False, 'Был(а) недавно'

        # Обычная логика
        return self.is_online(), self.get_last_seen_display()


class Wishlist(models.Model):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='wishlist_items')
    product = models.ForeignKey('main.Product', on_delete=models.CASCADE)
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'product')
        ordering = ['-added_at']

    def __str__(self):
        return f"{self.user.email} - {self.product.name}"
    

class EmailVerification(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="email_verification"
    )
    code = models.CharField(max_length=6)
    created_at = models.DateTimeField(default=timezone.now)
    send_count = models.PositiveIntegerField(default=0)
    locked_until = models.DateTimeField(blank=True, null=True)

    def generate_code(self):
        self.code = f"{random.randint(0, 999999):06d}"
        self.created_at = timezone.now()
        self.send_count += 1
        self.save()

    def is_expired(self):
        return (timezone.now() - self.created_at).seconds > 600  # 10 минут

    def is_locked(self):
        if self.locked_until and timezone.now() < self.locked_until:
            return True
        return False

    def can_send(self):
        """Можно ли отправить ещё одно письмо (лимит 3, потом блокировка на 120 мин)"""
        if self.is_locked():
            return False
        if self.send_count >= 10:
            self.locked_until = timezone.now() + timedelta(minutes=3)
            self.save()
            return False
        return True

    def reset_if_unlocked(self):
        """Сбросить счётчик, если блокировка истекла"""
        if self.locked_until and timezone.now() >= self.locked_until:
            self.send_count = 0
            self.locked_until = None
            self.save()


class PasswordResetAttempt(models.Model):
    """Отслеживание попыток восстановления пароля по email"""
    email = models.EmailField()
    attempt_count = models.PositiveIntegerField(default=0)
    locked_until = models.DateTimeField(blank=True, null=True)
    last_attempt_at = models.DateTimeField(default=timezone.now)

    class Meta:
        verbose_name = 'Попытка восстановления пароля'
        verbose_name_plural = 'Попытки восстановления пароля'

    def is_locked(self):
        if self.locked_until and timezone.now() < self.locked_until:
            return True
        return False

    def can_attempt(self):
        """Можно ли сделать ещё одну попытку (лимит 3, потом блокировка на 120 мин)"""
        if self.is_locked():
            return False
        # Сброс если блокировка истекла
        if self.locked_until and timezone.now() >= self.locked_until:
            self.attempt_count = 0
            self.locked_until = None
            self.save()
        if self.attempt_count >= 10:
            self.locked_until = timezone.now() + timedelta(minutes=3)
            self.save()
            return False
        return True

    def record_attempt(self):
        self.attempt_count += 1
        self.last_attempt_at = timezone.now()
        self.save()


class Deal(models.Model):
    """
    Модель сделки — личная встреча для безвозмездной передачи вещи.
    Инициатор (получатель) запрашивает вещь у владельца, они договариваются
    о месте и времени встречи.
    """
    class DealStatus(models.TextChoices):
        ACTIVE = 'active', 'Активная'
        COMPLETED = 'completed', 'Выполнена'
        CANCELLED = 'cancelled', 'Отменена'

    deal_code = models.CharField(
        max_length=12, unique=True, editable=False,
        verbose_name='Код сделки'
    )
    product = models.ForeignKey(
        'main.Product',
        on_delete=models.CASCADE,
        related_name='deals',
        verbose_name='Вещь'
    )
    initiator = models.ForeignKey(
        CustomUser,
        on_delete=models.CASCADE,
        related_name='deals_as_receiver',
        verbose_name='Получатель (инициатор)'
    )
    owner = models.ForeignKey(
        CustomUser,
        on_delete=models.CASCADE,
        related_name='deals_as_giver',
        verbose_name='Владелец (отдающий)'
    )
    status = models.CharField(
        max_length=20,
        choices=DealStatus.choices,
        default=DealStatus.ACTIVE,
        verbose_name='Статус'
    )
    # Место и время встречи
    meeting_place = models.CharField(
        max_length=255,
        verbose_name='Место встречи',
        help_text='Например: корпус 3, 1 этаж, у входа'
    )
    meeting_date = models.DateTimeField(
        verbose_name='Дата и время встречи'
    )
    # Заметки
    initiator_note = models.TextField(
        max_length=500, blank=True,
        verbose_name='Сообщение от получателя'
    )
    owner_note = models.TextField(
        max_length=500, blank=True,
        verbose_name='Сообщение от владельца'
    )
    # Подтверждения встречи
    initiator_confirmed = models.BooleanField(
        default=False,
        verbose_name='Получатель подтвердил'
    )
    owner_confirmed = models.BooleanField(
        default=False,
        verbose_name='Владелец подтвердил'
    )
    # Метки времени
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(blank=True, null=True)
    cancelled_at = models.DateTimeField(blank=True, null=True)
    cancel_reason = models.TextField(
        max_length=500, blank=True,
        verbose_name='Причина отмены'
    )

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Сделка'
        verbose_name_plural = 'Сделки'

    def __str__(self):
        return f"Сделка {self.deal_code}: {self.product.name}"

    def save(self, *args, **kwargs):
        if not self.deal_code:
            self.deal_code = self._generate_deal_code()
        super().save(*args, **kwargs)

    def _generate_deal_code(self):
        """Генерирует уникальный код сделки вида D-XXXXXX"""
        while True:
            code = f"D-{random.randint(100000, 999999)}"
            if not Deal.objects.filter(deal_code=code).exists():
                return code

    def complete(self):
        """Завершить сделку — обе стороны подтвердили передачу"""
        self.status = self.DealStatus.COMPLETED
        self.completed_at = timezone.now()
        self.save()

    def cancel(self, reason=''):
        """Отменить сделку"""
        self.status = self.DealStatus.CANCELLED
        self.cancelled_at = timezone.now()
        self.cancel_reason = reason
        self.save()

    def check_both_confirmed(self):
        """Если обе стороны подтвердили — автозавершение сделки"""
        if self.initiator_confirmed and self.owner_confirmed:
            self.complete()
            return True
        return False


class Review(models.Model):
    """Модель отзыва — можно оставить как по заказу (legacy), так и по сделке"""
    order = models.OneToOneField(
        'orders.Order',
        on_delete=models.CASCADE,
        related_name='review',
        blank=True, null=True
    )
    deal = models.OneToOneField(
        'Deal',
        on_delete=models.CASCADE,
        related_name='review',
        blank=True, null=True,
        verbose_name='Сделка'
    )
    reviewer = models.ForeignKey(
        CustomUser,
        on_delete=models.CASCADE,
        related_name='reviews_given',
        verbose_name='Автор отзыва'
    )
    seller = models.ForeignKey(
        CustomUser,
        on_delete=models.CASCADE,
        related_name='reviews_received',
        verbose_name='Продавец'
    )
    rating = models.PositiveIntegerField(
        verbose_name='Оценка',
        choices=[(i, str(i)) for i in range(1, 6)]
    )
    comment = models.TextField(
        max_length=1000,
        verbose_name='Комментарий'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Отзыв'
        verbose_name_plural = 'Отзывы'

    def __str__(self):
        return f"Отзыв от {self.reviewer.email} для {self.seller.email} - {self.rating} звезд"
    

class ReviewDispute(AutoCompressImagesMixin, models.Model):
    """Обращение на оспаривание отзыва"""
    class DisputeStatus(models.TextChoices):
        PENDING = 'pending', 'На рассмотрении'
        APPROVED = 'approved', 'Одобрено'
        REJECTED = 'rejected', 'Отклонено'

    review = models.ForeignKey(
        'Review',
        on_delete=models.CASCADE,
        related_name='disputes',
        verbose_name='Отзыв'
    )
    author = models.ForeignKey(
        CustomUser,
        on_delete=models.CASCADE,
        related_name='review_disputes',
        verbose_name='Автор обращения'
    )
    reason = models.TextField(
        max_length=2000,
        verbose_name='Причина оспаривания'
    )
    image1 = models.ImageField(
        upload_to='dispute_images/',
        blank=True,
        null=True,
        verbose_name='Фото 1'
    )
    image2 = models.ImageField(
        upload_to='dispute_images/',
        blank=True,
        null=True,
        verbose_name='Фото 2'
    )
    image3 = models.ImageField(
        upload_to='dispute_images/',
        blank=True,
        null=True,
        verbose_name='Фото 3'
    )
    status = models.CharField(
        max_length=20,
        choices=DisputeStatus.choices,
        default=DisputeStatus.PENDING,
        verbose_name='Статус'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    moderator_comment = models.TextField(
        blank=True,
        null=True,
        verbose_name='Комментарий модератора'
    )

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Оспаривание отзыва'
        verbose_name_plural = 'Оспаривания отзывов'

    def __str__(self):
        return f"Оспаривание отзыва #{self.review.id} от {self.author.email}"


class EcoStatsAdjustment(models.Model):
    """Ручные корректировки эко-статистики пользователя"""
    user = models.OneToOneField(
        CustomUser,
        on_delete=models.CASCADE,
        related_name='eco_adjustment'
    )
    water_adjustment = models.IntegerField(default=0, verbose_name='Корректировка воды (л)')
    oil_adjustment = models.IntegerField(default=0, verbose_name='Корректировка нефти (кг)')
    trees_adjustment = models.DecimalField(default=0, max_digits=10, decimal_places=2, verbose_name='Корректировка деревьев')
    co2_adjustment = models.IntegerField(default=0, verbose_name='Корректировка CO2 (кг)')
    energy_adjustment = models.IntegerField(default=0, verbose_name='Корректировка энергии (кВт·ч)')
    money_adjustment = models.IntegerField(default=0, verbose_name='Корректировка денег (руб)')
    
    class Meta:
        verbose_name = 'Корректировка эко-статистики'
        verbose_name_plural = 'Корректировки эко-статистики'
    
    def __str__(self):
        return f"Корректировка для {self.user.email}"
