from django.contrib.auth.decorators import login_required
from django.template.response import TemplateResponse
from django.http import HttpResponseRedirect
from django.urls import reverse

from users.models import Deal
from users.eco_coefficients import get_eco_coefficients


@login_required(login_url='/users/login')
def eco_stats_view(request):
    if request.method == 'GET' and not request.headers.get('HX-Request'):
        return HttpResponseRedirect(reverse('users:profile') + '?section=eco_stats')
    
    completed_deals = Deal.objects.filter(
        initiator=request.user,
        status=Deal.DealStatus.COMPLETED
    ).select_related('product__category')
    
    clothing_count = 0
    shoes_count = 0
    books_count = 0
    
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
            
        category_slug = product.category.slug.lower()
        
        if category_slug == 'odezhda' or 'одежда' in category_slug:
            coefficients = get_eco_coefficients(product.sub_category)
            clothing_count += 1
            water_saved += coefficients.get('water', 0)
            co2_saved += coefficients.get('co2', 0)
            energy_saved += coefficients.get('energy', 0)
            total_savings += coefficients.get('avg_price', 2000)
            
        elif category_slug == 'obuv' or 'обувь' in category_slug:
            coefficients = get_eco_coefficients(product.sub_category)
            shoes_count += 1
            oil_saved += coefficients.get('oil', 0)
            co2_saved += coefficients.get('co2', 0)
            energy_saved += coefficients.get('energy', 0)
            total_savings += coefficients.get('avg_price', 3000)
            
        elif category_slug == 'knigi' or 'книг' in category_slug:
            books_count += 1
            trees_saved += 0.05
            co2_saved += 2.5
            energy_saved += 5
            total_savings += 500
    
    context = {
        'total_completed_deals': completed_deals.count(),
        'clothing_count': clothing_count,
        'shoes_count': shoes_count,
        'books_count': books_count,
        'water_saved': water_saved,
        'oil_saved': oil_saved,
        'trees_saved': trees_saved,
        'co2_saved': co2_saved,
        'energy_saved': energy_saved,
        'total_savings': total_savings,
    }
    
    return TemplateResponse(request, 'users/partials/eco_stats.html', context)
