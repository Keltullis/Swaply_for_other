import json
import httpx
from django.http import JsonResponse
from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
from django.conf import settings
from django.db.models import Q

from .models import FAQ, FAQCategory, SupportSession, SupportMessage, Manager


def get_or_create_session(user):
    session = SupportSession.objects.filter(
        user=user,
        status__in=['bot', 'waiting', 'active']
    ).first()
    
    if not session:
        session = SupportSession.objects.create(user=user, status='bot')
        SupportMessage.objects.create(
            session=session,
            sender='bot',
            text='Здравствуйте! Я бот техподдержки. Выберите вопрос из списка или напишите свой. Если не найдёте ответ, нажмите "Связаться с менеджером".'
        )
    
    return session


@login_required
def widget_html(request):
    session = get_or_create_session(request.user)
    messages = session.messages.all().order_by('created_at')
    
    user_messages_count = messages.filter(sender='user').count()
    show_faq_buttons = session.status == 'bot' and user_messages_count == 0
    
    faqs = []
    if show_faq_buttons:
        faqs = list(FAQ.objects.filter(is_active=True)[:6])
    
    return render(request, 'support/widget.html', {
        'session': session,
        'messages': messages,
        'show_faq_buttons': show_faq_buttons,
        'faqs': faqs,
    })


@login_required
def get_messages(request):
    session = get_or_create_session(request.user)
    messages = session.messages.all().order_by('created_at')
    
    user_messages_count = messages.filter(sender='user').count()
    show_faq_buttons = session.status == 'bot' and user_messages_count == 0
    
    faqs = []
    if show_faq_buttons:
        faqs = list(FAQ.objects.filter(is_active=True)[:6])
    
    return render(request, 'support/partials/messages.html', {
        'messages': messages,
        'session': session,
        'show_faq_buttons': show_faq_buttons,
        'faqs': faqs,
    })


@login_required
def get_session_status(request):
    session = get_or_create_session(request.user)
    
    manager_info = None
    if session.manager and session.status == 'active':
        manager_info = {
            'name': session.manager.display_name,
            'avatar': session.manager.avatar_url,
        }
    
    return JsonResponse({
        'status': session.status,
        'manager': manager_info,
    })


@login_required
@require_http_methods(["POST"])
def send_message(request):
    session = get_or_create_session(request.user)
    
    try:
        data = json.loads(request.body)
        text = data.get('text', '').strip()
    except json.JSONDecodeError:
        text = request.POST.get('text', '').strip()
    
    if not text:
        return JsonResponse({'error': 'Пустое сообщение'}, status=400)
    
    SupportMessage.objects.create(
        session=session,
        sender='user',
        text=text
    )
    
    if session.status == 'bot':
        faq_answer = search_faq(text)
        if faq_answer:
            SupportMessage.objects.create(
                session=session,
                sender='bot',
                text=faq_answer
            )
    
    if session.status == 'active' and session.manager:
        notify_manager_new_message(session, text)
    
    messages = session.messages.all().order_by('created_at')
    return render(request, 'support/partials/messages.html', {
        'messages': messages,
        'session': session,
    })


@login_required
@require_http_methods(["POST"])
def select_faq(request):
    session = get_or_create_session(request.user)
    
    try:
        data = json.loads(request.body)
        faq_id = data.get('faq_id')
    except json.JSONDecodeError:
        faq_id = request.POST.get('faq_id')
    
    try:
        faq = FAQ.objects.get(id=faq_id, is_active=True)
    except FAQ.DoesNotExist:
        return JsonResponse({'error': 'FAQ не найден'}, status=404)
    
    SupportMessage.objects.create(
        session=session,
        sender='user',
        text=faq.question
    )
    
    SupportMessage.objects.create(
        session=session,
        sender='bot',
        text=faq.answer
    )
    
    messages = session.messages.all().order_by('created_at')
    return render(request, 'support/partials/messages.html', {
        'messages': messages,
        'session': session,
    })


