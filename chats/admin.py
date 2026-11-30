from django.contrib import admin
from .models import Chat, Message, MessageImage, ChatComplaint


@admin.register(Chat)
class ChatAdmin(admin.ModelAdmin):
    list_display = ['id', 'get_participants', 'created_at']
    list_filter = ['created_at']
    filter_horizontal = ['participants']
    search_fields = ['participants__email']

    def get_participants(self, obj):
        participants_info = []
        for user in obj.participants.all():
            if user.email:
                display_name = f"{user.email}"
                if user.first_name or user.last_name:
                    name_parts = []
                    if user.first_name:
                        name_parts.append(user.first_name)
                    if user.last_name:
                        name_parts.append(user.last_name)
                    display_name = f"{' '.join(name_parts)} ({user.email})"
                participants_info.append(display_name)
            else:
                participants_info.append(f"User #{user.id}")
        return ", ".join(participants_info) if participants_info else "Нет участников"
    get_participants.short_description = 'Участники'


class MessageImageInline(admin.TabularInline):
    model = MessageImage
    extra = 0
    readonly_fields = ['image', 'created_at']


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ['id', 'chat', 'sender', 'text_preview', 'is_read', 'is_system', 'is_deleted', 'created_at']
    list_filter = ['is_read', 'is_system', 'is_deleted', 'created_at']
    search_fields = ['text', 'sender__email', 'sender__first_name', 'sender__last_name']
    readonly_fields = ['created_at']
    date_hierarchy = 'created_at'
    inlines = [MessageImageInline]

    def text_preview(self, obj):
        if obj.text:
            prefix = '[УДАЛЕНО] ' if obj.is_deleted else ''
            return prefix + (obj.text[:50] + '...' if len(obj.text) > 50 else obj.text)
        return "(без текста)"
    text_preview.short_description = 'Текст'

    fieldsets = (
        ('Основная информация', {
            'fields': ('chat', 'sender', 'text', 'deal')
        }),
        ('Статус', {
            'fields': ('is_read', 'is_system', 'is_deleted', 'is_pinned', 'is_edited'),
        }),
        ('Даты', {
            'fields': ('created_at',),
            'classes': ('collapse',)
        }),
    )


@admin.register(ChatComplaint)
class ChatComplaintAdmin(admin.ModelAdmin):
    list_display = ('id', 'chat', 'author', 'reported_user', 'status', 'created_at', 'reviewed_at')
    list_filter = ('status', 'created_at')
    search_fields = ('author__email', 'reported_user__email', 'reason')
    readonly_fields = ('created_at',)
    raw_id_fields = ('chat', 'author', 'reported_user')
