from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.decorators import login_required
from django.urls import reverse
from django.http import HttpResponse, JsonResponse
from django.template.response import TemplateResponse
from django.views.decorators.cache import never_cache
from django.utils import timezone
from django.contrib import messages
from django.contrib.messages import get_messages
from django.db.models import Q, Avg
from django.db import models
from django.core.files.uploadedfile import UploadedFile
import random

from .forms import (
    CustomUserCreationForm, CustomUserLoginForm, CustomUserUpdateForm,
    EmailVerificationForm, ReviewForm, ReviewDisputeForm, DealForm, CancelDealForm,
    UserProfileForm
)
from .models import CustomUser, Wishlist, EmailVerification, Review, ReviewDispute, Deal, PasswordResetAttempt, UserProfile
from main.models import Product, ProductImage, ProductSize, Size, Category
from orders.models import Order
from main.forms import ProductForm
from moderator.models import ProductModeration, ModerationStatus
from .utils import send_verification_email


def _clear_messages(request):
    list(get_messages(request))


def get_smart_recommendations(user, limit=3):
    base_qs = (
        Product.objects.filter(is_active=True, total_stock__gt=0)
        .exclude(owner=user)
        .select_related('category')
    )
    
    wishlist_categories = (
        Wishlist.objects.filter(user=user)
        .values_list('product__category_id', flat=True)
        .distinct()
    )
    
    deal_categories = (
        Deal.objects.filter(initiator=user)
        .values_list('product__category_id', flat=True)
        .distinct()
    )
    
    interested_categories = set(wishlist_categories) | set(deal_categories)
    interested_categories.discard(None)
    
    if interested_categories:
        recommended = list(
            base_qs.filter(category_id__in=interested_categories)
            .order_by('?')[:limit]
        )
        
        if len(recommended) < limit:
            exclude_ids = [p.id for p in recommended]
            additional = list(
                base_qs.exclude(id__in=exclude_ids)
                .order_by('?')[:limit - len(recommended)]
            )
            recommended.extend(additional)
        
        return recommended
    else:
        return list(base_qs.order_by('?')[:limit])


