"""Пересжимает все существующие картинки в проекте (in-place)."""

import os

from django.apps import apps
from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import models

from avito.image_utils import compress_image_file


class Command(BaseCommand):
    help = 'Пересжимает все существующие ImageField в проекте'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true',
                            help='Только показать, что будет сжато, без записи')

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        defaults = getattr(settings, 'IMAGE_COMPRESSION', {})
        default_max = defaults.get('max_size', (1600, 1600))
        default_quality = defaults.get('quality', 82)

        total_before = 0
        total_after = 0
        total_files = 0

        for model in apps.get_models():
            image_fields = [f for f in model._meta.get_fields()
                            if isinstance(f, models.ImageField)]
            if not image_fields:
                continue

            try:
                count = model.objects.count()
            except Exception:
                continue
            if not count:
                continue

            self.stdout.write(self.style.MIGRATE_HEADING(
                f'\n{model._meta.label} ({count} объектов)'))

            for obj in model.objects.all().iterator():
                for field in image_fields:
                    field_file = getattr(obj, field.name, None)
                    if not field_file or not field_file.name:
                        continue
                    try:
                        path = field_file.path
                    except Exception:
                        continue
                    if not os.path.exists(path):
                        continue

                    before = os.path.getsize(path)
                    rule = getattr(model, 'IMAGE_COMPRESSION_RULES', {}).get(field.name, {})
                    max_size = rule.get('max_size', default_max)
                    quality = rule.get('quality', default_quality)

                    if dry_run:
                        self.stdout.write(
                            f'  [dry] {field.name} #{obj.pk}: '
                            f'{before // 1024} KB — {path}'
                        )
                        continue

                    try:
                        result = compress_image_file(path, max_size, quality)
                        if result:
                            b, a = result
                            total_before += b
                            total_after += a
                            total_files += 1
                            pct = (1 - a / b) * 100 if b else 0
                            self.stdout.write(
                                f'  {field.name} #{obj.pk}: '
                                f'{b // 1024} KB -> {a // 1024} KB ({pct:.0f}%)'
                            )
                    except Exception as e:
                        self.stderr.write(f'  Ошибка {field.name} #{obj.pk}: {e}')

        if not dry_run and total_files:
            saved = total_before - total_after
            self.stdout.write(self.style.SUCCESS(
                f'\nОбработано файлов: {total_files}\n'
                f'Было: {total_before / 1024 / 1024:.1f} MB\n'
                f'Стало: {total_after / 1024 / 1024:.1f} MB\n'
                f'Сэкономлено: {saved / 1024 / 1024:.1f} MB'
            ))
