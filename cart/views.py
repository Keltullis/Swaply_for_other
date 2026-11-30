import json
import math
from datetime import timedelta

from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.template.response import TemplateResponse
from django.utils import timezone
from django.views.generic import View

from main.models import Product, ProductSize
from users.models import Deal

from .forms import AddToCartForm
from .models import Cart, CartItem


class CartMixin:
    def get_cart(self, request):
        if hasattr(request, 'cart'):
            return request.cart
    
        if not request.session.session_key:
            request.session.create()

        cart, created = Cart.objects.get_or_create(
            session_key=request.session.session_key
        )

        request.session['cart_id'] = cart.id
        request.session.modified = True
        return cart
    
    def check_user_can_add_to_cart(self, user):
        if not user.is_authenticated:
            return True, None, None
        
        active_deal = Deal.objects.filter(
            initiator=user,
            status=Deal.DealStatus.ACTIVE,
        ).first()
        
        if active_deal:
            return False, 'У вас уже есть активная сделка. Дождитесь её завершения.', None
        
       
        last_day_ago = timezone.now() - timedelta(hours=24)
        last_completed_deal = Deal.objects.filter(
            initiator=user,
            status=Deal.DealStatus.COMPLETED,
            completed_at__gte=last_day_ago,
        ).order_by('-completed_at').first()
        
        if last_completed_deal:
         
            cooldown_end = last_completed_deal.completed_at + timedelta(hours=24)
            remaining = cooldown_end - timezone.now()
            remaining_seconds = max(0, int(remaining.total_seconds()))
            
            if remaining_seconds > 0:
                days = remaining_seconds // 86400
                hours = (remaining_seconds % 86400) // 3600
                minutes = (remaining_seconds % 3600) // 60
                
                time_parts = []
                if days > 0:
                    time_parts.append(f"{days} дн.")
                if hours > 0:
                    time_parts.append(f"{hours} ч.")
                if minutes > 0 and days == 0:
                    time_parts.append(f"{minutes} мин.")
                
                time_str = " ".join(time_parts) if time_parts else "менее минуты"
                
             
                error_msg = (
                    f'После обмена необходимо подождать 24 часа. '
                    f'Пожалуйста, дождитесь окончания времени для получения новой вещи. '
                    f'Осталось: {time_str}'
                )
                return False, error_msg, remaining_seconds
        
        return True, None, None


class CartModalView(CartMixin, View):
    def get(self, request):
        cart = self.get_cart(request)
        context = {
            'cart': cart,
            'cart_items': cart.items.select_related(
                'product',
                'product_size__size'
            ).order_by('-added_at')
        }
        return TemplateResponse(request, 'cart/cart_modal.html', context)


class AddToCartView(CartMixin, View):
    @transaction.atomic
    def post(self, request, slug):
        cart = self.get_cart(request)
        product = get_object_or_404(Product, slug=slug)
        
        if product.owner == request.user:
            return JsonResponse({
                'error': 'Нельзя добавить свой собственный товар в корзину',
                'own_product': True
            }, status=400)
        
        can_add, error_msg, cooldown_seconds = self.check_user_can_add_to_cart(request.user)
        if not can_add:
            return JsonResponse({
                'error': error_msg,
                'blocked': True,
                'cooldown_seconds': cooldown_seconds,
            }, status=403)

        if cart.total_items > 0:
            return JsonResponse({
                'error': 'В корзине может быть только одна вещь. Удалите текущую, чтобы добавить другую.',
                'cart_full': True,
            }, status=400)

        size_id = None
        quantity = 1
        
        content_type = request.content_type or ''
        
        if 'application/json' in content_type:
            try:
                data = json.loads(request.body)
                size_id = data.get('size_id')
                quantity = data.get('quantity', 1)
            except json.JSONDecodeError:
                return JsonResponse({
                    'error': 'Некорректный JSON'
                }, status=400)
        else:
            size_id = request.POST.get('size_id')
            quantity = request.POST.get('quantity', 1)

        SIZE_CATEGORIES = ['odezhda', 'obuv', 'aksessuary']
        is_size_category = product.category.slug in SIZE_CATEGORIES
        
        if is_size_category and product.has_size:
            if not size_id:
                return JsonResponse({
                    'error': 'Выберите размер'
                }, status=400)
            
            try:
                if isinstance(size_id, str):
                    size_id = int(size_id)
                product_size = ProductSize.objects.get(id=size_id, product=product)
            except (ValueError, TypeError, ProductSize.DoesNotExist):
                return JsonResponse({
                    'error': 'Выбранный размер не существует'
                }, status=400)
        else:
            product_size = product.product_sizes.first()
            if not product_size:
                return JsonResponse({
                    'error': 'Товар не настроен для добавления в корзину'
                }, status=400)

        if product_size.stock < int(quantity):
            return JsonResponse({
                'error': f'Доступно только {product_size.stock} шт.'
            }, status=400)

        quantity = 1

        existing_item = cart.items.filter(
            product=product,
            product_size=product_size,
        ).first()

        if existing_item:
            return JsonResponse({
                'error': 'Этот товар уже в корзине.',
                'cart_full': True,
            }, status=400)
        
        cart_item = cart.add_product(product, product_size, quantity)

        request.session['cart_id'] = cart.id
        request.session.modified = True

        return JsonResponse({
            'success': True,
            'total_items': cart.total_items,
            'message': f'{product.name} добавлен в корзину',
            'cart_item_id': cart_item.id
        })
        

