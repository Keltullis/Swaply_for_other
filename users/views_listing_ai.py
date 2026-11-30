import base64
import io
import logging

from django.shortcuts import redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import HttpResponse, HttpResponseRedirect
from django.template.response import TemplateResponse
from django.urls import reverse
from django.core.files.uploadedfile import InMemoryUploadedFile

from main.models import Product, ProductImage, ProductSize, Size
from main.forms import ProductForm
from moderator.models import ProductModeration, ModerationStatus

logger = logging.getLogger(__name__)


def _b64_to_django_file(b64_string, filename='cleaned.jpg'):
    if not b64_string:
        return None

    try:
        if ',' in b64_string:
            b64_string = b64_string.split(',', 1)[1]

        img_bytes = base64.b64decode(b64_string)
        buf = io.BytesIO(img_bytes)

        return InMemoryUploadedFile(
            file=buf,
            field_name='main_image',
            name=filename,
            content_type='image/jpeg',
            size=len(img_bytes),
            charset=None,
        )
    except Exception as e:
        logger.error(f"Ошибка конвертации base64 в файл: {e}")
        return None


@login_required(login_url='/users/login')
def create_listing_view(request):
    if request.method == 'GET' and not request.headers.get('HX-Request'):
        return HttpResponseRedirect(reverse('users:profile') + '?section=create_listing')

    if request.method == 'POST':
        form = ProductForm(request.POST, request.FILES)

        if form.is_valid():
            product = form.save(commit=False)
            product.owner = request.user
            product.is_active = False
            product.save()

            if 'sub_category' in request.POST and request.POST.get('sub_category'):
                product.sub_category = request.POST.get('sub_category')
                product.save()

            additional_images = request.FILES.getlist('additional_images')[:5]
            for image in additional_images:
                ProductImage.objects.create(product=product, image=image)

            category_slug = product.category.slug if product.category else ''

            if category_slug == 'odezhda':
                _handle_clothing_sizes(request, product)
            elif category_slug == 'obuv':
                _handle_shoe_sizes(request, product)
            else:
                no_size_obj, _ = Size.objects.get_or_create(name='Нет размера')
                ProductSize.objects.create(
                    product=product,
                    size=no_size_obj,
                    stock=product.total_stock
                )

            ProductModeration.objects.create(
                product=product,
                status=ModerationStatus.PENDING
            )

            messages.success(request, 'Объявление отправлено на модерацию!')
            if request.headers.get('HX-Request'):
                return HttpResponse(status=200)
            return redirect('users:my_listings')
        else:
            if request.headers.get('HX-Request'):
                return TemplateResponse(request, 'users/partials/create_listing_form.html', {
                    'form': form,
                    'sizes': Size.objects.all(),
                    'editing': False,
                })
    else:
        form = ProductForm()

    return TemplateResponse(request, 'users/partials/create_listing_form.html', {
        'form': form,
        'sizes': Size.objects.all(),
        'editing': False,
    })


