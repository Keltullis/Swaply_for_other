from django.contrib import admin
from .models import Manager, FAQCategory, FAQ, SupportSession, SupportMessage


@admin.register(Manager)
class ManagerAdmin(admin.ModelAdmin):
    list_display = ['display_name', 'telegram_username', 'is_owner', 'is_active', 'telegram_chat_id']
    list_filter = ['is_owner', 'is_active']
    search_fields = ['display_name', 'telegram_username']
    readonly_fields = ['telegram_chat_id', 'created_at']


@admin.register(FAQCategory)
class FAQCategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'order']
    ordering = ['order', 'name']


@admin.register(FAQ)
class FAQAdmin(admin.ModelAdmin):
    list_display = ['question', 'category', 'order', 'is_active']
    list_filter = ['category', 'is_active']
    search_fields = ['question', 'answer', 'keywords']
    ordering = ['category__order', 'order']


class SupportMessageInline(admin.TabularInline):
    model = SupportMessage
    extra = 0
    readonly_fields = ['sender', 'text', 'manager', 'created_at']
    can_delete = False


@admin.register(SupportSession)
class SupportSessionAdmin(admin.ModelAdmin):
    list_display = ['id', 'user', 'status', 'manager', 'created_at', 'closed_at']
    list_filter = ['status', 'manager']
    search_fields = ['user__username', 'user__email']
    readonly_fields = ['created_at', 'updated_at']
    inlines = [SupportMessageInline]


@admin.register(SupportMessage)
class SupportMessageAdmin(admin.ModelAdmin):
    list_display = ['session', 'sender', 'text_preview', 'created_at']
    list_filter = ['sender', 'session__status']
    search_fields = ['text']
    readonly_fields = ['created_at']
    
    def text_preview(self, obj):
        return obj.text[:50] + '...' if len(obj.text) > 50 else obj.text
    text_preview.short_description = 'Текст'