@login_required
@require_http_methods(["POST"])
def request_manager(request):
    session = get_or_create_session(request.user)
    
    if session.status == 'waiting':
        return widget_html(request)
    
    if session.status == 'active':
        return widget_html(request)
    
    if session.status not in ['bot']:
        return widget_html(request)
    
    active_sessions = SupportSession.objects.filter(status='active').values_list('manager_id', flat=True)
    all_managers = Manager.objects.filter(is_active=True, telegram_chat_id__isnull=False)
    available_managers = all_managers.exclude(id__in=active_sessions)
    
    session.status = 'waiting'
    session.save()
    
    if available_managers.count() == 0 and all_managers.count() > 0:
        SupportMessage.objects.create(
            session=session,
            sender='system',
            text='Все менеджеры сейчас заняты. Пожалуйста, ожидайте — вам ответят как только освободятся.'
        )
    else:
        SupportMessage.objects.create(
            session=session,
            sender='system',
            text='Запрос отправлен. Ожидайте подключения менеджера...'
        )
    
    notify_managers_new_request(session)
    
    return widget_html(request)


@login_required
@require_http_methods(["POST"])
def close_session(request):
    session = get_or_create_session(request.user)
    
    if session.status == 'closed':
        return widget_html(request)
    
    session.close()
    
    SupportMessage.objects.create(
        session=session,
        sender='system',
        text='Вы завершили разговор. Спасибо за обращение!'
    )
    
    if session.manager:
        notify_manager_session_closed(session)
    
    return widget_html(request)


@login_required
def new_session(request):
    old_session = SupportSession.objects.filter(
        user=request.user,
        status__in=['bot', 'waiting', 'active']
    ).first()
    
    if old_session:
        old_session.close()
    
    session = SupportSession.objects.create(user=request.user, status='bot')
    SupportMessage.objects.create(
        session=session,
        sender='bot',
        text='Здравствуйте! Я бот техподдержки. Выберите вопрос из списка или напишите свой.'
    )
    
    return widget_html(request)


def search_faq(text):
    text_lower = text.lower()
    
    faqs = FAQ.objects.filter(is_active=True)
    
    for faq in faqs:
        keywords = [k.strip().lower() for k in faq.keywords.split(',') if k.strip()]
        question_words = faq.question.lower()
        
        for keyword in keywords:
            if keyword in text_lower:
                return faq.answer
        
        if len(text_lower) > 5:
            words = text_lower.split()
            matches = sum(1 for w in words if w in question_words)
            if matches >= len(words) * 0.5:
                return faq.answer
    
    return None


def get_telegram_bot_token():
    return getattr(settings, 'TELEGRAM_BOT_TOKEN', None)


async def send_telegram_message_async(chat_id, text, reply_markup=None):
    token = get_telegram_bot_token()
    if not token:
        return False
    
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    data = {
        'chat_id': chat_id,
        'text': text,
        'parse_mode': 'HTML',
    }
    if reply_markup:
        data['reply_markup'] = json.dumps(reply_markup)
    
    async with httpx.AsyncClient() as client:
        try:
            response = await client.post(url, json=data)
            return response.status_code == 200
        except Exception:
            return False


def send_telegram_message(chat_id, text, reply_markup=None):
    token = get_telegram_bot_token()
    if not token:
        return False
    
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    data = {
        'chat_id': chat_id,
        'text': text,
        'parse_mode': 'HTML',
    }
    if reply_markup:
        data['reply_markup'] = json.dumps(reply_markup)
    
    try:
        response = httpx.post(url, json=data)
        return response.status_code == 200
    except Exception:
        return False


def notify_managers_new_request(session):
    managers = Manager.objects.filter(is_active=True, telegram_chat_id__isnull=False)
    
    user = session.user
    user_info = f"<b>Имя:</b> {user.get_full_name() or user.username}\n"
    if hasattr(user, 'email') and user.email:
        user_info += f"<b>Email:</b> {user.email}\n"
    
    last_messages = session.messages.filter(sender='user').order_by('-created_at')[:3]
    messages_text = '\n'.join([f"• {m.text}" for m in reversed(last_messages)])
    
    text = (
        f"🔔 <b>Новый запрос в техподдержку!</b>\n\n"
        f"{user_info}\n"
        f"<b>Последние сообщения:</b>\n{messages_text}\n\n"
        f"<b>ID сессии:</b> {session.id}"
    )
    
    keyboard = {
        'inline_keyboard': [[
            {'text': '✅ Ответить', 'callback_data': f'accept_session:{session.id}'}
        ]]
    }
    
    for manager in managers:
        send_telegram_message(manager.telegram_chat_id, text, keyboard)
    
    session.telegram_notification_sent = True
    session.save()