@login_required(login_url='/users/login')
def edit_listing_view(request, product_id):
    product = get_object_or_404(Product, id=product_id, owner=request.user)
    
    try:
        moderation = product.moderation
        if moderation.status == ModerationStatus.APPROVED:
            messages.error(request, 'Объявление уже одобрено и не может быть отредактировано.')
            return redirect('users:my_listings')
    except ProductModeration.DoesNotExist:
        pass
    
    if request.method == 'GET' and not request.headers.get('HX-Request'):
        return HttpResponseRedirect(reverse('users:profile') + f'?section=edit_listing&product_id={product_id}')
    
    current_size = None
    product_sizes = ProductSize.objects.filter(product=product).select_related('size')
    if product_sizes.exists():
        ps = product_sizes.first()
        if ps.custom_size:
            current_size = ps.custom_size
        elif ps.size and ps.size.name not in ('Нет размера', 'One Size'):
            current_size = ps.size.name
    
    category_slug = product.category.slug if product.category else ''
    is_clothing = category_slug == 'odezhda'
    is_shoes = category_slug == 'obuv'
    
    if request.method == 'POST':
        form = ProductForm(request.POST, request.FILES, instance=product)
        
        if form.is_valid():
            product = form.save(commit=False)
            product.is_active = False
            
            if 'main_image' in request.FILES:
                product.main_image = request.FILES['main_image']
            
            product.save()

            if 'sub_category' in request.POST:
                sub_category_value = request.POST.get('sub_category')
                if sub_category_value:
                    product.sub_category = sub_category_value
                else:
                    product.sub_category = None
                product.save()
            
            additional_images = request.FILES.getlist('additional_images')
            if additional_images:
                ProductImage.objects.filter(product=product).delete()
                for image in additional_images[:5]:
                    ProductImage.objects.create(product=product, image=image)
            
            ProductSize.objects.filter(product=product).delete()
            
            if is_clothing:
                _handle_clothing_sizes(request, product)
            elif is_shoes:
                _handle_shoe_sizes(request, product)
            else:
                no_size_obj, _ = Size.objects.get_or_create(name='Нет размера')
                ProductSize.objects.create(
                    product=product,
                    size=no_size_obj,
                    stock=product.total_stock
                )
            
            try:
                moderation = product.moderation
                moderation.status = ModerationStatus.PENDING
                moderation.rejection_reason = ''
                moderation.save()
            except ProductModeration.DoesNotExist:
                ProductModeration.objects.create(
                    product=product,
                    status=ModerationStatus.PENDING
                )
            
            messages.success(request, 'Объявление обновлено и отправлено на модерацию!')
            if request.headers.get('HX-Request'):
                return HttpResponse(status=200)
            return redirect('users:my_listings')
        else:
            if request.headers.get('HX-Request'):
                return TemplateResponse(request, 'users/partials/create_listing_form.html', {
                    'form': form,
                    'sizes': Size.objects.all(),
                    'editing': True,
                    'product': product,
                    'current_size': current_size,
                    'is_clothing': is_clothing,
                    'is_shoes': is_shoes,
                })
    else:
        form = ProductForm(instance=product)
    
    return TemplateResponse(request, 'users/partials/create_listing_form.html', {
        'form': form,
        'sizes': Size.objects.all(),
        'editing': True,
        'product': product,
        'current_size': current_size,
        'is_clothing': is_clothing,
        'is_shoes': is_shoes,
    })


def _handle_clothing_sizes(request, product):
    no_size = request.POST.get('no_size')
    custom_size_value = request.POST.get('custom_size', '').strip()
    numeric_size_value = request.POST.get('numeric_size', '').strip()
    
    if numeric_size_value:
        numeric_size_value = numeric_size_value.replace(',', '.')

    if no_size:
        no_size_obj, _ = Size.objects.get_or_create(name='Нет размера')
        ProductSize.objects.create(
            product=product,
            size=no_size_obj,
            stock=product.total_stock
        )
    elif numeric_size_value:
        size_obj, _ = Size.objects.get_or_create(name=numeric_size_value)
        ProductSize.objects.create(
            product=product,
            size=size_obj,
            stock=product.total_stock
        )
    elif custom_size_value:
        ProductSize.objects.create(
            product=product,
            custom_size=custom_size_value,
            stock=product.total_stock
        )
    else:
        sizes = request.POST.getlist('sizes')
        if sizes:
            size_objects = Size.objects.filter(id__in=sizes)
            stock_per_size = product.total_stock // len(size_objects) if size_objects else product.total_stock
            for size in size_objects:
                if size.name != 'One Size':
                    ProductSize.objects.create(
                        product=product,
                        size=size,
                        stock=stock_per_size
                    )
        else:
            default_size, _ = Size.objects.get_or_create(name='One Size')
            ProductSize.objects.create(
                product=product,
                size=default_size,
                stock=product.total_stock
            )


def _handle_shoe_sizes(request, product):
    no_size = request.POST.get('no_shoe_size')
    shoe_size_value = request.POST.get('shoe_size', '').strip()
    
    if shoe_size_value:
        shoe_size_value = shoe_size_value.replace(',', '.')

    if no_size:
        no_size_obj, _ = Size.objects.get_or_create(name='Нет размера')
        ProductSize.objects.create(
            product=product,
            size=no_size_obj,
            stock=product.total_stock
        )
    elif shoe_size_value:
        size_obj, _ = Size.objects.get_or_create(name=shoe_size_value)
        ProductSize.objects.create(
            product=product,
            size=size_obj,
            stock=product.total_stock
        )
    else:
        no_size_obj, _ = Size.objects.get_or_create(name='Нет размера')
        ProductSize.objects.create(
            product=product,
            size=no_size_obj,
            stock=product.total_stock
        )
