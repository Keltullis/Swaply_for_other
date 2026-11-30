from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.utils.html import format_html
from django.urls import reverse
from django import forms
from .models import CustomUser, Wishlist, Review, ReviewDispute, Deal, UserProfile, EcoStatsAdjustment
from .eco_coefficients import get_eco_coefficients


class EcoStatsAdjustmentInline(admin.StackedInline):
    model = EcoStatsAdjustment
    can_delete = False
    verbose_name = "Корректировка эко-статистики"
    verbose_name_plural = "Корректировка эко-статистики"
    fieldsets = (
        (None, {
            'fields': (
                'water_adjustment',
                'oil_adjustment', 
                'trees_adjustment',
                'co2_adjustment',
                'energy_adjustment',
                'money_adjustment'
            ),
            'description': 'Положительные числа - увеличивают статистику, отрицательные - уменьшают'
        }),
    )


class CustomUserAdmin(UserAdmin):
    list_display = ('email', 'first_name', 'last_name', 'country', 'is_moderator', 'is_blocked', 'is_staff', 'eco_score')
    list_filter = ('country', 'is_moderator', 'is_blocked', 'is_staff')
    search_fields = ('email', 'first_name', 'last_name', 'company', 'city', 'country')
    ordering = ('email',)
    
    fieldsets = (
        (None, {'fields': ('email', 'password')}),
        ('Personal Info', {
            'fields': ('first_name', 'last_name', 'company', 'address1',
                       'address2', 'city', 'country', 'province', 'postal_code',
                       'phone')
        }),
        ('Permissions', {
            'fields': ('is_active', 'is_staff', 'is_superuser', 'is_moderator',
                       'groups', 'user_permissions')
        }),
        ('Блокировка', {
            'fields': ('is_blocked', 'block_reason', 'blocked_at'),
            'classes': ('collapse',)
        }),
        ('Important dates', {
            'fields': ('last_login', 'date_joined')
        }),
    )
    
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('email', 'first_name', 'last_name', 'password1',
                       'password2', 'is_staff', 'is_active', 'is_moderator'),
        }),
    )
    
    inlines = [EcoStatsAdjustmentInline]

    def eco_score(self, obj):
        from .models import Deal
        completed_deals = Deal.objects.filter(
            owner=obj,
            status=Deal.DealStatus.COMPLETED
        )
        count = completed_deals.count()
        if count == 0:
            return format_html('<span style="color: #666;">0</span>')
        elif count < 3:
            return format_html('<span style="color: #FFA500;">{}</span>', count)
        elif count < 10:
            return format_html('<span style="color: #D2C4B3;">{}</span>', count)
        else:
            return format_html('<span style="color: #4CAF50;">{}</span>', count)
    
    eco_score.short_description = "Сделок"

    def save_model(self, request, obj, form, change):
        if change and 'is_blocked' in form.changed_data:
            if not obj.is_blocked:
                obj.is_active = True
                obj.block_reason = ''
                obj.blocked_at = None
        super().save_model(request, obj, form, change)

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        if 'username' in form.base_fields:
            form.base_fields['username'].disabled = True
        return form


class WishlistAdmin(admin.ModelAdmin):
    list_display = ('user', 'product', 'added_at')
    list_filter = ('added_at',)
    search_fields = ('user__email', 'product__name')
    ordering = ('-added_at',)
    raw_id_fields = ('user', 'product')


class ReviewAdmin(admin.ModelAdmin):
    list_display = ('reviewer', 'seller', 'rating', 'created_at')
    list_filter = ('rating', 'created_at')
    search_fields = ('reviewer__email', 'seller__email', 'comment')
    ordering = ('-created_at',)
    raw_id_fields = ('reviewer', 'seller', 'order', 'deal')
    readonly_fields = ('created_at', 'updated_at')


class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'location', 'gender', 'birth_date')
    list_filter = ('gender',)
    search_fields = ('user__email', 'user__first_name', 'user__last_name', 'location', 'bio')
    raw_id_fields = ('user',)
    readonly_fields = ('user',)


class ReviewDisputeAdmin(admin.ModelAdmin):
    list_display = ('review', 'author', 'status', 'created_at')
    list_filter = ('status', 'created_at')
    search_fields = ('author__email', 'reason')
    ordering = ('-created_at',)
    raw_id_fields = ('review', 'author')
    readonly_fields = ('created_at', 'updated_at')


class DealAdmin(admin.ModelAdmin):
    list_display = ('deal_code', 'product', 'initiator', 'owner', 'status', 'meeting_date', 'created_at')
    list_filter = ('status', 'created_at', 'meeting_date')
    search_fields = ('deal_code', 'initiator__email', 'owner__email', 'product__name', 'meeting_place')
    ordering = ('-created_at',)
    raw_id_fields = ('product', 'initiator', 'owner')
    readonly_fields = ('deal_code', 'created_at', 'updated_at', 'completed_at', 'cancelled_at')
    fieldsets = (
        ('Основное', {
            'fields': ('deal_code', 'product', 'initiator', 'owner', 'status')
        }),
        ('Встреча', {
            'fields': ('meeting_place', 'meeting_date')
        }),
        ('Сообщения', {
            'fields': ('initiator_note', 'owner_note'),
            'classes': ('collapse',)
        }),
        ('Подтверждения', {
            'fields': ('initiator_confirmed', 'owner_confirmed')
        }),
        ('Даты', {
            'fields': ('created_at', 'updated_at', 'completed_at', 'cancelled_at', 'cancel_reason'),
            'classes': ('collapse',)
        }),
    )


class EcoStatsAdjustmentAdmin(admin.ModelAdmin):
    list_display = ('user', 'water_adjustment', 'oil_adjustment', 'trees_adjustment', 'co2_adjustment', 'energy_adjustment', 'money_adjustment')
    list_filter = ('user',)
    search_fields = ('user__email',)
    raw_id_fields = ('user',)


admin.site.register(CustomUser, CustomUserAdmin)
admin.site.register(Wishlist, WishlistAdmin)
admin.site.register(Review, ReviewAdmin)
admin.site.register(UserProfile, UserProfileAdmin)
admin.site.register(ReviewDispute, ReviewDisputeAdmin)
admin.site.register(Deal, DealAdmin)
admin.site.register(EcoStatsAdjustment, EcoStatsAdjustmentAdmin)
