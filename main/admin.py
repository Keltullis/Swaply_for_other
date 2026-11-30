from django.contrib import admin
from .models import Category, Size, Product, \
    ProductImage, ProductSize, ContactMessage, BlogPost, BlogPostImage, BlogPostVideo


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 1


class ProductSizeInline(admin.TabularInline):
    model = ProductSize
    extra = 1


class ProductAdmin(admin.ModelAdmin):
    list_display = ['name', 'category', 'color', 'has_size']
    list_filter = ['category', 'color', 'has_size']
    search_fields = ['name', 'color', 'description']
    prepopulated_fields = {'slug': ('name',)}
    list_editable = ['has_size']
    inlines = [ProductImageInline, ProductSizeInline]


class CategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'slug']
    prepopulated_fields = {'slug': ('name',)}


class SizeAdmin(admin.ModelAdmin):
    list_display = ['name']


class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ['email', 'phone', 'created_at', 'is_read']
    list_filter = ['is_read', 'created_at']
    search_fields = ['email', 'phone', 'message']
    readonly_fields = ['created_at']
    list_editable = ['is_read']
    
    fieldsets = (
        ('Контактная информация', {
            'fields': ('phone', 'email')
        }),
        ('Сообщение', {
            'fields': ('message',)
        }),
        ('Статус', {
            'fields': ('is_read', 'created_at')
        }),
    )


class BlogPostImageInline(admin.TabularInline):
    model = BlogPostImage
    extra = 1
    fields = ['image', 'caption', 'order']
    ordering = ['order']


class BlogPostVideoInline(admin.TabularInline):
    model = BlogPostVideo
    extra = 1
    fields = ['video_type', 'video_file', 'video_url', 'thumbnail', 'caption', 'order']
    ordering = ['order']


class BlogPostAdmin(admin.ModelAdmin):
    list_display = ['title', 'author', 'created_at', 'is_published', 'media_count']
    list_filter = ['is_published', 'created_at']
    search_fields = ['title', 'excerpt', 'content']
    prepopulated_fields = {'slug': ('title',)}
    list_editable = ['is_published']
    inlines = [BlogPostImageInline, BlogPostVideoInline]
    
    fieldsets = (
        ('Основная информация', {
            'fields': ('title', 'slug', 'author', 'cover_image')
        }),
        ('Контент', {
            'fields': ('excerpt', 'content')
        }),
        ('Публикация', {
            'fields': ('is_published',)
        }),
    )
    
    def media_count(self, obj):
        images = obj.images.count()
        videos = obj.videos.count()
        return f"{images} фото, {videos} видео"
    media_count.short_description = 'Медиа'


admin.site.register(Category, CategoryAdmin)
admin.site.register(Size, SizeAdmin)
admin.site.register(Product, ProductAdmin)
admin.site.register(ContactMessage, ContactMessageAdmin)
admin.site.register(BlogPost, BlogPostAdmin)
