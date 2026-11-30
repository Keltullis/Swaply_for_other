"""
AJAX-вьюхи для AI-анализа изображений при создании объявления.

Добавить в urls.py:
    path('api/analyze-image/', views_ai.analyze_image_view, name='analyze_image'),
    path('api/remove-bg/', views_ai.remove_bg_view, name='remove_bg'),
"""

import base64
import io
import logging
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.core.files.uploadedfile import InMemoryUploadedFile

logger = logging.getLogger(__name__)


@login_required
@require_POST
def analyze_image_view(request):
    """
    AJAX-эндпоинт: принимает главное фото, возвращает JSON с:
    - category_slug: автоопределённая категория
    - color: доминантный цвет
    - image_cleaned_b64: base64 изображения без фона (для превью)
    
    Фронтенд отправляет FormData с полем 'image'.
    """
    image = request.FILES.get('image')
    if not image:
        return JsonResponse({'error': 'Изображение не загружено'}, status=400)
    
    # Ограничение размера файла (10MB)
    if image.size > 10 * 1024 * 1024:
        return JsonResponse({'error': 'Файл слишком большой (макс. 10 МБ)'}, status=400)
    
    # Проверяем формат
    allowed_types = ['image/jpeg', 'image/png', 'image/webp']
    if image.content_type not in allowed_types:
        return JsonResponse({'error': 'Допустимые форматы: JPEG, PNG, WebP'}, status=400)
    
    try:
        from .ai_utils import analyze_image
        
        result = analyze_image(image)
        
        response_data = {
            'category_slug': result.get('category_slug', ''),
            'color': result.get('color', ''),
            'image_cleaned_b64': '',
        }
        
        # Конвертируем очищенное изображение в base64 для превью
        if result.get('image_cleaned'):
            b64 = base64.b64encode(result['image_cleaned']).decode('utf-8')
            response_data['image_cleaned_b64'] = f"data:image/jpeg;base64,{b64}"
        
        return JsonResponse(response_data)
        
    except Exception as e:
        logger.error(f"Ошибка анализа изображения: {e}")
        return JsonResponse({
            'error': 'Ошибка обработки изображения',
            'category_slug': '',
            'color': '',
            'image_cleaned_b64': '',
        })


@login_required
@require_POST
def remove_bg_view(request):
    """
    AJAX-эндпоинт: удаляет фон с дополнительного фото.
    Принимает FormData с полем 'image', возвращает base64 результата.
    """
    image = request.FILES.get('image')
    if not image:
        return JsonResponse({'error': 'Изображение не загружено'}, status=400)
    
    if image.size > 10 * 1024 * 1024:
        return JsonResponse({'error': 'Файл слишком большой'}, status=400)
    
    try:
        from .ai_utils import remove_background
        
        cleaned = remove_background(image)
        
        if cleaned:
            b64 = base64.b64encode(cleaned).decode('utf-8')
            return JsonResponse({
                'image_b64': f"data:image/jpeg;base64,{b64}",
            })
        else:
            return JsonResponse({'error': 'Не удалось удалить фон'})
        
    except Exception as e:
        logger.error(f"Ошибка удаления фона: {e}")
        return JsonResponse({'error': 'Ошибка обработки'})
