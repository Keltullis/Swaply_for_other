"""
Универсальное автосжатие картинок для всех ImageField в проекте.
"""

import logging
import os

from django.conf import settings
from django.db import models
from PIL import Image, ImageOps

logger = logging.getLogger(__name__)


def compress_image_file(path, max_size=(1600, 1600), quality=82):
    """Сжимает картинку по пути path in-place. Возвращает (before, after)."""
    if not os.path.exists(path):
        return None

    before = os.path.getsize(path)

    img = Image.open(path)
    original_format = img.format or 'JPEG'

    # Автоматически разворачиваем картинку по EXIF (если телефон/камера её перевернули)
    img = ImageOps.exif_transpose(img)

    if img.width > max_size[0] or img.height > max_size[1]:
        img.thumbnail(max_size, Image.LANCZOS)

    if img.mode in ('RGBA', 'LA', 'P'):
        img = img.convert('RGBA')
        background = Image.new('RGB', img.size, (255, 255, 255))
        background.paste(img, mask=img.split()[-1])
        img = background
    elif img.mode != 'RGB':
        img = img.convert('RGB')

    if original_format.upper() == 'PNG':
        img.save(path, format='PNG', optimize=True)
    else:
        img.save(path, format='JPEG', quality=quality, optimize=True)

    after = os.path.getsize(path)
    return before, after


class AutoCompressImagesMixin:
    """Миксин: сжимает все ImageField при сохранении модели."""

    IMAGE_COMPRESSION_RULES = {}
    IMAGE_COMPRESSION_SKIP = set()

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._original_image_names = {}
        for field in self._meta.get_fields():
            if isinstance(field, models.ImageField):
                try:
                    f = getattr(self, field.name)
                    self._original_image_names[field.name] = f.name if f else None
                except Exception:
                    pass

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)

        defaults = getattr(settings, 'IMAGE_COMPRESSION', {})
        default_max = defaults.get('max_size', (1600, 1600))
        default_quality = defaults.get('quality', 82)

        for field in self._meta.get_fields():
            if not isinstance(field, models.ImageField):
                continue
            field_name = field.name
            if field_name in self.IMAGE_COMPRESSION_SKIP:
                continue

            current = getattr(self, field_name, None)
            if not current or not current.name:
                continue

            if self._original_image_names.get(field_name) == current.name:
                continue

            rule = self.IMAGE_COMPRESSION_RULES.get(field_name, {})
            max_size = rule.get('max_size', default_max)
            quality = rule.get('quality', default_quality)

            try:
                result = compress_image_file(current.path, max_size, quality)
                if result:
                    before, after = result
                    logger.info(
                        'Сжатие %s.%s: %d -> %d байт (%.0f%%)',
                        self.__class__.__name__, field_name,
                        before, after, (1 - after / before) * 100,
                    )
                    self._original_image_names[field_name] = current.name
            except Exception as e:
                logger.warning('Не удалось сжать %s.%s: %s',
                               self.__class__.__name__, field_name, e)
