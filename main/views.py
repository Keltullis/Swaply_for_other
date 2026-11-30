from django.shortcuts import get_object_or_404, redirect, render
from django.views.generic import TemplateView, DetailView, FormView
from django.http import HttpResponse, JsonResponse
from django.template.response import TemplateResponse
from .models import Category, Product, Size, BlogPost, ContactMessage
from .forms import ContactForm
from django.db.models import Q
from django.contrib import messages
from django.core.paginator import Paginator
from .smart_search import smart_search, get_search_suggestions
from users.models import Review

try:
    from moderator.models import ModerationStatus
    HAS_MODERATION = True
except ImportError:
    HAS_MODERATION = False


class IndexView(TemplateView):
    template_name = 'main/home.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['categories'] = Category.objects.all()
        context['current_category'] = None
        
        context['real_reviews'] = (
            Review.objects
            .exclude(comment='')
            .select_related('reviewer', 'reviewer__profile')
            .order_by('?')[:6]
        )
        
        return context

    def get(self, request, *args, **kwargs):
        context = self.get_context_data(**kwargs)
        if request.headers.get('HX-Request'):
            return TemplateResponse(request, 'main/home_content.html', context)
        return TemplateResponse(request, self.template_name, context)


class CatalogView(TemplateView):
    template_name = 'main/base.html'
    PRODUCTS_PER_PAGE = 32

    FILTER_MAPPING = {
        'color': lambda queryset, value: queryset.filter(color__icontains=value),
        'size': lambda queryset, value: queryset.filter(product_sizes__size__name__icontains=value),
        'material': lambda queryset, value: queryset.filter(material__icontains=value),
        'brand': lambda queryset, value: queryset.filter(brand__icontains=value),
        'condition': lambda queryset, value: queryset.filter(condition=value),
        'category': lambda queryset, value: queryset.filter(category__slug=value),
    }

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        category_slug = kwargs.get('category_slug')
        categories = Category.objects.all()
        
        products = Product.objects.filter(
            is_active=True,
            total_stock__gt=0
        )
        
        if HAS_MODERATION:
            products = products.filter(moderation__status=ModerationStatus.APPROVED)
        
        products = products.order_by('-created_at')
        
        current_category = None
        current_category_name = None

        if category_slug:
            current_category = get_object_or_404(Category, slug=category_slug)
            products = products.filter(category=current_category)
            current_category_name = current_category.name

        query = self.request.GET.get('q')
        search_analysis = None
        
        if query:
            products, search_analysis = smart_search(products, query)

        filter_params = {}
        for param, filter_func in self.FILTER_MAPPING.items():
            value = self.request.GET.get(param)
            if value:
                if param == 'category' and category_slug:
                    filter_params[param] = value
                    continue
                products = filter_func(products, value)
                filter_params[param] = value
            else:
                filter_params[param] = ''

        filter_params['q'] = query or ''

        products = products.distinct()
        total_products = products.count()

        page = self.request.GET.get('page', 1)
        paginator = Paginator(products, self.PRODUCTS_PER_PAGE)
        page_obj = paginator.get_page(page)

        context.update({
            'categories': categories,
            'products': page_obj,
            'page_obj': page_obj,
            'total_products': total_products,
            'current_category': category_slug,
            'current_category_name': current_category_name,
            'filter_params': filter_params,
            'search_query': query or '',
            'search_analysis': search_analysis,
            'is_smart_search': search_analysis.get('intent_matched', False) if search_analysis else False,
            'search_hints': search_analysis.get('search_hints', []) if search_analysis else [],
            'search_confidence': search_analysis.get('confidence_score', 0) if search_analysis else 0,
        })

        if self.request.GET.get('show_search') == 'true':
            context['show_search'] = True
        elif self.request.GET.get('reset_search') == 'true':
            context['reset_search'] = True
        
        return context

    def get(self, request, *args, **kwargs):
        context = self.get_context_data(**kwargs)
        if request.headers.get('HX-Request'):
            if context.get('show_search'):
                return TemplateResponse(request, 'main/search_input.html', context)
            elif context.get('reset_search'):
                return TemplateResponse(request, 'main/search_button.html', {})
            if request.GET.get('show_filters') == 'true':
                template = 'main/filter_modal.html'
            elif request.GET.get('page') and int(request.GET.get('page', 1)) > 1:
                template = 'main/partials/product_cards.html'
            else:
                template = 'main/main_catalog_content.html'
            return TemplateResponse(request, template, context)
        return TemplateResponse(request, 'main/main_catalog.html', context)


