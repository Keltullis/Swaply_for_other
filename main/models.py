from django.db import models
from avito.image_utils import AutoCompressImagesMixin
from django.utils.text import slugify
from django.conf import settings

try:
    from unidecode import unidecode
    HAS_UNIDECODE = True
except ImportError:
    HAS_UNIDECODE = False


class Category(models.Model):
    name = models.CharField(max_length=100)
    slug = models.CharField(max_length=100, unique=True)

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name, allow_unicode=True)
        super().save(*args, **kwargs)
    
    def __str__(self):
        return self.name
    

class Size(models.Model):
    name = models.CharField(max_length=20)

    def __str__(self):
        return self.name
    

class ProductSize(models.Model):
    product = models.ForeignKey('Product', on_delete=models.CASCADE,
                                related_name='product_sizes')
    size = models.ForeignKey(Size, on_delete=models.CASCADE, null=True, blank=True)
    custom_size = models.CharField(max_length=50, blank=True, null=True)
    stock = models.PositiveIntegerField(default=0)

    def __str__(self):
        size_name = self.custom_size if self.custom_size else (self.size.name if self.size else "Без размера")
        return f"{size_name} ({self.stock} in stock) for {self.product.name}"


class Product(AutoCompressImagesMixin, models.Model):
    SUB_CATEGORY_CHOICES = [
        ('t_shirt', 'Футболка / Майка'),
        ('shirt', 'Рубашка / Блузка'),
        ('jacket', 'Куртка / Пальто'),
        ('coat', 'Пуховик / Зимняя куртка'),
        ('dress', 'Платье / Сарафан'),
        ('jeans', 'Джинсы'),
        ('trousers', 'Брюки / Штаны'),
        ('sweater', 'Свитер / Джемпер'),
        ('hoodie', 'Худи / Толстовка'),
        ('skirt', 'Юбка'),
        ('shorts', 'Шорты'),
        ('sportswear', 'Спортивная одежда'),
        ('sneakers', 'Кроссовки'),
        ('boots', 'Ботинки'),
        ('shoes', 'Туфли'),
        ('sandals', 'Сандалии / Босоножки'),
        ('winter_boots', 'Зимние сапоги'),
        ('slippers', 'Домашняя обувь'),
    ]
    
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, 
                              related_name='listings', null=True, blank=True)
    name = models.CharField(max_length=100)
    slug = models.CharField(max_length=100, unique=True)
    category = models.ForeignKey(Category, on_delete=models.CASCADE,
                                 related_name='products')
    sub_category = models.CharField(
        max_length=50,
        choices=SUB_CATEGORY_CHOICES,
        blank=True,
        null=True,
        verbose_name='Подкатегория'
    )
    color = models.CharField(max_length=100, blank=True, null=True)
    description = models.TextField(blank=True)
    main_image = models.ImageField(upload_to='products/main/')
    
    is_active = models.BooleanField(default=True)
    total_stock = models.PositiveIntegerField(default=0)
    has_size = models.BooleanField(default=True, verbose_name='Имеет размер', 
                                    help_text='Включите для одежды и товаров с размерами. Выключите для настольных игр, аксессуаров и т.д.')
    
    condition = models.CharField(max_length=50, blank=True, 
                                 choices=[
                                     ('new', 'Новое'),
                                     ('good', 'Хорошее'),
                                     ('fair', 'Удовлетворительное')
                                 ])
    material = models.CharField(max_length=100, blank=True)
    brand = models.CharField(max_length=100, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        if not self.slug:
            if HAS_UNIDECODE:
                transliterated_name = unidecode(self.name)
            else:
                transliterated_name = self.name
            
            base_slug = slugify(transliterated_name)
            
            if not base_slug:
                import uuid
                base_slug = f"product-{uuid.uuid4().hex[:8]}"
            
            slug = base_slug
            counter = 1
            while Product.objects.filter(slug=slug).exists():
                slug = f"{base_slug}-{counter}"
                counter += 1
            self.slug = slug
        
        if self.total_stock == 0 and self.is_active:
            self.is_active = False
            
        super().save(*args, **kwargs)
    
    def __str__(self):
        return self.name
    
    def is_available(self):
        return self.is_active and self.total_stock > 0
    
    def decrease_stock(self, quantity):
        if self.total_stock >= quantity:
            self.total_stock -= quantity
            if self.total_stock == 0:
                self.is_active = False
            self.save()
            return True
        return False


class ProductImage(AutoCompressImagesMixin, models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, 
                                related_name='images')
    image = models.ImageField(upload_to='products/extra/')


class ContactMessage(models.Model):
    phone = models.CharField(max_length=20, verbose_name='Телефон')
    email = models.EmailField(verbose_name='Email')
    message = models.TextField(verbose_name='Сообщение')
    ip_address = models.GenericIPAddressField(verbose_name='IP адрес', null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата создания')
    is_read = models.BooleanField(default=False, verbose_name='Прочитано')
    
    class Meta:
        verbose_name = 'Сообщение'
        verbose_name_plural = 'Сообщения от клиентов'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"Сообщение от {self.email} - {self.created_at.strftime('%d.%m.%Y %H:%M')}"


class BlogPost(AutoCompressImagesMixin, models.Model):
    title = models.CharField(max_length=200, verbose_name='Заголовок')
    slug = models.SlugField(max_length=200, unique=True, blank=True, verbose_name='URL')
    cover_image = models.ImageField(upload_to='blog/covers/', blank=True, null=True,
                                     verbose_name='Обложка', 
                                     help_text='Главное изображение для превью статьи')
    excerpt = models.TextField(max_length=300, verbose_name='Краткое описание')
    content = models.TextField(verbose_name='Полный текст статьи')
    author = models.CharField(max_length=100, default='Админ', verbose_name='Автор')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата создания')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Дата обновления')
    is_published = models.BooleanField(default=True, verbose_name='Опубликовано')
    
    class Meta:
        verbose_name = 'Статья'
        verbose_name_plural = 'Статьи блога'
        ordering = ['-created_at']
    
    def save(self, *args, **kwargs):
        if not self.slug:
            if HAS_UNIDECODE:
                transliterated_title = unidecode(self.title)
            else:
                transliterated_title = self.title
            
            base_slug = slugify(transliterated_title)
            
            if not base_slug:
                import uuid
                base_slug = f"post-{uuid.uuid4().hex[:8]}"
            
            slug = base_slug
            counter = 1
            while BlogPost.objects.filter(slug=slug).exists():
                slug = f"{base_slug}-{counter}"
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)
    
    def __str__(self):
        return self.title
    
    @property
    def image(self):
        return self.cover_image
    
    def get_all_media(self):
        images = list(self.images.all())
        videos = list(self.videos.all())
        all_media = images + videos
        return sorted(all_media, key=lambda x: x.order)
    
    def has_gallery(self):
        return self.images.count() > 0 or self.videos.count() > 0


