from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.utils.decorators import method_decorator
from django.http import HttpResponse
from django.template.response import TemplateResponse
from django.views.generic import View
from django.db import transaction
from django.contrib import messages as django_messages
from .forms import MeetingForm, BUILDING_CHOICES, BUILDING_FULL_ADDRESS
from cart.views import CartMixin
from users.models import Deal
from chats.models import Chat, Message
from itertools import groupby
from operator import attrgetter
import logging

logger = logging.getLogger(__name__)


@method_decorator(login_required(login_url='/users/login'), name='dispatch')
class OrderHistoryView(View):
    """
    История заказов — теперь перенаправляет на историю сделок в профиле.
    Заказы с доставкой заменены на личные встречи (Deal).
    """
    def get(self, request):
        return redirect('users:profile')


@method_decorator(login_required(login_url='/users/login'), name='dispatch')
class OrderDetailView(View):
    """
    Детали заказа — теперь перенаправляет на профиль.
    Детали сделок доступны через модалки в истории сделок.
    """
    def get(self, request, order_id):
        return redirect('users:profile')


@method_decorator(login_required(login_url='/users/login'), name='dispatch')
class CheckoutView(CartMixin, View):
    """
    Оформление личной встречи.
    Вместо заказа с доставкой — создаем Deal для каждого уникального владельца
    и отправляем баннер сделки в чат.
    """

    def get(self, request):
        cart = self.get_cart(request)

        if cart.total_items == 0:
            if request.headers.get('HX-Request'):
                return TemplateResponse(request, 'orders/empty_cart.html',
                                        {'message': 'Ваша корзина пуста'})
            return redirect('cart:cart_modal')

        form = MeetingForm()
        context = {
            'form': form,
            'cart': cart,
            'cart_items': cart.items.select_related(
                'product', 'product__owner', 'product_size__size'
            ).order_by('-added_at'),
            'building_choices': BUILDING_CHOICES,
        }

        if request.headers.get('HX-Request'):
            return TemplateResponse(request, 'orders/checkout_content.html', context)
        return render(request, 'orders/checkout.html', context)

    def post(self, request):
        cart = self.get_cart(request)

        if cart.total_items == 0:
            if request.headers.get('HX-Request'):
                return TemplateResponse(request, 'orders/empty_cart.html',
                                        {'message': 'Ваша корзина пуста'})
            return redirect('cart:cart_modal')

        # Проверяем блокировку
        if request.user.is_blocked:
            django_messages.error(request, 'Ваш аккаунт заблокирован. Оформление сделок недоступно.')
            return redirect('cart:cart_modal')

        form = MeetingForm(request.POST)

        if form.is_valid():
            try:
                with transaction.atomic():
                    building_key = form.cleaned_data['building']
                    building_display = dict(BUILDING_CHOICES).get(building_key, '')
                    meeting_date = form.cleaned_data['meeting_date']
                    note = form.cleaned_data.get('note', '')

                    cart_items = list(
                        cart.items.select_related('product', 'product__owner', 'product_size')
                    )

                    # Группируем товары корзины по владельцу
                    items_by_owner = {}
                    for item in cart_items:
                        owner = item.product.owner
                        if owner == request.user:
                            # Нельзя создать сделку на свою вещь — пропускаем
                            continue
                        if owner.id not in items_by_owner:
                            items_by_owner[owner.id] = {
                                'owner': owner,
                                'items': [],
                            }
                        items_by_owner[owner.id]['items'].append(item)

                    if not items_by_owner:
                        django_messages.error(request, 'Нельзя оформить сделку на свои же вещи.')
                        return redirect('cart:cart_modal')

                    created_deals = []

                    for owner_id, data in items_by_owner.items():
                        owner = data['owner']
                        owner_items = data['items']

                        for item in owner_items:
                            product = item.product

                            # Проверяем, нет ли уже активной сделки
                            existing = Deal.objects.filter(
                                product=product,
                                initiator=request.user,
                                status=Deal.DealStatus.ACTIVE,
                            ).first()

                            if existing:
                                created_deals.append(existing)
                                continue

                            # Создаем сделку
                            deal = Deal.objects.create(
                                product=product,
                                initiator=request.user,
                                owner=owner,
                                meeting_place=building_display,
                                meeting_date=meeting_date,
                                initiator_note=note,
                            )
                            created_deals.append(deal)

                            # Уменьшаем stock
                            if item.product_size and item.product_size.stock >= item.quantity:
                                item.product_size.stock -= item.quantity
                                item.product_size.save()

                                product.total_stock = sum(
                                    ps.stock for ps in product.product_sizes.all()
                                )
                                if product.total_stock == 0:
                                    product.is_active = False
                                product.save()

                            # Создаем/находим чат и отправляем баннер
                            chat = Chat.objects.filter(
                                participants=request.user
                            ).filter(
                                participants=owner
                            ).first()

                            if not chat:
                                chat = Chat.objects.create()
                                chat.participants.add(request.user, owner)

                            # Системное сообщение — баннер сделки
                            banner_text = (
                                f"Новая сделка {deal.deal_code}\n"
                                f"Вещь: {product.name}\n"
                                f"Место: {building_display}\n"
                                f"Время: {meeting_date.strftime('%d.%m.%Y %H:%M')}"
                            )
                            if note:
                                banner_text += f"\nСообщение: {note}"

                            Message.objects.create(
                                chat=chat,
                                sender=request.user,
                                text=banner_text,
                                is_system=True,
                                deal=deal,
                            )

                            # Уведомления обоим участникам сделки
                            print(f"[DEBUG] About to call notify_on_deal_created for deal {deal.deal_code}")
                            from notifications.signals import notify_on_deal_created
                            try:
                                notify_on_deal_created(deal, chat)
                                print(f"[DEBUG] notify_on_deal_created completed successfully")
                            except Exception as e:
                                print(f"[ERROR] notify_on_deal_created failed: {e}")
                                import traceback
                                traceback.print_exc()

                    # Очищаем корзину
                    cart.items.all().delete()
                    cart.save()

                    context = {
                        'deals': created_deals,
                        'building_display': building_display,
                        'meeting_date': meeting_date,
                    }

                    if request.headers.get('HX-Request'):
                        return TemplateResponse(request, 'orders/partials/order_success.html', context)
                    return TemplateResponse(request, 'orders/partials/order_success.html', context)

            except Exception as e:
                logger.error(f"Deal creation error: {e}")
                context = {
                    'form': form,
                    'cart': cart,
                    'cart_items': cart.items.select_related(
                        'product', 'product__owner', 'product_size__size'
                    ).order_by('-added_at'),
                    'building_choices': BUILDING_CHOICES,
                    'error_message': 'Произошла ошибка при оформлении сделки. Попробуйте еще раз.',
                }
                if request.headers.get('HX-Request'):
                    return TemplateResponse(request, 'orders/checkout_content.html', context)
                return render(request, 'orders/checkout.html', context)

        else:
            context = {
                'form': form,
                'cart': cart,
                'cart_items': cart.items.select_related(
                    'product', 'product__owner', 'product_size__size'
                ).order_by('-added_at'),
                'building_choices': BUILDING_CHOICES,
                'error_message': 'Пожалуйста, исправьте ошибки в форме.',
            }
            if request.headers.get('HX-Request'):
                return TemplateResponse(request, 'orders/checkout_content.html', context)
            return render(request, 'orders/checkout.html', context)