def notify_manager_new_message(session, text):
    if not session.manager or not session.manager.telegram_chat_id:
        return
    
    message = (
        f"💬 <b>Сообщение от {session.user.get_full_name() or session.user.username}:</b>\n\n"
        f"{text}"
    )
    
    send_telegram_message(session.manager.telegram_chat_id, message)


def notify_manager_session_closed(session):
    if not session.manager or not session.manager.telegram_chat_id:
        return
    
    text = f"❌ Пользователь {session.user.get_full_name() or session.user.username} завершил разговор."
    send_telegram_message(session.manager.telegram_chat_id, text)


@csrf_exempt
@require_http_methods(["POST"])
def bot_accept_session(request):
    try:
        data = json.loads(request.body)
        session_id = data.get('session_id')
        manager_chat_id = data.get('manager_chat_id')
        secret = data.get('secret')
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)
    
    bot_secret = getattr(settings, 'TELEGRAM_BOT_SECRET', None)
    if not bot_secret or secret != bot_secret:
        return JsonResponse({'error': 'Unauthorized'}, status=403)
    
    try:
        session = SupportSession.objects.get(id=session_id)
        manager = Manager.objects.get(telegram_chat_id=manager_chat_id, is_active=True)
    except (SupportSession.DoesNotExist, Manager.DoesNotExist):
        return JsonResponse({'error': 'Not found'}, status=404)
    
    if session.status not in ['waiting', 'bot']:
        return JsonResponse({'error': 'Session not available'}, status=400)
    
    session.manager = manager
    session.status = 'active'
    session.save()
    
    SupportMessage.objects.create(
        session=session,
        sender='system',
        text=f'Менеджер {manager.display_name} подключился к чату!'
    )
    
    return JsonResponse({
        'success': True,
        'user_name': session.user.get_full_name() or session.user.username,
        'user_email': getattr(session.user, 'email', ''),
    })


@csrf_exempt
@require_http_methods(["POST"])
def bot_send_message(request):
    try:
        data = json.loads(request.body)
        session_id = data.get('session_id')
        manager_chat_id = data.get('manager_chat_id')
        text = data.get('text', '').strip()
        secret = data.get('secret')
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)
    
    bot_secret = getattr(settings, 'TELEGRAM_BOT_SECRET', None)
    if not bot_secret or secret != bot_secret:
        return JsonResponse({'error': 'Unauthorized'}, status=403)
    
    if not text:
        return JsonResponse({'error': 'Empty message'}, status=400)
    
    try:
        session = SupportSession.objects.get(id=session_id, status='active')
        manager = Manager.objects.get(telegram_chat_id=manager_chat_id, is_active=True)
    except (SupportSession.DoesNotExist, Manager.DoesNotExist):
        return JsonResponse({'error': 'Not found'}, status=404)
    
    if session.manager != manager:
        return JsonResponse({'error': 'Not your session'}, status=403)
    
    SupportMessage.objects.create(
        session=session,
        sender='manager',
        text=text,
        manager=manager
    )
    
    return JsonResponse({'success': True})


@csrf_exempt
@require_http_methods(["POST"])
def bot_close_session(request):
    try:
        data = json.loads(request.body)
        session_id = data.get('session_id')
        manager_chat_id = data.get('manager_chat_id')
        secret = data.get('secret')
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)
    
    bot_secret = getattr(settings, 'TELEGRAM_BOT_SECRET', None)
    if not bot_secret or secret != bot_secret:
        return JsonResponse({'error': 'Unauthorized'}, status=403)
    
    try:
        session = SupportSession.objects.get(id=session_id)
        manager = Manager.objects.get(telegram_chat_id=manager_chat_id, is_active=True)
    except (SupportSession.DoesNotExist, Manager.DoesNotExist):
        return JsonResponse({'error': 'Not found'}, status=404)
    
    session.close()
    
    SupportMessage.objects.create(
        session=session,
        sender='system',
        text=f'Менеджер {manager.display_name} завершил разговор. Спасибо за обращение!'
    )
    
    return JsonResponse({'success': True})


@csrf_exempt
@require_http_methods(["POST"])
def bot_get_messages(request):
    try:
        data = json.loads(request.body)
        session_id = data.get('session_id')
        secret = data.get('secret')
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)
    
    bot_secret = getattr(settings, 'TELEGRAM_BOT_SECRET', None)
    if not bot_secret or secret != bot_secret:
        return JsonResponse({'error': 'Unauthorized'}, status=403)
    
    try:
        session = SupportSession.objects.get(id=session_id)
    except SupportSession.DoesNotExist:
        return JsonResponse({'error': 'Not found'}, status=404)
    
    messages = session.messages.all().order_by('created_at')
    
    return JsonResponse({
        'messages': [
            {
                'id': m.id,
                'sender': m.sender,
                'text': m.text,
                'created_at': m.created_at.isoformat(),
            }
            for m in messages
        ],
        'status': session.status,
        'user_name': session.user.get_full_name() or session.user.username,
    })