class ProductDetailView(DetailView):
    model = Product
    template_name = 'main/base.html'
    slug_field = 'slug'
    slug_url_kwarg = 'slug'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        product = self.get_object()
        context['categories'] = Category.objects.all()
        
        related_products = Product.objects.filter(
            category=product.category,
            is_active=True,
            total_stock__gt=0
        )
        
        if HAS_MODERATION:
            related_products = related_products.filter(moderation__status=ModerationStatus.APPROVED)
        
        related_products = related_products.exclude(id=product.id)[:4]
        
        context['related_products'] = related_products
        context['current_category'] = product.category.slug
        
        SIZE_CATEGORIES = ['odezhda', 'obuv', 'aksessuary']
        
        is_size_category = product.category.slug in SIZE_CATEGORIES
        context['show_size'] = is_size_category and product.has_size and product.product_sizes.exists()
        
        return context
    
    def get(self, request, *args, **kwargs):
        self.object = self.get_object()
        context = self.get_context_data(**kwargs)
        if request.headers.get('HX-Request'):
            return TemplateResponse(request, 'main/product_detail_content.html', context)
        return TemplateResponse(request, 'main/product_detail.html', context)


class AboutView(TemplateView):
    template_name = 'main/about.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['categories'] = Category.objects.all()
        context['current_category'] = None
        return context

    def get(self, request, *args, **kwargs):
        context = self.get_context_data(**kwargs)
        if request.headers.get('HX-Request'):
            return TemplateResponse(request, 'main/about_content.html', context)
        return TemplateResponse(request, self.template_name, context)


class TopUsersView(TemplateView):
    template_name = 'main/top_users.html'

    def get_top_users(self, limit=50, start_date=None):
        from collections import defaultdict
        from users.models import CustomUser, Deal
        from users.eco_coefficients import get_eco_coefficients

        deals_qs = Deal.objects.filter(status=Deal.DealStatus.COMPLETED)
        
        if start_date:
            deals_qs = deals_qs.filter(completed_at__gte=start_date)

        completed_deals = deals_qs.select_related('product__category', 'owner', 'initiator')

        stats = defaultdict(lambda: {
            'deals_given': 0,
            'deals_received': 0,
            'water_saved': 0,
            'oil_saved': 0,
            'trees_saved': 0,
            'co2_saved': 0,
            'energy_saved': 0,
            'total_savings': 0,
        })

        user_ids = set()

        for deal in completed_deals:
            product = deal.product
            if not product or not product.category:
                continue

            category_slug = (product.category.slug or '').lower()
            coefficients = get_eco_coefficients(product.sub_category)

            if deal.owner_id:
                user_ids.add(deal.owner_id)
                stats[deal.owner_id]['deals_given'] += 1

                if category_slug == 'odezhda' or 'одежда' in category_slug:
                    stats[deal.owner_id]['water_saved'] += coefficients.get('water', 0)
                    stats[deal.owner_id]['co2_saved'] += coefficients.get('co2', 0)
                    stats[deal.owner_id]['energy_saved'] += coefficients.get('energy', 0)
                    stats[deal.initiator_id]['total_savings'] += coefficients.get('avg_price', 2000)
                elif category_slug == 'obuv' or 'обувь' in category_slug:
                    stats[deal.owner_id]['oil_saved'] += coefficients.get('oil', 0)
                    stats[deal.owner_id]['co2_saved'] += coefficients.get('co2', 0)
                    stats[deal.owner_id]['energy_saved'] += coefficients.get('energy', 0)
                    stats[deal.initiator_id]['total_savings'] += coefficients.get('avg_price', 3000)
                elif category_slug == 'knigi' or 'книг' in category_slug:
                    stats[deal.owner_id]['trees_saved'] += 0.05
                    stats[deal.owner_id]['co2_saved'] += 2.5
                    stats[deal.owner_id]['energy_saved'] += 5
                    stats[deal.initiator_id]['total_savings'] += 500
                elif category_slug == 'elektronika' or 'электроник' in category_slug:
                    stats[deal.owner_id]['co2_saved'] += 50
                    stats[deal.owner_id]['energy_saved'] += 100
                    stats[deal.initiator_id]['total_savings'] += 5000
                else:
                    stats[deal.owner_id]['co2_saved'] += 5
                    stats[deal.owner_id]['energy_saved'] += 10
                    stats[deal.initiator_id]['total_savings'] += 1000

            if deal.initiator_id:
                user_ids.add(deal.initiator_id)
                stats[deal.initiator_id]['deals_received'] += 1

        users_qs = CustomUser.objects.filter(id__in=user_ids)
        user_map = {u.id: u for u in users_qs}

        result = []
        for uid, s in stats.items():
            if uid not in user_map:
                continue
            u = user_map[uid]
            total = s['deals_given'] + s['deals_received']
            result.append({
                'user': u,
                'total_deals': total,
                **s,
            })

        result.sort(key=lambda x: (x['total_deals'], x['deals_given']), reverse=True)
        return result[:limit]

    def get_context_data(self, **kwargs):
        from django.utils import timezone

        context = super().get_context_data(**kwargs)
        context['categories'] = Category.objects.all()
        context['current_category'] = None
        
        context['top_users_all_time'] = self.get_top_users(limit=50)
        
        now = timezone.now()
        start_of_month = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        context['top_users_monthly'] = self.get_top_users(limit=50, start_date=start_of_month)

        return context

    def get(self, request, *args, **kwargs):
        context = self.get_context_data(**kwargs)
        if request.headers.get('HX-Request'):
            return TemplateResponse(request, 'main/top_users_content.html', context)
        return TemplateResponse(request, self.template_name, context)