class BlogPostImage(AutoCompressImagesMixin, models.Model):
    post = models.ForeignKey(BlogPost, on_delete=models.CASCADE, 
                             related_name='images', verbose_name='Статья')
    image = models.ImageField(upload_to='blog/gallery/', verbose_name='Изображение')
    caption = models.CharField(max_length=255, blank=True, verbose_name='Подпись',
                               help_text='Необязательная подпись к изображению')
    order = models.PositiveIntegerField(default=0, verbose_name='Порядок',
                                        help_text='Порядок отображения в галерее')
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        verbose_name = 'Изображение статьи'
        verbose_name_plural = 'Изображения статей'
        ordering = ['order', 'created_at']
    
    def __str__(self):
        return f"Изображение {self.order} для {self.post.title}"


class BlogPostVideo(AutoCompressImagesMixin, models.Model):
    VIDEO_TYPE_CHOICES = [
        ('file', 'Загруженный файл'),
        ('youtube', 'YouTube'),
        ('vimeo', 'Vimeo'),
    ]
    
    post = models.ForeignKey(BlogPost, on_delete=models.CASCADE, 
                             related_name='videos', verbose_name='Статья')
    video_type = models.CharField(max_length=20, choices=VIDEO_TYPE_CHOICES, 
                                   default='file', verbose_name='Тип видео')
    video_file = models.FileField(upload_to='blog/videos/', blank=True, null=True,
                                   verbose_name='Видео файл',
                                   help_text='Поддерживаемые форматы: MP4, WebM')
    video_url = models.URLField(blank=True, null=True, verbose_name='Ссылка на видео',
                                help_text='Ссылка на YouTube или Vimeo')
    thumbnail = models.ImageField(upload_to='blog/video_thumbs/', blank=True, null=True,
                                   verbose_name='Превью видео',
                                   help_text='Будет создано автоматически для загруженных видео')
    caption = models.CharField(max_length=255, blank=True, verbose_name='Подпись')
    order = models.PositiveIntegerField(default=0, verbose_name='Порядок')
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        verbose_name = 'Видео статьи'
        verbose_name_plural = 'Видео статей'
        ordering = ['order', 'created_at']
    
    def __str__(self):
        return f"Видео {self.order} для {self.post.title}"
    
    def get_embed_url(self):
        if self.video_type == 'youtube' and self.video_url:
            import re
            youtube_regex = r'(?:youtube\.com/watch\?v=|youtu\.be/)([a-zA-Z0-9_-]+)'
            match = re.search(youtube_regex, self.video_url)
            if match:
                return f"https://www.youtube.com/embed/{match.group(1)}"
        elif self.video_type == 'vimeo' and self.video_url:
            import re
            vimeo_regex = r'vimeo\.com/(\d+)'
            match = re.search(vimeo_regex, self.video_url)
            if match:
                return f"https://player.vimeo.com/video/{match.group(1)}"
        return None