@csrf_exempt
@require_http_methods(["POST"])
def bot_register_manager(request):
    try:
        data = json.loads(request.body)
        telegram_username = data.get('telegram_username', '').lower().strip().replace('@', '')
        chat_id = data.get('chat_id')
        secret = data.get('secret')
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)
    
    bot_secret = getattr(settings, 'TELEGRAM_BOT_SECRET', None)
    if not bot_secret or secret != bot_secret:
        return JsonResponse({'error': 'Unauthorized'}, status=403)
    
    try:
        manager = Manager.objects.get(telegram_username__iexact=telegram_username)
        manager.telegram_chat_id = chat_id
        manager.save()
        return JsonResponse({
            'success': True,
            'is_owner': manager.is_owner,
            'display_name': manager.display_name,
        })
    except Manager.DoesNotExist:
        return JsonResponse({'error': 'Manager not found'}, status=404)


@csrf_exempt
@require_http_methods(["POST"])
def bot_add_manager(request):
    try:
        data = json.loads(request.body)
        owner_chat_id = data.get('owner_chat_id')
        new_username = data.get('new_username', '').lower().strip().replace('@', '')
        display_name = data.get('display_name', '').strip()
        secret = data.get('secret')
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)
    
    bot_secret = getattr(settings, 'TELEGRAM_BOT_SECRET', None)
    if not bot_secret or secret != bot_secret:
        return JsonResponse({'error': 'Unauthorized'}, status=403)
    
    try:
        owner = Manager.objects.get(telegram_chat_id=owner_chat_id, is_owner=True, is_active=True)
    except Manager.DoesNotExist:
        return JsonResponse({'error': 'Not authorized'}, status=403)
    
    if not new_username or not display_name:
        return JsonResponse({'error': 'Username and display_name required'}, status=400)
    
    if Manager.objects.filter(telegram_username__iexact=new_username).exists():
        return JsonResponse({'error': 'Manager already exists'}, status=400)
    
    Manager.objects.create(
        telegram_username=new_username,
        display_name=display_name,
        is_owner=False,
        is_active=True,
    )
    
    return JsonResponse({'success': True})


@csrf_exempt
@require_http_methods(["POST"])
def bot_list_managers(request):
    try:
        data = json.loads(request.body)
        secret = data.get('secret')
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)
    
    bot_secret = getattr(settings, 'TELEGRAM_BOT_SECRET', None)
    if not bot_secret or secret != bot_secret:
        return JsonResponse({'error': 'Unauthorized'}, status=403)
    
    managers = Manager.objects.filter(is_active=True)
    
    return JsonResponse({
        'managers': [
            {
                'id': m.id,
                'username': m.telegram_username,
                'display_name': m.display_name,
                'is_owner': m.is_owner,
                'is_registered': m.telegram_chat_id is not None,
            }
            for m in managers
        ]
    })


@csrf_exempt
@require_http_methods(["POST"])
def telegram_webhook(request):
    """Telegram webhook для приёма сообщений от бота"""
    token = get_telegram_bot_token()
    if not token:
        return JsonResponse({'error': 'Bot token not configured'}, status=500)
    
    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)
    
    # Обработка callback_query (нажатие на кнопки)
    if 'callback_query' in data:
        callback = data['callback_query']
        callback_data = callback.get('data', '')
        chat_id = callback['message']['chat']['id']
        
        if callback_data.startswith('accept_session:'):
            session_id = callback_data.split(':')[1]
            # Перенаправляем в API
            from django.urls import reverse
            import requests
            api_url = settings.SITE_URL + reverse('support:bot_accept_session')
            requests.post(api_url, json={
                'session_id': session_id,
                'manager_chat_id': chat_id,
                'secret': settings.TELEGRAM_BOT_SECRET
            })
            send_telegram_message(chat_id, "✅ Вы приняли запрос! Перейдите в чат с пользователем.")
        return JsonResponse({'ok': True})
    
    return JsonResponse({'ok': True})