def register(request):
    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        email = request.POST.get('email', '').strip()

        existing_user = CustomUser.objects.filter(email=email).first()
        if existing_user and not existing_user.is_active:
            verification, _ = EmailVerification.objects.get_or_create(user=existing_user)
            verification.reset_if_unlocked()

            if not verification.can_send():
                remaining = int((verification.locked_until - timezone.now()).total_seconds() // 60) + 1
                messages.error(
                    request,
                    f"Слишком много попыток. Попробуйте через {remaining} мин."
                )
                if request.headers.get('HX-Request'):
                    return HttpResponse(headers={'HX-Redirect': reverse('users:register')})
                return redirect('users:register')

            verification.generate_code()
            send_verification_email(email, verification.code)
            request.session['verify_user_id'] = existing_user.id
            messages.success(request, "Код подтверждения повторно отправлен на почту")
            if request.headers.get('HX-Request'):
                return HttpResponse(headers={'HX-Redirect': reverse('users:verify_email')})
            return redirect('users:verify_email')

        if form.is_valid():
            email = form.cleaned_data['email']
            first_name = form.cleaned_data['first_name']
            last_name = form.cleaned_data['last_name']
            password = form.cleaned_data['password1']

            user = CustomUser.objects.create_user(
                email=email,
                first_name=first_name,
                last_name=last_name,
                password=password,
                is_active=False
            )

            verification, _ = EmailVerification.objects.get_or_create(user=user)
            verification.generate_code()
            send_verification_email(email, verification.code)
            request.session['verify_user_id'] = user.id

            messages.success(request, "Код подтверждения отправлен на почту")
            if request.headers.get('HX-Request'):
                return HttpResponse(headers={'HX-Redirect': reverse('users:verify_email')})
            return redirect('users:verify_email')
    else:
        form = CustomUserCreationForm()

    return render(request, 'users/register.html', {'form': form})


def verify_email(request):
    user_id = request.session.get("verify_user_id")

    if not user_id:
        messages.error(request, "Сессия истекла. Зарегистрируйся снова.")
        return redirect("users:register")

    try:
        verification = EmailVerification.objects.get(user_id=user_id)
    except EmailVerification.DoesNotExist:
        messages.error(request, "Код не найден. Зарегистрируйся снова.")
        return redirect("users:register")

    if request.method == "POST":
        form = EmailVerificationForm(request.POST)

        if form.is_valid():
            code = form.cleaned_data["code"]

            if verification.is_expired():
                messages.error(request, "Код истёк. Запроси новый.")
                return redirect("users:verify_email")

            if code == verification.code:
                user = verification.user
                user.is_active = True
                user.save()

                verification.delete()
                del request.session["verify_user_id"]

                login(request, user, backend='django.contrib.auth.backends.ModelBackend')
                messages.success(request, "Email подтверждён 🎉")
                return redirect("main:index")

            messages.error(request, "Неверный код")
    else:
        form = EmailVerificationForm()

    return render(request, "users/verify_email.html", {
        "form": form,
        "email": verification.user.email
    })


def resend_verification_code(request):
    user_id = request.session.get("verify_user_id")

    if not user_id:
        return JsonResponse({
            "success": False,
            "message": "Сессия истекла. Зарегистрируйтесь заново."
        })

    try:
        verification = EmailVerification.objects.get(user_id=user_id)
    except EmailVerification.DoesNotExist:
        return JsonResponse({
            "success": False,
            "message": "Код не найден"
        })

    verification.reset_if_unlocked()

    if not verification.can_send():
        remaining = int((verification.locked_until - timezone.now()).total_seconds() // 60) + 1
        return JsonResponse({
            "success": False,
            "message": f"Слишком много попыток. Попробуйте через {remaining} мин."
        })

    verification.generate_code()
    send_verification_email(
        verification.user.email,
        verification.code
    )

    remaining_attempts = 3 - verification.send_count
    return JsonResponse({
        "success": True,
        "message": f"Новый код отправлен на почту (осталось попыток: {remaining_attempts})"
    })


def forgot_password_view(request):
    if request.method == 'POST':
        email = request.POST.get('email', '').strip()
        if email:
            attempt, _ = PasswordResetAttempt.objects.get_or_create(email=email)
            if not attempt.can_attempt():
                remaining = int((attempt.locked_until - timezone.now()).total_seconds() // 60) + 1
                if request.headers.get('HX-Request'):
                    return HttpResponse(
                        '<div class="text-center py-6">'
                        '<div class="w-16 h-16 mx-auto mb-4 rounded-full border border-dashed border-[#333] '
                        'flex items-center justify-center">'
                        '<svg class="w-8 h-8 text-red-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">'
                        '<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" '
                        'd="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"/>'
                        '</svg></div>'
                        f'<h3 class="text-lg font-bold text-white mb-2">Слишком много попыток</h3>'
                        f'<p class="text-sm text-gray-400 mb-4">'
                        f'Попробуйте восстановить пароль через {remaining} мин.</p>'
                        '<a href="#" onclick="document.getElementById(\'forgot-modal\').classList.add(\'hidden\'); return false;" '
                        'class="text-[#D2C4B3] hover:text-white text-sm uppercase tracking-wider transition-colors">'
                        'Закрыть</a></div>'
                    )
                return JsonResponse({'error': 'Too many attempts'}, status=429)

            try:
                user = CustomUser.objects.get(email=email)
                import string
                temp_password = ''.join(random.choices(string.ascii_letters + string.digits, k=10))
                user.set_password(temp_password)
                user.save()

                attempt.record_attempt()

                from django.core.mail import send_mail
                from django.conf import settings as django_settings
                send_mail(
                    subject='Восстановление пароля — Swaply',
                    message='',
                    from_email=django_settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[email],
                    html_message=(
                        f'<div style="font-family: sans-serif; max-width: 480px; margin: 0 auto; '
                        f'padding: 32px; background: #0C0C0C; color: white; border: 1px dashed #333;">'
                        f'<div style="text-align: center; margin-bottom: 24px;">'
                        f'<div style="width: 64px; height: 64px; border-radius: 50%; border: 1px dashed #333; '
                        f'display: inline-flex; align-items: center; justify-content: center;">'
                        f'<span style="font-size: 28px; color: #D2C4B3;">&#128274;</span>'
                        f'</div></div>'
                        f'<h2 style="text-align: center; font-size: 20px; margin-bottom: 8px;">PASSWORD RECOVERY</h2>'
                        f'<p style="text-align: center; color: #999; font-size: 14px; margin-bottom: 24px;">'
                        f'Ваш временный пароль для входа в аккаунт:</p>'
                        f'<div style="background: #1A1A1A; border: 1px solid #262626; padding: 16px; '
                        f'text-align: center; font-size: 24px; letter-spacing: 3px; color: #D2C4B3; '
                        f'font-family: monospace; margin-bottom: 24px;">{temp_password}</div>'
                        f'<p style="text-align: center; color: #666; font-size: 12px;">'
                        f'Рекомендуем сменить пароль после входа в настройках профиля.</p>'
                        f'</div>'
                    ),
                )
            except CustomUser.DoesNotExist:
                attempt.record_attempt()

        if request.headers.get('HX-Request'):
            return HttpResponse(
                '<div class="text-center py-6">'
                '<div class="w-16 h-16 mx-auto mb-4 rounded-full border border-dashed border-[#333] '
                'flex items-center justify-center">'
                '<svg class="w-8 h-8 text-[#D2C4B3]" fill="none" stroke="currentColor" viewBox="0 0 24 24">'
                '<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" '
                'd="M3 8l7.89 5.26a2 2 0 002.22 0L21 8M5 19h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z"/>'
                '</svg></div>'
                '<h3 class="text-lg font-bold text-white mb-2">Пароль отправлен</h3>'
                '<p class="text-sm text-gray-400 mb-4">'
                'Если аккаунт с таким email существует, временный пароль был отправлен на вашу почту.</p>'
                '<a href="#" onclick="document.getElementById(\'forgot-modal\').classList.add(\'hidden\'); return false;" '
                'class="text-[#D2C4B3] hover:text-white text-sm uppercase tracking-wider transition-colors">'
                'Вернуться к входу</a></div>'
            )

    return JsonResponse({'error': 'Invalid request'}, status=400)


@login_required(login_url='/users/login')
def change_password_view(request):
    if request.method == 'POST':
        current_password = request.POST.get('current_password', '')
        new_password = request.POST.get('new_password', '')
        confirm_password = request.POST.get('confirm_password', '')

        errors = []
        if not request.user.check_password(current_password):
            errors.append('Неверный текущий пароль')
        if len(new_password) < 6:
            errors.append('Новый пароль должен содержать минимум 6 символов')
        if new_password != confirm_password:
            errors.append('Пароли не совпадают')

        if errors:
            if request.headers.get('HX-Request'):
                error_html = ''.join(
                    f'<div class="text-red-400 text-sm text-center mb-2">{e}</div>'
                    for e in errors
                )
                return HttpResponse(
                    f'<div class="py-4">{error_html}'
                    f'<button onclick="document.getElementById(\'password-result\').innerHTML=\'\'" '
                    f'class="text-gray-500 hover:text-white text-xs mt-2 transition-colors">'
                    f'Закрыть</button></div>'
                )
            messages.error(request, '; '.join(errors))
            return redirect('users:profile')

        request.user.set_password(new_password)
        request.user.save()

        login(request, request.user, backend='django.contrib.auth.backends.ModelBackend')

        if request.headers.get('HX-Request'):
            return HttpResponse(
                '<div class="py-4 text-center">'
                '<div class="text-[#D2C4B3] text-sm font-semibold mb-2">Пароль успешно изменён</div>'
                '<button onclick="document.getElementById(\'change-password-modal\').classList.add(\'hidden\')" '
                'class="text-gray-500 hover:text-white text-xs transition-colors">Закрыть</button></div>'
            )
        messages.success(request, 'Пароль успешно изменён')
        return redirect('users:profile')

    return JsonResponse({'error': 'Invalid request'}, status=400)


def login_view(request):
    if request.method == 'POST':
        form = CustomUserLoginForm(request=request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            
            verification, _ = EmailVerification.objects.get_or_create(user=user)
            verification.reset_if_unlocked()
            
            if not verification.can_send():
                remaining = int((verification.locked_until - timezone.now()).total_seconds() // 60) + 1
                messages.error(
                    request,
                    f"Слишком много попыток. Попробуйте через {remaining} мин."
                )
                if request.headers.get('HX-Request'):
                    return HttpResponse(headers={'HX-Redirect': reverse('users:login')})
                return redirect('users:login')
            
            verification.generate_code()
            send_verification_email(user.email, verification.code)
            request.session['login_verify_user_id'] = user.id
            
            messages.success(request, "Код подтверждения отправлен на почту")
            if request.headers.get('HX-Request'):
                return HttpResponse(headers={'HX-Redirect': reverse('users:verify_login')})
            return redirect('users:verify_login')
        else:
            if request.headers.get('HX-Request'):
                return render(request, 'users/login.html', {'form': form})
    else:
        form = CustomUserLoginForm()
    return render(request, 'users/login.html', {'form': form})


def verify_login(request):
    user_id = request.session.get("login_verify_user_id")

    if not user_id:
        messages.error(request, "Сессия истекла. Войдите снова.")
        return redirect("users:login")

    try:
        user = CustomUser.objects.get(id=user_id)
        verification = EmailVerification.objects.get(user=user)
    except (CustomUser.DoesNotExist, EmailVerification.DoesNotExist):
        messages.error(request, "Код не найден. Войдите снова.")
        return redirect("users:login")

    if request.method == "POST":
        form = EmailVerificationForm(request.POST)

        if form.is_valid():
            code = form.cleaned_data["code"]

            if verification.is_expired():
                messages.error(request, "Код истёк. Запросите новый.")
                return redirect("users:verify_login")

            if code == verification.code:
                verification.delete()
                del request.session["login_verify_user_id"]

                login(request, user, backend='django.contrib.auth.backends.ModelBackend')
                messages.success(request, "Вход выполнен успешно")
                return redirect("main:index")

            messages.error(request, "Неверный код")
    else:
        form = EmailVerificationForm()

    return render(request, "users/verify_login.html", {
        "form": form,
        "email": user.email
    })


def resend_login_verification_code(request):
    user_id = request.session.get("login_verify_user_id")

    if not user_id:
        return JsonResponse({
            "success": False,
            "message": "Сессия истекла. Войдите заново."
        })

    try:
        user = CustomUser.objects.get(id=user_id)
        verification = EmailVerification.objects.get(user=user)
    except (CustomUser.DoesNotExist, EmailVerification.DoesNotExist):
        return JsonResponse({
            "success": False,
            "message": "Код не найден"
        })

    verification.reset_if_unlocked()

    if not verification.can_send():
        remaining = int((verification.locked_until - timezone.now()).total_seconds() // 60) + 1
        return JsonResponse({
            "success": False,
            "message": f"Слишком много попыток. Попробуйте через {remaining} мин."
        })

    verification.generate_code()
    send_verification_email(user.email, verification.code)

    remaining_attempts = 3 - verification.send_count
    return JsonResponse({
        "success": True,
        "message": f"Новый код отправлен на почту (осталось попыток: {remaining_attempts})"
    })


@login_required(login_url='/users/login')
def profile_view(request):
    _clear_messages(request)
    
    if request.user.is_blocked:
        logout(request)
        messages.error(
            request,
            'Ваш аккаунт заблокирован в связи с низким рейтингом '
            'или жалобами пользователей. '
            'Для разблокировки обратитесь в поддержку.'
        )
        return redirect('users:login')
    
    if request.method == 'POST':
        form = CustomUserUpdateForm(request.POST, instance=request.user)
        if form.is_valid():
            form.save()
            if request.headers.get("HX-Request"):
                return HttpResponse(headers={'HX-Redirect': reverse('users:profile')})
            return redirect('users:profile')
    else:
        form = CustomUserUpdateForm(instance=request.user)

    user_deals = Deal.objects.filter(
        Q(initiator=request.user) | Q(owner=request.user)
    ).select_related('product', 'initiator', 'owner').order_by('-created_at')
    latest_deals = user_deals[:3]

    recommended_products = get_smart_recommendations(request.user, limit=3)
    
    user_listings = Product.objects.filter(owner=request.user)
    active_listings_count = user_listings.filter(is_active=True).count()
    total_listings_count = user_listings.count()

    return TemplateResponse(request, 'users/profile.html', {
        'form': form,
        'user': request.user,
        'recommended_products': recommended_products,
        'latest_deals': latest_deals,
        'active_listings_count': active_listings_count,
        'total_listings_count': total_listings_count,
    })


@login_required(login_url='/users/login')
def profile_content_view(request):
    _clear_messages(request)
    
    if not request.headers.get('HX-Request'):
        return redirect('users:profile')

    user_deals = Deal.objects.filter(
        Q(initiator=request.user) | Q(owner=request.user)
    ).select_related('product', 'initiator', 'owner').order_by('-created_at')
    latest_deals = user_deals[:3]

    recommended_products = get_smart_recommendations(request.user, limit=3)

    user_listings = Product.objects.filter(owner=request.user)
    active_listings_count = user_listings.filter(is_active=True).count()
    total_listings_count = user_listings.count()
    
    return TemplateResponse(request, 'users/partials/profile_content.html', {
        'user': request.user,
        'recommended_products': recommended_products,
        'latest_deals': latest_deals,
        'active_listings_count': active_listings_count,
        'total_listings_count': total_listings_count,
    })


@login_required(login_url='/users/login')
def account_details(request):
    _clear_messages(request)
    
    if not request.headers.get('HX-Request'):
        return redirect('users:profile')

    user = CustomUser.objects.get(id=request.user.id)
    return TemplateResponse(request, 'users/partials/account_details.html', {'user': user})


@login_required(login_url='/users/login')
def edit_account_details(request):
    _clear_messages(request)
    
    if not request.headers.get('HX-Request'):
        return redirect('users:profile')

    form = CustomUserUpdateForm(instance=request.user)
    return TemplateResponse(request, 'users/partials/edit_account_details.html',
                            {'user': request.user, 'form': form})


@login_required(login_url='/users/login')
def update_account_details(request):
    _clear_messages(request)
    
    if request.method == 'POST':
        form = CustomUserUpdateForm(request.POST, instance=request.user)
        if form.is_valid():
            user = form.save(commit=False)
            user.clean()
            user.save()
            updated_user = CustomUser.objects.get(id=user.id)
            request.user = updated_user
            if request.headers.get('HX-Request'):
                return TemplateResponse(request, 'users/partials/account_details.html', {'user': updated_user})
            return TemplateResponse(request, 'users/partials/account_details.html', {'user': updated_user})
        else:
            return TemplateResponse(request, 'users/partials/edit_account_details.html', {'user': request.user, 'form': form})
    if request.headers.get('HX-Request'):
        return HttpResponse(headers={'HX-Redirect': reverse('user:profile')})
    return redirect('users:profile')


@login_required(login_url='/users/login')
def my_profile_view(request):
    _clear_messages(request)
    
    profile, created = UserProfile.objects.get_or_create(user=request.user)

    if request.method == 'POST':
        old_first_name = request.user.first_name
        old_last_name = request.user.last_name
        old_birth_date = profile.birth_date
        old_gender = profile.gender
        old_location = profile.location
        old_bio = profile.bio
        old_telegram = profile.telegram
        old_vk = profile.vk
        old_hide_online = profile.hide_online
        old_avatar = profile.avatar.name if profile.avatar else None

        form = UserProfileForm(
            request.POST,
            request.FILES,
            instance=profile,
            initial={'first_name': request.user.first_name, 'last_name': request.user.last_name}
        )
        form.fields['first_name'].initial = request.user.first_name
        form.fields['last_name'].initial = request.user.last_name

        if form.is_valid():
            request.user.first_name = form.cleaned_data['first_name']
            request.user.last_name = form.cleaned_data['last_name']
            request.user.save()

            if 'avatar' in request.FILES and profile.avatar:
                try:
                    import os
                    old_avatar_path = profile.avatar.path
                    if os.path.exists(old_avatar_path):
                        os.remove(old_avatar_path)
                except Exception:
                    pass

            form.save()

            changed_fields = []
            
            if old_first_name != request.user.first_name:
                changed_fields.append('Имя')
            if old_last_name != request.user.last_name:
                changed_fields.append('Фамилия')
            
            profile.refresh_from_db()
            
            if old_birth_date != profile.birth_date:
                changed_fields.append('Дата рождения')
            if old_gender != profile.gender:
                changed_fields.append('Пол')
            if old_location != profile.location:
                changed_fields.append('Местоположение')
            if old_bio != profile.bio:
                changed_fields.append('О себе')
            if old_telegram != profile.telegram:
                changed_fields.append('Telegram')
            if old_vk != profile.vk:
                changed_fields.append('ВКонтакте')
            if old_hide_online != profile.hide_online:
                changed_fields.append('Настройки приватности')
            
            new_avatar = profile.avatar.name if profile.avatar else None
            if old_avatar != new_avatar:
                changed_fields.append('Фото профиля')

            if changed_fields:
                from notifications.utils import create_profile_updated_notification
                create_profile_updated_notification(request.user, changed_fields)

            if request.headers.get('HX-Request'):
                updated_profile = UserProfile.objects.get(user=request.user)
                new_form = UserProfileForm(instance=updated_profile)
                new_form.fields['first_name'].initial = request.user.first_name
                new_form.fields['last_name'].initial = request.user.last_name
                return TemplateResponse(request, 'users/partials/my_profile.html', {
                    'form': new_form,
                    'profile': updated_profile,
                    'user': request.user,
                    'success': True,
                })
            return redirect('users:my_profile')
        else:
            if request.headers.get('HX-Request'):
                return TemplateResponse(request, 'users/partials/my_profile.html', {
                    'form': form,
                    'profile': profile,
                    'user': request.user,
                })
    else:
        if not request.headers.get('HX-Request'):
            return redirect('users:profile')

        form = UserProfileForm(instance=profile)
        form.fields['first_name'].initial = request.user.first_name
        form.fields['last_name'].initial = request.user.last_name

    if request.headers.get('HX-Request'):
        return TemplateResponse(request, 'users/partials/my_profile.html', {
            'form': form,
            'profile': profile,
            'user': request.user,
        })

    return redirect('users:profile')


@login_required(login_url='/users/login')
def remove_avatar(request):
    _clear_messages(request)
    
    if request.method == 'POST':
        profile = get_object_or_404(UserProfile, user=request.user)
        if profile.avatar:
            try:
                import os
                if os.path.exists(profile.avatar.path):
                    os.remove(profile.avatar.path)
            except Exception:
                pass
            profile.avatar = None
            profile.save()

        if request.headers.get('HX-Request'):
            form = UserProfileForm(instance=profile)
            form.fields['first_name'].initial = request.user.first_name
            form.fields['last_name'].initial = request.user.last_name
            return TemplateResponse(request, 'users/partials/my_profile.html', {
                'form': form,
                'profile': profile,
                'user': request.user,
                'success_avatar': True,
            })
    return redirect('users:my_profile')


@login_required(login_url='/users/login')
def public_profile_view(request, user_id):
    viewed_user = get_object_or_404(CustomUser, id=user_id)
    profile, _ = UserProfile.objects.get_or_create(user=viewed_user)

    viewer_profile = None
    if request.user.is_authenticated:
        viewer_profile, _ = UserProfile.objects.get_or_create(user=request.user)
    is_online, last_seen_display = profile.get_online_status_for_viewer(viewer_profile)

    completed_deals = Deal.objects.filter(
        Q(initiator=viewed_user) | Q(product__owner=viewed_user),
        status='completed'
    ).count()

    reviews = Review.objects.filter(seller=viewed_user)
    reviews_count = reviews.count()
    avg_rating = reviews.aggregate(avg=Avg('rating'))['avg']

    active_listings = Product.objects.filter(
        owner=viewed_user,
        is_active=True,
        moderation__status=ModerationStatus.APPROVED
    ).select_related('category').order_by('-created_at')[:6]

    context = {
        'viewed_user': viewed_user,
        'profile': profile,
        'completed_deals': completed_deals,
        'reviews_count': reviews_count,
        'avg_rating': round(avg_rating, 1) if avg_rating else None,
        'is_own_profile': request.user.id == viewed_user.id,
        'is_online': is_online,
        'last_seen_display': last_seen_display,
        'active_listings': active_listings,
    }

    return TemplateResponse(request, 'users/public_profile.html', context)


def logout_view(request):
    logout(request)
    if request.headers.get('HX-Request'):
        return HttpResponse(headers={'HX-Redirect': reverse('main:index')})
    return redirect('main:index')


@login_required
def order_history(request):
    _clear_messages(request)
    
    if not request.headers.get('HX-Request'):
        return redirect('users:profile')

    orders_as_buyer = list(Order.objects.filter(user=request.user))
    orders_as_seller = list(Order.objects.filter(
        items__product__owner=request.user
    ).distinct())
    
    order_ids = set([o.id for o in orders_as_buyer] + [o.id for o in orders_as_seller])
    orders = Order.objects.filter(id__in=order_ids).order_by('-created_at')
    
    return TemplateResponse(request, 'users/partials/order_history_full.html', {
        'orders': orders
    })


@login_required
def order_detail(request, order_id):
    _clear_messages(request)
    
    if not request.headers.get('HX-Request'):
        return redirect('users:profile')

    order = get_object_or_404(
        Order.objects.prefetch_related('items__product__owner'), 
        id=order_id
    )
    
    is_buyer = order.user == request.user
    is_seller = order.items.filter(product__owner=request.user).exists()
    
    if not (is_buyer or is_seller):
        return HttpResponse("Доступ запрещен", status=403)
    
    return TemplateResponse(request, 'users/partials/order_detail.html', {
        'order': order,
        'is_buyer': is_buyer,
        'is_seller': is_seller
    })


@login_required(login_url='/users/login')
def wishlist_view(request):
    _clear_messages(request)
    
    if not request.headers.get('HX-Request'):
        return redirect('users:profile')

    wishlist_items = Wishlist.objects.filter(user=request.user).select_related('product')
    return TemplateResponse(request, 'users/partials/wishlist.html', {'wishlist_items': wishlist_items})


@login_required(login_url='/users/login')
def add_to_wishlist(request, product_slug):
    if request.method == 'POST':
        product = get_object_or_404(Product, slug=product_slug)
        wishlist_item, created = Wishlist.objects.get_or_create(
            user=request.user,
            product=product
        )
        
        if created:
            return JsonResponse({
                'success': True,
                'message': 'Товар добавлен в список желаний'
            })
        else:
            return JsonResponse({
                'success': False,
                'message': 'Товар уже в списке желаний'
            })
    
    return JsonResponse({'success': False, 'message': 'Invalid request'}, status=400)


@login_required(login_url='/users/login')
def remove_from_wishlist(request, wishlist_id):
    _clear_messages(request)
    
    if request.method in ['POST', 'DELETE']:
        wishlist_item = get_object_or_404(Wishlist, id=wishlist_id, user=request.user)
        wishlist_item.delete()
        
        if request.headers.get('HX-Request'):
            wishlist_items = Wishlist.objects.filter(user=request.user).select_related('product')
            return TemplateResponse(request, 'users/partials/wishlist.html', {'wishlist_items': wishlist_items})
        
        return JsonResponse({'success': True, 'message': 'Товар удален из списка желаний'})
    
    return JsonResponse({'success': False, 'message': 'Invalid request'}, status=400)


@login_required(login_url='/users/login')
def check_wishlist_status(request, product_slug):
    product = get_object_or_404(Product, slug=product_slug)
    in_wishlist = Wishlist.objects.filter(user=request.user, product=product).exists()
    return JsonResponse({'in_wishlist': in_wishlist})


@never_cache
@login_required(login_url='/users/login')
def create_listing_view(request):
    _clear_messages(request)
    
    if request.method == 'POST':
        form = ProductForm(request.POST, request.FILES)
        if form.is_valid():
            product = form.save(commit=False)
            product.owner = request.user
            product.is_active = False
            
            category_name = product.category.name.lower() if product.category else ''
            is_clothing = 'одежда' in category_name or 'odezhda' in category_name
            product.has_size = is_clothing
            
            product.save()
            
            images = request.FILES.getlist('additional_images')[:5]
            for image in images:
                ProductImage.objects.create(product=product, image=image)
            
            if is_clothing:
                no_size = request.POST.get('no_size')
                custom_size_value = request.POST.get('custom_size')
                numeric_size_value = request.POST.get('numeric_size')
                
                if no_size:
                    no_size_obj, created = Size.objects.get_or_create(name='Размер неизвестен')
                    ProductSize.objects.create(
                        product=product,
                        size=no_size_obj,
                        stock=product.total_stock
                    )
                elif custom_size_value and custom_size_value.strip():
                    ProductSize.objects.create(
                        product=product,
                        custom_size=custom_size_value.strip(),
                        stock=product.total_stock
                    )
                elif numeric_size_value and numeric_size_value.strip():
                    ProductSize.objects.create(
                        product=product,
                        custom_size=numeric_size_value.strip(),
                        stock=product.total_stock
                    )
                else:
                    sizes = form.cleaned_data.get('sizes')
                    if sizes:
                        stock_per_size = product.total_stock // len(sizes) if len(sizes) > 0 else product.total_stock
                        for size in sizes:
                            if size.name != 'One Size':
                                ProductSize.objects.create(
                                    product=product,
                                    size=size,
                                    stock=stock_per_size
                                )
                    else:
                        default_size, created = Size.objects.get_or_create(name='One Size')
                        ProductSize.objects.create(
                            product=product,
                            size=default_size,
                            stock=product.total_stock
                        )
            
            ProductModeration.objects.create(
                product=product,
                status=ModerationStatus.PENDING
            )
            
            if request.headers.get('HX-Request'):
                return HttpResponse(status=200)
            return redirect('users:my_listings')
    else:
        if not request.headers.get('HX-Request'):
            return redirect('users:profile')
        form = ProductForm()
    
    standard_sizes = ['XS', 'S', 'M', 'L', 'XL', 'XXL', 'XXXL', 'One Size', 'Размер неизвестен']
    sizes = Size.objects.filter(name__in=standard_sizes)
    
    return TemplateResponse(request, 'users/partials/create_listing_form.html', {
        'form': form,
        'sizes': sizes
    })


@never_cache
@login_required(login_url='/users/login')
def edit_listing_view(request, product_id):
    _clear_messages(request)
    
    product = get_object_or_404(Product, id=product_id, owner=request.user)
    
    try:
        if product.moderation.status != ModerationStatus.PENDING:
            if request.headers.get('HX-Request'):
                return HttpResponse(headers={'HX-Redirect': reverse('users:my_listings')})
            return redirect('users:my_listings')
    except ProductModeration.DoesNotExist:
        return redirect('users:my_listings')
    
    if request.method == 'POST':
        form = ProductForm(request.POST, request.FILES, instance=product)
        if form.is_valid():
            product = form.save(commit=False)
            
            category_name = product.category.name.lower() if product.category else ''
            is_clothing = 'одежда' in category_name or 'odezhda' in category_name
            product.has_size = is_clothing
            
            product.save()
            
            if 'main_image' in request.FILES:
                product.main_image = request.FILES['main_image']
                product.save()
            
            keep_images = request.POST.getlist('keep_images')
            if keep_images:
                ProductImage.objects.filter(product=product).exclude(id__in=keep_images).delete()
            else:
                ProductImage.objects.filter(product=product).delete()
            
            images = request.FILES.getlist('additional_images')[:5 - ProductImage.objects.filter(product=product).count()]
            for image in images:
                ProductImage.objects.create(product=product, image=image)
            
            if is_clothing:
                ProductSize.objects.filter(product=product).delete()
                
                no_size = request.POST.get('no_size')
                custom_size_value = request.POST.get('custom_size')
                numeric_size_value = request.POST.get('numeric_size')
                
                if no_size:
                    no_size_obj, created = Size.objects.get_or_create(name='Размер неизвестен')
                    ProductSize.objects.create(
                        product=product,
                        size=no_size_obj,
                        stock=product.total_stock
                    )
                elif custom_size_value and custom_size_value.strip():
                    ProductSize.objects.create(
                        product=product,
                        custom_size=custom_size_value.strip(),
                        stock=product.total_stock
                    )
                elif numeric_size_value and numeric_size_value.strip():
                    ProductSize.objects.create(
                        product=product,
                        custom_size=numeric_size_value.strip(),
                        stock=product.total_stock
                    )
                else:
                    sizes = form.cleaned_data.get('sizes')
                    if sizes:
                        stock_per_size = product.total_stock // len(sizes) if len(sizes) > 0 else product.total_stock
                        for size in sizes:
                            if size.name != 'One Size':
                                ProductSize.objects.create(
                                    product=product,
                                    size=size,
                                    stock=stock_per_size
                                )
                    else:
                        default_size, created = Size.objects.get_or_create(name='One Size')
                        ProductSize.objects.create(
                            product=product,
                            size=default_size,
                            stock=product.total_stock
                        )
            
            if request.headers.get('HX-Request'):
                return HttpResponse(status=200)
            return redirect('users:my_listings')
        else:
            standard_sizes = ['XS', 'S', 'M', 'L', 'XL', 'XXL', 'XXXL', 'One Size', 'Размер неизвестен']
            sizes = Size.objects.filter(name__in=standard_sizes)
            
            return TemplateResponse(request, 'users/partials/create_listing_form.html', {
                'form': form,
                'sizes': sizes,
                'editing_product': product
            })
    else:
        if not request.headers.get('HX-Request'):
            return redirect('users:profile')
        
        form = ProductForm(instance=product)
    
    standard_sizes = ['XS', 'S', 'M', 'L', 'XL', 'XXL', 'XXXL', 'One Size', 'Размер неизвестен']
    sizes = Size.objects.filter(name__in=standard_sizes)
    
    return TemplateResponse(request, 'users/partials/create_listing_form.html', {
        'form': form,
        'sizes': sizes,
        'editing_product': product
    })


@login_required(login_url='/users/login')
def my_listings_view(request):
    _clear_messages(request)
    
    if not request.headers.get('HX-Request'):
        return redirect('users:profile')

    ITEMS_PER_PAGE = 6
    
    active_page = int(request.GET.get('active_page', 1))
    inactive_page = int(request.GET.get('inactive_page', 1))
    pending_page = int(request.GET.get('pending_page', 1))

    user_products = Product.objects.filter(owner=request.user).select_related('moderation', 'category').order_by('-created_at')
    
    active_listings = []
    inactive_listings = []
    pending_listings = []
    
    for product in user_products:
        try:
            mod_status = product.moderation.status
            if product.total_stock == 0:
                inactive_listings.append(product)
            elif mod_status == ModerationStatus.APPROVED and product.is_active:
                active_listings.append(product)
            elif mod_status == ModerationStatus.APPROVED and not product.is_active:
                inactive_listings.append(product)
            elif mod_status == ModerationStatus.PENDING:
                pending_listings.append(product)
            elif mod_status == ModerationStatus.REJECTED:
                inactive_listings.append(product)
        except ProductModeration.DoesNotExist:
            ProductModeration.objects.create(
                product=product,
                status=ModerationStatus.APPROVED
            )
            product.is_active = True
            product.save()
            if product.total_stock == 0:
                inactive_listings.append(product)
            else:
                active_listings.append(product)
    
    from django.core.paginator import Paginator, EmptyPage
    
    active_paginator = Paginator(active_listings, ITEMS_PER_PAGE)
    inactive_paginator = Paginator(inactive_listings, ITEMS_PER_PAGE)
    pending_paginator = Paginator(pending_listings, ITEMS_PER_PAGE)
    
    try:
        active_page_obj = active_paginator.page(active_page)
    except EmptyPage:
        active_page_obj = active_paginator.page(1)
    
    try:
        inactive_page_obj = inactive_paginator.page(inactive_page)
    except EmptyPage:
        inactive_page_obj = inactive_paginator.page(1)
    
    try:
        pending_page_obj = pending_paginator.page(pending_page)
    except EmptyPage:
        pending_page_obj = pending_paginator.page(1)
    
    return TemplateResponse(request, 'users/partials/my_listings.html', {
        'active_listings': active_page_obj,
        'active_total': len(active_listings),
        'inactive_listings': inactive_page_obj,
        'inactive_total': len(inactive_listings),
        'pending_listings': pending_page_obj,
        'pending_total': len(pending_listings),
    })


@login_required(login_url='/users/login')
def delete_listing(request, product_id):
    _clear_messages(request)
    
    if request.method == 'POST':
        product = get_object_or_404(Product, id=product_id, owner=request.user)
        product.delete()
        
        if request.headers.get('HX-Request'):
            Product.objects.filter(owner=request.user, total_stock=0).delete()

            user_products = Product.objects.filter(owner=request.user).select_related('moderation')
            
            approved_listings = []
            pending_listings = []
            rejected_listings = []
            
            for prod in user_products:
                try:
                    if prod.moderation.status == ModerationStatus.APPROVED:
                        approved_listings.append(prod)
                    elif prod.moderation.status == ModerationStatus.PENDING:
                        pending_listings.append(prod)
                    elif prod.moderation.status == ModerationStatus.REJECTED:
                        rejected_listings.append(prod)
                except ProductModeration.DoesNotExist:
                    ProductModeration.objects.create(
                        product=prod,
                        status=ModerationStatus.APPROVED
                    )
                    prod.is_active = True
                    prod.save()
                    approved_listings.append(prod)
            
            return TemplateResponse(request, 'users/partials/my_listings.html', {
                'approved_listings': approved_listings,
                'pending_listings': pending_listings,
                'rejected_listings': rejected_listings,
            })
        return redirect('users:my_listings')
    
    return JsonResponse({'success': False, 'message': 'Invalid request'}, status=400)


@login_required
def my_reviews_view(request):
    _clear_messages(request)
    
    if not request.headers.get('HX-Request'):
        return redirect('users:profile')

    reviews_given = Review.objects.filter(reviewer=request.user).select_related('seller', 'order')
    reviews_received = Review.objects.filter(seller=request.user).select_related('reviewer', 'order')
    
    return TemplateResponse(request, 'users/partials/my_reviews.html', {
        'reviews_given': reviews_given,
        'reviews_received': reviews_received,
    })


@login_required
def leave_review_view(request):
    _clear_messages(request)
    
    if not request.headers.get('HX-Request'):
        return redirect('users:profile')

    pending_reviews = Deal.objects.filter(
        initiator=request.user,
        status=Deal.DealStatus.COMPLETED,
        review__isnull=True
    ).select_related('product', 'owner').order_by('-completed_at')

    return TemplateResponse(request, 'users/partials/leave_review.html', {
        'pending_reviews': pending_reviews
    })


@login_required
def review_modal(request, order_id):
    _clear_messages(request)
    
    order = get_object_or_404(Order, id=order_id, user=request.user, status='delivered')
    
    if hasattr(order, 'review'):
        return HttpResponse("Вы уже оставили отзыв на этот заказ", status=400)
    
    seller = order.items.first().product.owner if order.items.exists() else None
    
    if not seller:
        return HttpResponse("Продавец не найден", status=400)
    
    form = ReviewForm()
    
    return TemplateResponse(request, 'users/partials/review_modal.html', {
        'order': order,
        'seller': seller,
        'form': form,
    })


@login_required
def create_review(request, order_id):
    order = get_object_or_404(Order, id=order_id, user=request.user, status='delivered')
    
    if hasattr(order, 'review'):
        return HttpResponse("Вы уже оставили отзыв на этот заказ", status=400)
    
    seller = order.items.first().product.owner if order.items.exists() else None
    
    if not seller:
        return HttpResponse("Продавец не найден", status=400)
    
    if request.method == 'POST':
        form = ReviewForm(request.POST)
        if form.is_valid():
            review = form.save(commit=False)
            review.order = order
            review.reviewer = request.user
            review.seller = seller
            review.save()
            
            seller.check_auto_block()
            
            if request.headers.get('HX-Request'):
                return TemplateResponse(request, 'users/partials/order_detail.html', {
                    'order': order,
                    'is_buyer': True,
                    'is_seller': False,
                    'review_submitted': True
                })
            
            messages.success(request, 'Отзыв успешно добавлен!')
            return redirect('users:order_history')
        else:
            return TemplateResponse(request, 'users/partials/review_modal.html', {
                'order': order,
                'seller': seller,
                'form': form,
            })
    
    return HttpResponse("Invalid request", status=400)


def seller_reviews(request, seller_id):
    seller = get_object_or_404(CustomUser, id=seller_id)
    reviews = Review.objects.filter(seller=seller).select_related('reviewer', 'order')
    
    return TemplateResponse(request, 'users/partials/seller_reviews.html', {
        'seller': seller,
        'reviews': reviews,
    })


@login_required
def dispute_review_modal(request, review_id):
    _clear_messages(request)
    
    review = get_object_or_404(Review, id=review_id, seller=request.user)
    
    existing_dispute = ReviewDispute.objects.filter(
        review=review, 
        author=request.user,
        status='pending'
    ).first()
    
    if existing_dispute:
        return HttpResponse("У вас уже есть активное обращение по этому отзыву", status=400)
    
    form = ReviewDisputeForm()
    
    return TemplateResponse(request, 'users/partials/dispute_review_modal.html', {
        'review': review,
        'form': form,
    })


@login_required
def create_dispute(request, review_id):
    review = get_object_or_404(Review, id=review_id, seller=request.user)
    
    existing_dispute = ReviewDispute.objects.filter(
        review=review,
        author=request.user,
        status='pending'
    ).first()
    
    if existing_dispute:
        return HttpResponse("У вас уже есть активное обращение по этому отзыву", status=400)
    
    if request.method == 'POST':
        form = ReviewDisputeForm(request.POST, request.FILES)
        if form.is_valid():
            dispute = form.save(commit=False)
            dispute.review = review
            dispute.author = request.user
            dispute.save()
            
            if request.headers.get('HX-Request'):
                return HttpResponse(
                    '<div class="p-6 text-center">'
                    '<div class="w-16 h-16 mx-auto mb-4 rounded-full flex items-center justify-center" style="background-color: #1a2a28;">'
                    '<svg class="w-8 h-8 text-[#D2C4B3]" fill="none" stroke="currentColor" viewBox="0 0 24 24">'
                    '<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7"/>'
                    '</svg></div>'
                    '<h3 class="text-lg font-bold text-white mb-2">Обращение отправлено</h3>'
                    '<p class="text-sm text-gray-400">Ваше обращение будет рассмотрено модератором</p>'
                    '<button onclick="closeDisputeModal()" class="mt-4 w-full py-3 px-4 rounded-lg font-semibold text-sm transition-colors" '
                    'style="background-color: #D2C4B3; color: black;">Закрыть</button>'
                    '</div>'
                )
            
            messages.success(request, 'Обращение отправлено на рассмотрение!')
            return redirect('users:my_reviews')
        else:
            return TemplateResponse(request, 'users/partials/dispute_review_modal.html', {
                'review': review,
                'form': form,
            })
    
    return HttpResponse("Invalid request", status=400)


@login_required
def create_deal(request, product_slug):
    product = get_object_or_404(Product, slug=product_slug, is_active=True)
    
    if product.owner == request.user:
        messages.error(request, 'Нельзя создать сделку на свою вещь')
        return redirect('main:product_detail', product_slug=product_slug)
    
    if request.user.is_blocked:
        messages.error(request, 'Ваш аккаунт заблокирован. Создание сделок недоступно.')
        return redirect('main:product_detail', product_slug=product_slug)
    
    existing_deal = Deal.objects.filter(
        product=product,
        initiator=request.user,
        status=Deal.DealStatus.ACTIVE
    ).first()
    
    if existing_deal:
        messages.info(request, 'У вас уже есть активная сделка на эту вещь')
        return redirect('users:deal_detail', deal_id=existing_deal.id)
    
    if request.method == 'POST':
        form = DealForm(request.POST)
        if form.is_valid():
            deal = form.save(commit=False)
            deal.product = product
            deal.initiator = request.user
            deal.owner = product.owner
            deal.save()
            
            product_size = product.product_sizes.filter(stock__gt=0).first()
            if product_size:
                product_size.stock -= 1
                product_size.save()
                
                product.total_stock = sum(
                    ps.stock for ps in product.product_sizes.all()
                )
                if product.total_stock == 0:
                    product.is_active = False
                product.save()
            
            from chats.models import Chat, Message
            
            chat = Chat.objects.filter(
                participants=request.user
            ).filter(
                participants=product.owner
            ).first()
            
            if not chat:
                chat = Chat.objects.create()
                chat.participants.add(request.user, product.owner)
            
            banner_text = (
                f"Новая сделка {deal.deal_code}\n"
                f"Вещь: {product.name}\n"
                f"Место: {deal.meeting_place}\n"
                f"Время: {deal.meeting_date.strftime('%d.%m.%Y %H:%M')}"
            )
            if deal.initiator_note:
                banner_text += f"\nСообщение: {deal.initiator_note}"
            
            Message.objects.create(
                chat=chat,
                sender=request.user,
                text=banner_text,
                is_system=True,
                deal=deal,
            )
            
            from notifications.signals import notify_on_deal_created
            notify_on_deal_created(deal, chat)
            
            messages.success(request, f'Сделка {deal.deal_code} создана! Баннер отправлен в чат.')
            
            if request.headers.get('HX-Request'):
                return HttpResponse(
                    headers={'HX-Redirect': reverse('users:deal_detail', args=[deal.id])}
                )
            return redirect('users:deal_detail', deal_id=deal.id)
    else:
        if not request.headers.get('HX-Request'):
            return redirect('main:product_detail', product_slug=product_slug)
        form = DealForm()
    
    return TemplateResponse(request, 'users/partials/create_deal.html', {
        'form': form,
        'product': product,
    })

@login_required
def deal_history(request):
    _clear_messages(request)
    
    if not request.headers.get('HX-Request'):
        return redirect('users:profile')

    deals = Deal.objects.filter(
        Q(initiator=request.user) | Q(owner=request.user)
    ).select_related('product', 'initiator', 'owner').order_by('-created_at')
    
    active_deals = deals.filter(status=Deal.DealStatus.ACTIVE)
    completed_deals = deals.filter(status=Deal.DealStatus.COMPLETED)
    cancelled_deals = deals.filter(status=Deal.DealStatus.CANCELLED)
    
    return TemplateResponse(request, 'users/partials/deal_history.html', {
        'active_deals': active_deals,
        'completed_deals': completed_deals,
        'cancelled_deals': cancelled_deals,
    })


@login_required
def deal_detail(request, deal_id):
    _clear_messages(request)

    deal = get_object_or_404(
        Deal.objects.select_related('product', 'initiator', 'owner'),
        id=deal_id
    )

    is_initiator = deal.initiator == request.user
    is_owner = deal.owner == request.user

    if not (is_initiator or is_owner):
        return HttpResponse("Доступ запрещен", status=403)

    context = {
        'deal': deal,
        'is_initiator': is_initiator,
        'is_owner': is_owner,
    }

    if not request.headers.get('HX-Request'):
        return TemplateResponse(request, 'users/deal_detail_page.html', context)

    return TemplateResponse(request, 'users/partials/deal_detail.html', context)


@login_required
def confirm_deal(request, deal_id):
    _clear_messages(request)
    
    deal = get_object_or_404(Deal, id=deal_id, status=Deal.DealStatus.ACTIVE)
    
    is_owner = deal.owner == request.user
    is_initiator = deal.initiator == request.user
    
    if not is_owner:
        return HttpResponse("Только владелец может подтвердить передачу", status=403)
    
    if request.method == 'POST':
        deal.owner_confirmed = True
        deal.complete()
        
        if request.headers.get('HX-Request'):
            return TemplateResponse(request, 'users/partials/deal_detail.html', {
                'deal': deal,
                'is_initiator': False,
                'is_owner': True,
            })
        
        messages.success(request, 'Сделка завершена! Вы подтвердили передачу вещи.')
        return redirect('users:deal_detail', deal_id=deal.id)
    
    return HttpResponse("Invalid request", status=400)


@login_required
def cancel_deal(request, deal_id):
    _clear_messages(request)
    
    deal = get_object_or_404(Deal, id=deal_id, status=Deal.DealStatus.ACTIVE)
    
    is_initiator = deal.initiator == request.user
    is_owner = deal.owner == request.user
    
    if not (is_initiator or is_owner):
        return HttpResponse("Доступ запрещен", status=403)
    
    if request.method == 'POST':
        form = CancelDealForm(request.POST)
        if form.is_valid():
            reason = form.cleaned_data.get('cancel_reason', '')
            who = 'Получатель' if is_initiator else 'Владелец'
            deal.cancel(reason=f'{who}: {reason}' if reason else f'Отменено: {who}')
            
            product = deal.product
            product_sizes = product.product_sizes.all()
            if product_sizes.exists():
                ps = product_sizes.first()
                ps.stock += 1
                ps.save()
                
                product.total_stock = sum(
                    p.stock for p in product.product_sizes.all()
                )
                if not product.is_active and product.total_stock > 0:
                    product.is_active = True
                product.save()
            
            messages.success(request, 'Сделка отменена.')
            
            if request.headers.get('HX-Request'):
                return HttpResponse(
                    headers={'HX-Redirect': reverse('users:deal_history')}
                )
            return redirect('users:deal_history')
    else:
        form = CancelDealForm()
    
    return TemplateResponse(request, 'users/partials/cancel_deal_modal.html', {
        'deal': deal,
        'form': form,
    })


@login_required
def deal_review_modal(request, deal_id):
    _clear_messages(request)
    
    deal = get_object_or_404(Deal, id=deal_id, status=Deal.DealStatus.COMPLETED)
    
    is_initiator = deal.initiator == request.user
    
    if not is_initiator:
        return HttpResponse("Только получатель может оставить отзыв", status=403)
    
    if hasattr(deal, 'review'):
        return HttpResponse("Вы уже оставили отзыв по этой сделке", status=400)
    
    form = ReviewForm()
    
    return TemplateResponse(request, 'users/partials/deal_review_modal.html', {
        'deal': deal,
        'seller': deal.owner,
        'form': form,
    })


@login_required
def create_deal_review(request, deal_id):
    deal = get_object_or_404(Deal, id=deal_id, status=Deal.DealStatus.COMPLETED)
    
    if deal.initiator != request.user:
        return HttpResponse("Только получатель может оставить отзыв", status=403)
    
    if hasattr(deal, 'review'):
        return HttpResponse("Вы уже оставили отзыв по этой сделке", status=400)
    
    if request.method == 'POST':
        form = ReviewForm(request.POST)
        if form.is_valid():
            review = form.save(commit=False)
            review.deal = deal
            review.reviewer = request.user
            review.seller = deal.owner
            review.save()
            
            deal.owner.check_auto_block()
            
            if request.headers.get('HX-Request'):
                if request.GET.get('from_tab') == '1':
                    pending_reviews = Deal.objects.filter(
                        initiator=request.user,
                        status=Deal.DealStatus.COMPLETED,
                        review__isnull=True
                    ).select_related('product', 'owner').order_by('-completed_at')
                    return TemplateResponse(request, 'users/partials/leave_review.html', {'pending_reviews': pending_reviews})
                
                return TemplateResponse(request, 'users/partials/deal_detail.html', {
                    'deal': deal,
                    'is_initiator': True,
                    'is_owner': False,
                    'review_submitted': True
                })
            
            messages.success(request, 'Отзыв успешно добавлен!')
            return redirect('users:deal_detail', deal_id=deal.id)
        else:
            return TemplateResponse(request, 'users/partials/deal_review_modal.html', {
                'deal': deal,
                'seller': deal.owner,
                'form': form,
            })
    
    return HttpResponse("Invalid request", status=400)