class UpdateCartItemView(CartMixin, View):
    @transaction.atomic
    def post(self, request, item_id):
        cart = self.get_cart(request)
        cart_item = get_object_or_404(CartItem, id=item_id, cart=cart)

        quantity = int(request.POST.get('quantity', 1))

        if quantity < 0:
            return JsonResponse({'error': 'Invalid quantity'}, status=400)
        
        if quantity == 0:
            cart_item.delete()
        else:
            quantity = 1
            if quantity > cart_item.product_size.stock:
                return JsonResponse({
                    'error': f'Only {cart_item.product_size.stock} items available'
                }, status=400)
            
            cart_item.quantity = quantity
            cart_item.save()

        request.session['cart_id'] = cart.id
        request.session.modified = True

        context = {
            'cart': cart,
            'cart_items': cart.items.select_related(
                'product',
                'product_size__size',
            ).order_by('-added_at')
        }
        return TemplateResponse(request, 'cart/cart_modal.html', context)
    

class RemoveCartItemView(CartMixin, View):
    def post(self, request, item_id):
        cart = self.get_cart(request)

        try:
            cart_item = cart.items.get(id=item_id)
            cart_item.delete()

            request.session['cart_id'] = cart.id
            request.session.modified = True

            context = {
                'cart': cart,
                'cart_items': cart.items.select_related(
                    'product',
                    'product_size__size',
                ).order_by('-added_at')
            }
            return TemplateResponse(request, 'cart/cart_modal.html', context)
        except CartItem.DoesNotExist:
            return JsonResponse({'error': 'Item not found'}, status=400)
        
    
class CartCountView(CartMixin, View):
    def get(self, request):
        cart = self.get_cart(request)
        return JsonResponse({
            'total_items': cart.total_items,
        })
    

class ClearCartView(CartMixin, View):
    def post(self, request):
        cart = self.get_cart(request)
        cart.clear()

        request.session['cart_id'] = cart.id
        request.session.modified = True

        if request.headers.get('HX-Request'):
            return TemplateResponse(request, 'cart/cart_empty.html', {
                'cart': cart
            })
        return JsonResponse({
            'success': True,
            'message': 'Cart cleared'
        })


class CartSummaryView(CartMixin, View):
    def get(self, request):
        cart = self.get_cart(request)
        context = {
            'cart': cart,
            'cart_items': cart.items.select_related(
                'product',
                'product_size__size'
            ).order_by('-added_at')
        }
        return TemplateResponse(request, 'cart/cart_summary.html', context)


class CheckCartStatusView(CartMixin, View):
    def get(self, request):
        can_add, error_msg, cooldown_seconds = self.check_user_can_add_to_cart(request.user)
        cart = self.get_cart(request)
        
        return JsonResponse({
            'can_add': can_add,
            'error': error_msg,
            'cooldown_seconds': cooldown_seconds,
            'cart_items_count': cart.total_items,
        })
