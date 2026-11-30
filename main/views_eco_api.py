from django.http import JsonResponse
from django.utils import timezone
from django.db.models import Count

from users.models import Deal
from users.eco_coefficients import get_eco_coefficients


def get_global_eco_stats():
    """
    Вычисляет глобальную экологическую статистику со всех завершённых сделок
    """
    completed_deals = Deal.objects.filter(
        status=Deal.DealStatus.COMPLETED
    ).select_related('product__category')
    
    water_saved = 0
    oil_saved = 0
    trees_saved = 0
    co2_saved = 0
    energy_saved = 0
    total_savings = 0
    
    for deal in completed_deals:
        product = deal.product
        if not product or not product.category:
            continue
            
        category_slug = product.category.slug.lower() if product.category.slug else ''
        
        # Одежда
        if category_slug == 'odezhda' or 'одежда' in category_slug:
            coefficients = get_eco_coefficients(product.sub_category)
            water_saved += coefficients.get('water', 0)
            co2_saved += coefficients.get('co2', 0)
            energy_saved += coefficients.get('energy', 0)
            total_savings += coefficients.get('avg_price', 2000)
            
        # Обувь
        elif category_slug == 'obuv' or 'обувь' in category_slug:
            coefficients = get_eco_coefficients(product.sub_category)
            oil_saved += coefficients.get('oil', 0)
            co2_saved += coefficients.get('co2', 0)
            energy_saved += coefficients.get('energy', 0)
            total_savings += coefficients.get('avg_price', 3000)
            
        # Книги
        elif category_slug == 'knigi' or 'книг' in category_slug:
            trees_saved += 0.05
            co2_saved += 2.5
            energy_saved += 5
            total_savings += 500
            
        # Электроника
        elif category_slug == 'elektronika' or 'электроник' in category_slug:
            co2_saved += 50
            energy_saved += 100
            total_savings += 5000
            
        # Другие категории - базовые значения
        else:
            co2_saved += 5
            energy_saved += 10
            total_savings += 1000
    
    return {
        'water_saved': water_saved,
        'oil_saved': oil_saved,
        'trees_saved': trees_saved,
        'co2_saved': co2_saved,
        'energy_saved': energy_saved,
        'total_savings': total_savings,
    }


def get_monthly_savings():
    """
    Вычисляет экономию по месяцам текущего года (январь-декабрь)
    """
    current_year = timezone.now().year
    current_month = timezone.now().month
    monthly_savings = [0] * 12  # Январь - Декабрь = 12 месяцев
    
    completed_deals = Deal.objects.filter(
        status=Deal.DealStatus.COMPLETED,
        completed_at__year=current_year
    ).select_related('product__category')
    
    for deal in completed_deals:
        if not deal.completed_at:
            continue
            
        month_index = deal.completed_at.month - 1  # Январь = 0, Февраль = 1, ...
        if month_index < 0 or month_index > 11:
            continue
            
        product = deal.product
        if not product or not product.category:
            continue
            
        category_slug = product.category.slug.lower() if product.category.slug else ''
        savings = 0
        
        if category_slug == 'odezhda' or 'одежда' in category_slug:
            coefficients = get_eco_coefficients(product.sub_category)
            savings = coefficients.get('avg_price', 2000)
        elif category_slug == 'obuv' or 'обувь' in category_slug:
            coefficients = get_eco_coefficients(product.sub_category)
            savings = coefficients.get('avg_price', 3000)
        elif category_slug == 'knigi' or 'книг' in category_slug:
            savings = 500
        elif category_slug == 'elektronika' or 'электроник' in category_slug:
            savings = 5000
        else:
            savings = 1000
        
        monthly_savings[month_index] += savings
    
    return monthly_savings, current_month


def get_category_stats():
    """
    Вычисляет статистику по категориям товаров из завершённых сделок
    """
    completed_deals = Deal.objects.filter(
        status=Deal.DealStatus.COMPLETED
    ).select_related('product__category')
    
    category_counts = {}
    total_items = 0
    
    for deal in completed_deals:
        product = deal.product
        if not product or not product.category:
            continue
        
        category_name = product.category.name
        category_slug = product.category.slug.lower() if product.category.slug else ''
        
        # Нормализуем названия категорий
        if category_slug == 'odezhda' or 'одежда' in category_slug.lower():
            category_key = 'Одежда'
        elif category_slug == 'obuv' or 'обувь' in category_slug.lower():
            category_key = 'Обувь'
        elif category_slug == 'knigi' or 'книг' in category_slug.lower():
            category_key = 'Книги'
        elif category_slug == 'elektronika' or 'электроник' in category_slug.lower():
            category_key = 'Электроника'
        elif category_slug == 'aksessuary' or 'аксессуар' in category_slug.lower():
            category_key = 'Аксессуары'
        elif category_slug == 'sport' or 'спорт' in category_slug.lower():
            category_key = 'Спорт'
        else:
            category_key = 'Другое'
        
        if category_key not in category_counts:
            category_counts[category_key] = 0
        category_counts[category_key] += 1
        total_items += 1
    
    # Конвертируем в проценты
    categories = []
    colors = {
        'Одежда': '#C9A227',
        'Обувь': '#8B7355',
        'Книги': '#6B8E23',
        'Электроника': '#4682B4',
        'Аксессуары': '#9370DB',
        'Спорт': '#20B2AA',
        'Другое': '#708090'
    }
    
    for category, count in sorted(category_counts.items(), key=lambda x: x[1], reverse=True):
        percentage = round((count / total_items * 100) if total_items > 0 else 0, 1)
        categories.append({
            'name': category,
            'count': count,
            'percentage': percentage,
            'color': colors.get(category, '#708090')
        })
    
    return categories, total_items


def eco_stats_api(request):
    """
    API endpoint для получения экологической статистики
    Возвращает JSON с данными для графиков
    """
    eco_stats = get_global_eco_stats()
    monthly_savings, current_month = get_monthly_savings()
    categories, total_items = get_category_stats()
    
    max_savings = max(monthly_savings) if any(monthly_savings) else 1000
    
    # Названия месяцев
    month_names = ['Янв', 'Фев', 'Мар', 'Апр', 'Май', 'Июн', 'Июл', 'Авг', 'Сен', 'Окт', 'Ноя', 'Дек']
    
    return JsonResponse({
        # Данные для графика ресурсов
        'water_saved': round(eco_stats['water_saved'], 1),
        'oil_saved': round(eco_stats['oil_saved'], 2),
        'trees_saved': round(eco_stats['trees_saved'], 2),
        'co2_saved': round(eco_stats['co2_saved'], 1),
        'energy_saved': round(eco_stats['energy_saved'], 1),
        'total_savings': round(eco_stats['total_savings']),
        
        # Данные для графика экономии по месяцам
        'monthly_savings': monthly_savings,
        'month_names': month_names,
        'current_month': current_month,
        'max_monthly_savings': max_savings,
        'mid_monthly_savings': max_savings // 2,
        
        # Данные для круговой диаграммы категорий
        'categories': categories,
        'total_items': total_items,
    })