class BlogView(TemplateView):
    template_name = 'main/blog.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['categories'] = Category.objects.all()
        context['current_category'] = None
        
        posts = BlogPost.objects.filter(is_published=True).order_by('-created_at')
        
        paginator = Paginator(posts, 6)
        page_number = self.request.GET.get('page', 1)
        page_obj = paginator.get_page(page_number)
        
        context['posts'] = page_obj
        context['paginator'] = paginator
        
        return context

    def get(self, request, *args, **kwargs):
        context = self.get_context_data(**kwargs)
        if request.headers.get('HX-Request'):
            if request.GET.get('post_slug'):
                post_slug = request.GET.get('post_slug')
                post = get_object_or_404(BlogPost, slug=post_slug, is_published=True)
                return TemplateResponse(request, 'main/blog_post_modal.html', {'post': post})
            return TemplateResponse(request, 'main/blog_content.html', context)
        return TemplateResponse(request, self.template_name, context)


class ContactView(FormView):
    template_name = 'main/contact_us.html'
    form_class = ContactForm
    success_url = '/contact/'

    def _get_client_ip(self):
        x_forwarded_for = self.request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            return x_forwarded_for.split(',')[0].strip()
        return self.request.META.get('REMOTE_ADDR')

    def _has_existing_message(self):
        ip = self._get_client_ip()
        return ContactMessage.objects.filter(ip_address=ip).exists()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['categories'] = Category.objects.all()
        context['current_category'] = None
        context['already_sent'] = self._has_existing_message()
        return context

    def form_valid(self, form):
        if self._has_existing_message():
            if self.request.headers.get('HX-Request'):
                return TemplateResponse(
                    self.request,
                    'main/contact_already_sent.html',
                    {'categories': Category.objects.all()}
                )
            return redirect(self.success_url)

        obj = form.save(commit=False)
        obj.ip_address = self._get_client_ip()
        obj.save()

        if self.request.headers.get('HX-Request'):
            return TemplateResponse(
                self.request, 
                'main/contact_success.html',
                {'categories': Category.objects.all()}
            )
        return super().form_valid(form)

    def form_invalid(self, form):
        context = self.get_context_data(form=form)
        if self.request.headers.get('HX-Request'):
            return TemplateResponse(self.request, 'main/contact_form.html', context)
        return self.render_to_response(context)

    def get(self, request, *args, **kwargs):
        context = self.get_context_data()
        if request.headers.get('HX-Request'):
            return TemplateResponse(request, 'main/contact_content.html', context)
        return TemplateResponse(request, self.template_name, context)


def search_suggestions_view(request):
    query = request.GET.get('q', '').strip()
    
    if len(query) < 2:
        return JsonResponse({
            'suggestions': [],
            'query': query,
        })
    
    try:
        suggestions = get_search_suggestions(query)
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Error in search_suggestions: {e}")
        suggestions = []
    
    response = JsonResponse({
        'suggestions': suggestions,
        'query': query,
    })
    
    response['Access-Control-Allow-Origin'] = '*'
    response['Access-Control-Allow-Methods'] = 'GET'
    
    return response


def search_suggestions_html_view(request):
    query = request.GET.get('q', '').strip()
    
    if len(query) < 2:
        return render(request, 'main/search_suggestions.html', {
            'suggestions': [],
            'query': query,
        })
    
    try:
        suggestions = get_search_suggestions(query)
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Error in search_suggestions_html: {e}")
        suggestions = []
    
    return render(request, 'main/search_suggestions.html', {
        'suggestions': suggestions,
        'query': query,
    })
