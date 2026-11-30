import io
from PIL import Image as PILImage
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse, HttpResponse
from django.db.models import Q, Count, Max
from django.conf import settings
from django.core.files.uploadedfile import InMemoryUploadedFile
from django.utils import timezone
from django.urls import reverse
from .models import Chat, Message, MessageImage, ChatBlock, ChatComplaint, MessageReaction, ChatHidden
from users.models import UserProfile


MAX_IMAGE_DIMENSION = 1280
JPEG_QUALITY = 75
MAX_IMAGES_PER_MESSAGE = 3


def get_messages_with_profiles(chat):
    """
    Fetch messages with reactions and ensure all reaction users have profiles.
    Returns a list of messages (not queryset) with profiles guaranteed.
    """
    messages_qs = chat.messages.filter(is_deleted=False).select_related(
        'deal', 'deal__product', 'sender', 'reply_to', 'reply_to__sender'
    ).prefetch_related('reactions', 'reactions__user', 'reactions__user__profile', 'images')
    
    messages = list(messages_qs)
    
    # Collect all reaction user IDs
    reaction_user_ids = set()
    for msg in messages:
        for reaction in msg.reactions.all():
            reaction_user_ids.add(reaction.user_id)
    
    if reaction_user_ids:
        # Get existing profile user IDs
        existing_profile_user_ids = set(
            UserProfile.objects.filter(user_id__in=reaction_user_ids).values_list('user_id', flat=True)
        )
        # Create missing profiles
        missing_user_ids = reaction_user_ids - existing_profile_user_ids
        if missing_user_ids:
            UserProfile.objects.bulk_create([
                UserProfile(user_id=uid) for uid in missing_user_ids
            ], ignore_conflicts=True)
            # Refresh messages to get the new profiles
            messages = list(messages_qs)
    
    return messages


def compress_image(uploaded_file):
    """Сжимает изображение до MAX_IMAGE_DIMENSION px и JPEG_QUALITY."""
    img = PILImage.open(uploaded_file)
    if img.mode in ('RGBA', 'P'):
        img = img.convert('RGB')
    w, h = img.size
    if w > MAX_IMAGE_DIMENSION or h > MAX_IMAGE_DIMENSION:
        ratio = min(MAX_IMAGE_DIMENSION / w, MAX_IMAGE_DIMENSION / h)
        img = img.resize((int(w * ratio), int(h * ratio)), PILImage.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format='JPEG', quality=JPEG_QUALITY, optimize=True)
    buf.seek(0)
    return InMemoryUploadedFile(
        buf, 'ImageField', uploaded_file.name.rsplit('.', 1)[0] + '.jpg',
        'image/jpeg', buf.getbuffer().nbytes, None
    )


def _build_chat_data(chats, user):
    viewer_profile, _ = UserProfile.objects.get_or_create(user=user)
    chat_data = []
    for chat in chats:
        other_user = chat.get_other_user(user)
        last_message = chat.get_last_message()
        unread_count = chat.get_unread_count(user)
        other_profile = None
        if other_user:
            other_profile, _ = UserProfile.objects.get_or_create(user=other_user)

        is_typing = chat.is_other_typing(user)
        typing_name = ''
        if is_typing and other_user:
            typing_name = f'{other_user.first_name} {other_user.last_name}'.strip()
            if not typing_name:
                typing_name = other_user.email

        is_online = False
        last_seen_display = ''
        if other_profile and hasattr(other_profile, 'get_online_status_for_viewer'):
            is_online, last_seen_display = other_profile.get_online_status_for_viewer(viewer_profile)
        elif other_profile:
            if hasattr(other_profile, 'is_online'):
                is_online = other_profile.is_online()
            if hasattr(other_profile, 'get_last_seen_display'):
                last_seen_display = other_profile.get_last_seen_display()

        chat_data.append({
            'chat': chat,
            'other_user': other_user,
            'other_profile': other_profile,
            'last_message': last_message,
            'unread_count': unread_count,
            'is_typing': is_typing,
            'typing_name': typing_name,
            'is_online': is_online,
            'last_seen_display': last_seen_display,
        })
    return chat_data


@login_required
def chat_list(request):
    # Get IDs of hidden chats for this user
    hidden_chat_ids = ChatHidden.objects.filter(user=request.user).values_list('chat_id', flat=True)
    chats = Chat.objects.filter(participants=request.user).exclude(id__in=hidden_chat_ids).prefetch_related('participants', 'messages', 'messages__images')
    chat_data = _build_chat_data(chats, request.user)
    context = {'chat_data': chat_data}
    if request.headers.get('HX-Request'):
        return render(request, 'chats/chat_list_content.html', context)
    return render(request, 'chats/chat_list.html', context)


@login_required
def chat_list_partial(request):
    # Get IDs of hidden chats for this user
    hidden_chat_ids = ChatHidden.objects.filter(user=request.user).values_list('chat_id', flat=True)
    chats = Chat.objects.filter(participants=request.user).exclude(id__in=hidden_chat_ids).prefetch_related('participants', 'messages', 'messages__images')
    chat_data = _build_chat_data(chats, request.user)
    return render(request, 'chats/partials/chat_list_items.html', {'chat_data': chat_data})


@login_required
def chat_detail(request, chat_id):
    chat = get_object_or_404(Chat, id=chat_id, participants=request.user)

    # If user had hidden (deleted) this chat, restore it when they open it again
    ChatHidden.objects.filter(chat=chat, user=request.user).delete()

    other_user = chat.get_other_user(request.user)
    other_profile = None
    if other_user:
        other_profile, _ = UserProfile.objects.get_or_create(user=other_user)
    viewer_profile, _ = UserProfile.objects.get_or_create(user=request.user)

    chat.messages.filter(is_read=False, is_deleted=False).exclude(sender=request.user).update(is_read=True)

    messages = get_messages_with_profiles(chat)

    pinned_messages = chat.messages.filter(is_pinned=True, is_deleted=False).select_related('sender').order_by('-created_at')[:5]

    is_blocked = ChatBlock.objects.filter(chat=chat, blocker=request.user).exists()
    is_blocked_by_other = ChatBlock.objects.filter(chat=chat, blocked_user=request.user).exists()
    has_complaint = ChatComplaint.objects.filter(chat=chat, author=request.user).exists()

    is_online = False
    last_seen_display = ''
    if other_profile and hasattr(other_profile, 'get_online_status_for_viewer'):
        is_online, last_seen_display = other_profile.get_online_status_for_viewer(viewer_profile)
    elif other_profile:
        if hasattr(other_profile, 'is_online'):
            is_online = other_profile.is_online()
        if hasattr(other_profile, 'get_last_seen_display'):
            last_seen_display = other_profile.get_last_seen_display()

    context = {
        'chat': chat,
        'other_user': other_user,
        'other_profile': other_profile,
        'messages': reversed(messages),
        'is_blocked': is_blocked,
        'is_blocked_by_other': is_blocked_by_other,
        'has_complaint': has_complaint,
        'is_online': is_online,
        'last_seen_display': last_seen_display,
        'pinned_messages': pinned_messages,
    }

    if request.headers.get('HX-Request'):
        return render(request, 'chats/chat_detail_content.html', context)
    return render(request, 'chats/chat_detail.html', context)


@login_required
def send_message(request, chat_id):
    if request.method == 'POST':
        chat = get_object_or_404(Chat, id=chat_id, participants=request.user)

        other_user = chat.get_other_user(request.user)
        if ChatBlock.objects.filter(chat=chat, blocker=other_user, blocked_user=request.user).exists():
            return HttpResponse('<div class="text-center text-red-400 text-sm py-2">Вы не можете отправить сообщение.</div>')
        if ChatBlock.objects.filter(chat=chat, blocker=request.user).exists():
            return HttpResponse('<div class="text-center text-red-400 text-sm py-2">Разблокируйте пользователя чтобы отправить сообщение.</div>')

        text = request.POST.get('message', '').strip()
        reply_to_id = request.POST.get('reply_to', '').strip()
        images = request.FILES.getlist('images')

        if len(text) > 999:
            text = text[:999]

        if not text and not images:
            return HttpResponse(status=204)

        reply_to_msg = None
        if reply_to_id:
            try:
                reply_to_msg = Message.objects.get(id=int(reply_to_id), chat=chat)
            except (Message.DoesNotExist, ValueError):
                pass

        message = Message.objects.create(
            chat=chat,
            sender=request.user,
            text=text,
            reply_to=reply_to_msg
        )

        # Attach images (max 3), compress each
        for img_file in images[:MAX_IMAGES_PER_MESSAGE]:
            if img_file.content_type and img_file.content_type.startswith('image/'):
                try:
                    compressed = compress_image(img_file)
                    MessageImage.objects.create(message=message, image=compressed)
                except Exception:
                    pass  # Skip broken images silently

        chat.typing_user = None
        chat.typing_at = None
        chat.save()

        # Restore chat visibility for other user if they had hidden it
        # so they can see the new message
        if other_user:
            ChatHidden.objects.filter(chat=chat, user=other_user).delete()

        messages = get_messages_with_profiles(chat)

        context = {
            'messages': reversed(messages),
            'current_user': request.user,
        }
        return render(request, 'chats/partials/message_list.html', context)

    return JsonResponse({'error': 'Invalid request'}, status=400)


@login_required
def get_messages(request, chat_id):
    chat = get_object_or_404(Chat, id=chat_id, participants=request.user)
    
    # If user had hidden this chat, restore it when they access messages
    ChatHidden.objects.filter(chat=chat, user=request.user).delete()
    
    messages = get_messages_with_profiles(chat)

    chat.messages.filter(is_read=False, is_deleted=False).exclude(sender=request.user).update(is_read=True)

    context = {
        'messages': reversed(messages),
        'current_user': request.user,
    }
    return render(request, 'chats/partials/message_list.html', context)


@login_required
def set_typing(request, chat_id):
    if request.method == 'POST':
        chat = get_object_or_404(Chat, id=chat_id, participants=request.user)
        chat.typing_user = request.user
        chat.typing_at = timezone.now()
        chat.save(update_fields=['typing_user', 'typing_at'])
        return HttpResponse(status=204)
    return HttpResponse(status=400)


@login_required
def check_typing(request, chat_id):
    chat = get_object_or_404(Chat, id=chat_id, participants=request.user)
    url = reverse('chats:check_typing', args=[chat_id])

    other_user = chat.get_other_user(request.user)
    other_profile, _ = UserProfile.objects.get_or_create(user=other_user)
    viewer_profile, _ = UserProfile.objects.get_or_create(user=request.user)
    is_online, last_seen_display = other_profile.get_online_status_for_viewer(viewer_profile)

    if chat.is_other_typing(request.user):
        name = f'{other_user.first_name} {other_user.last_name}'.strip()
        if not name:
            name = other_user.email
        return HttpResponse(
            f'<div id="user-status" hx-get="{url}" hx-trigger="every 2s" hx-swap="outerHTML">'
            f'<span class="text-xs text-[#D2C4B3] italic">{name} печатает...</span>'
            f'</div>'
        )

    if is_online:
        status_html = '<span class="text-xs text-green-500 font-medium">В сети</span>'
    elif last_seen_display:
        from django.utils.html import escape
        status_html = f'<span class="text-xs text-gray-500">{escape(last_seen_display)}</span>'
    else:
        status_html = ''

    return HttpResponse(
        f'<div id="user-status" hx-get="{url}" hx-trigger="every 2s" hx-swap="outerHTML">'
        f'{status_html}'
        f'</div>'
    )


@login_required
def unread_count(request):
    chats = Chat.objects.filter(participants=request.user)
    total_unread = sum(chat.get_unread_count(request.user) for chat in chats)
    return JsonResponse({'unread_count': total_unread})


@login_required
def unread_badge(request):
    chats = Chat.objects.filter(participants=request.user)
    total_unread = sum(chat.get_unread_count(request.user) for chat in chats)
    url = reverse('chats:unread_badge')

    if total_unread > 0:
        count_display = total_unread if total_unread <= 99 else '99+'
        return HttpResponse(
            f'<span id="chat-badge"'
            f' hx-get="{url}" hx-trigger="every 5s" hx-swap="outerHTML"'
            f' class="absolute -top-1 -right-1 bg-[#D2C4B3] text-black text-[10px] font-bold rounded-full min-w-4 h-4 px-1 flex items-center justify-center">'
            f'{count_display}</span>'
        )
    return HttpResponse(
        f'<span id="chat-badge"'
        f' hx-get="{url}" hx-trigger="every 5s" hx-swap="outerHTML"'
        f' class="hidden"></span>'
    )


@login_required
def toggle_block(request, chat_id):
    if request.method == 'POST':
        chat = get_object_or_404(Chat, id=chat_id, participants=request.user)
        other_user = chat.get_other_user(request.user)
        existing_block = ChatBlock.objects.filter(chat=chat, blocker=request.user).first()
        if existing_block:
            existing_block.delete()
            return JsonResponse({'status': 'unblocked'})
        else:
            ChatBlock.objects.create(chat=chat, blocker=request.user, blocked_user=other_user)
            return JsonResponse({'status': 'blocked'})
    return HttpResponse(status=400)


@login_required
def report_chat(request, chat_id):
    if request.method == 'POST':
        chat = get_object_or_404(Chat, id=chat_id, participants=request.user)
        other_user = chat.get_other_user(request.user)
        reason = request.POST.get('reason', '').strip()

        if not reason:
            return JsonResponse({'error': 'Укажите причину жалобы.'}, status=400)
        if len(reason) > 2000:
            return JsonResponse({'error': 'Текст жалобы слишком длинный (макс. 2000 символов).'}, status=400)

        existing = ChatComplaint.objects.filter(chat=chat, author=request.user).exists()
        if existing:
            return JsonResponse({'error': 'Вы уже отправили жалобу на рассмотрение.'}, status=400)

        ChatComplaint.objects.create(
            chat=chat, author=request.user,
            reported_user=other_user, reason=reason
        )
        return JsonResponse({'status': 'ok'})
    return JsonResponse({'error': 'Invalid request'}, status=400)


@login_required
def edit_message(request, chat_id, message_id):
    if request.method == 'POST':
        chat = get_object_or_404(Chat, id=chat_id, participants=request.user)
        message = get_object_or_404(Message, id=message_id, chat=chat, sender=request.user, is_system=False, is_deleted=False)
        new_text = request.POST.get('text', '').strip()
        if not new_text:
            return JsonResponse({'error': 'Текст не может быть пустым.'}, status=400)
        if len(new_text) > 999:
            new_text = new_text[:999]
        message.text = new_text
        message.is_edited = True
        message.save(update_fields=['text', 'is_edited'])
        return JsonResponse({'status': 'ok', 'text': message.text, 'is_edited': True})
    return HttpResponse(status=400)


@login_required
def toggle_pin_message(request, chat_id, message_id):
    """Закрепить / открепить сообщение. Создаёт системное сообщение при закреплении."""
    if request.method == 'POST':
        chat = get_object_or_404(Chat, id=chat_id, participants=request.user)
        message = get_object_or_404(Message, id=message_id, chat=chat, is_deleted=False)
        was_pinned = message.is_pinned
        message.is_pinned = not was_pinned
        message.save(update_fields=['is_pinned'])

        # Системное сообщение о закреплении/откреплении
        user = request.user
        name = f'{user.first_name} {user.last_name}'.strip() or user.email
        if message.is_pinned:
            sys_text = f'{name} закрепил(а) сообщение'
        else:
            sys_text = f'{name} открепил(а) сообщение'
        Message.objects.create(
            chat=chat, sender=user, text=sys_text, is_system=True
        )

        return JsonResponse({'status': 'ok', 'is_pinned': message.is_pinned})
    return HttpResponse(status=400)


@login_required
def unpin_message(request, chat_id, message_id):
    """Открепление сообщения (через крестик на баннере). Доступно обоим участникам."""
    if request.method == 'POST':
        chat = get_object_or_404(Chat, id=chat_id, participants=request.user)
        message = get_object_or_404(Message, id=message_id, chat=chat, is_pinned=True, is_deleted=False)
        message.is_pinned = False
        message.save(update_fields=['is_pinned'])

        user = request.user
        name = f'{user.first_name} {user.last_name}'.strip() or user.email
        Message.objects.create(
            chat=chat, sender=user,
            text=f'{name} открепил(а) сообщение',
            is_system=True
        )
        return JsonResponse({'status': 'ok'})
    return HttpResponse(status=400)


@login_required
def toggle_reaction(request, chat_id, message_id):
    if request.method == 'POST':
        chat = get_object_or_404(Chat, id=chat_id, participants=request.user)
        message = get_object_or_404(Message, id=message_id, chat=chat, is_deleted=False)
        emoji = request.POST.get('emoji', '').strip()
        if not emoji:
            return JsonResponse({'error': 'Emoji not provided.'}, status=400)
        
        # Check if user already has the same reaction
        existing_same = MessageReaction.objects.filter(message=message, user=request.user, emoji=emoji).first()
        if existing_same:
            existing_same.delete()
        else:
            # Remove any other reaction from this user on this message
            MessageReaction.objects.filter(message=message, user=request.user).delete()
            # Add the new reaction
            MessageReaction.objects.create(message=message, user=request.user, emoji=emoji)
        
        # Fetch all reactions with user data
        reactions = {}
        reaction_users = {}
        
        # Get all reactions with user data
        all_reactions = message.reactions.select_related('user').prefetch_related('user__profile').all()
        
        for r in all_reactions:
            if r.emoji not in reactions:
                reactions[r.emoji] = 0
                reaction_users[r.emoji] = []
            reactions[r.emoji] += 1
            
            # Get or create profile
            profile, _ = UserProfile.objects.get_or_create(user=r.user)
            
            # Get avatar URL
            avatar_url = profile.avatar.url if profile.avatar else ''
            
            # Get initials
            initials = ''
            if r.user.first_name and r.user.last_name:
                initials = f"{r.user.first_name[0].upper()}{r.user.last_name[0].upper()}"
            elif r.user.email:
                initials = r.user.email[0].upper()
            else:
                initials = r.user.username[0].upper() if r.user.username else '?'
            
            reaction_users[r.emoji].append({
                'avatar': avatar_url,
                'initials': initials,
                'user_id': r.user.id,
            })
        
        return JsonResponse({
            'status': 'ok',
            'reactions': reactions,
            'reaction_users': reaction_users
        })
    return HttpResponse(status=400)


@login_required
def delete_message(request, chat_id, message_id):
    """Мягкое удаление сообщения (is_deleted=True). Остаётся в админке."""
    if request.method == 'POST':
        chat = get_object_or_404(Chat, id=chat_id, participants=request.user)
        message = get_object_or_404(Message, id=message_id, chat=chat, sender=request.user, is_system=False, is_deleted=False)
        message.is_deleted = True
        message.save(update_fields=['is_deleted'])
        return JsonResponse({'status': 'ok'})
    return HttpResponse(status=400)


@login_required
def get_pinned_messages(request, chat_id):
    chat = get_object_or_404(Chat, id=chat_id, participants=request.user)
    pinned = chat.messages.filter(is_pinned=True, is_deleted=False).select_related('sender').order_by('-created_at')[:5]
    html = ''
    for msg in pinned:
        sender_name = msg.sender.first_name or msg.sender.email
        text_preview = msg.text[:80] + ('...' if len(msg.text) > 80 else '')
        html += (
            f'<div class="flex items-center gap-2 py-1.5 px-2 cursor-pointer hover:bg-white/5 rounded transition-colors group/pin" data-pinned-msg-id="{msg.id}">'
            f'<div class="min-w-0 flex-1" onclick="scrollToMessage({msg.id})">'
            f'<span class="text-[#D2C4B3] text-[10px] font-semibold">{sender_name}</span>'
            f'<p class="text-[11px] text-gray-400 truncate">{text_preview}</p>'
            f'</div>'
            f'<button type="button" onclick="unpinMessage({msg.id})" class="opacity-0 group-hover/pin:opacity-100 p-1 rounded text-gray-500 hover:text-white hover:bg-white/10 transition-all flex-shrink-0" title="Открепить">'
            f'<svg class="w-3 h-3" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"/></svg>'
            f'</button>'
            f'</div>'
        )
    if not html:
        html = '__EMPTY__'
    return HttpResponse(html)


@login_required
def start_chat_from_deal(request, deal_id):
    """Начать чат с другим участником сделки"""
    from users.models import Deal
    
    deal = get_object_or_404(Deal, id=deal_id)
    
    # Проверяем, что пользователь участвует в сделке
    if request.user not in [deal.initiator, deal.owner]:
        return redirect('users:deal_detail', deal_id=deal.id)
    
    # Находим собеседника (другого участника сделки)
    if deal.initiator == request.user:
        other_user = deal.owner
    else:
        other_user = deal.initiator
    
    # Ищем существующий чат между этими пользователями
    existing_chat = Chat.objects.filter(participants=request.user).filter(participants=other_user).first()
    
    if existing_chat:
        return redirect('chats:chat_detail', chat_id=existing_chat.id)
    
    # Создаем новый чат
    new_chat = Chat.objects.create()
    new_chat.participants.add(request.user, other_user)
    
    return redirect('chats:chat_detail', chat_id=new_chat.id)


@login_required
def start_chat_with_owner(request, product_slug):
    """Начать чат с владельцем товара (для обратной совместимости)"""
    from main.models import Product
    from users.models import Deal
    from django.db.models import Q
    
    product = get_object_or_404(Product, slug=product_slug)
    
    # Ищем активную сделку по этому товару, где участвует текущий пользователь
    deal = Deal.objects.filter(
        product=product,
        status=Deal.DealStatus.ACTIVE
    ).filter(
        Q(initiator=request.user) | Q(owner=request.user)
    ).first()
    
    if deal:
        # Если есть активная сделка, используем её
        return start_chat_from_deal(request, deal.id)
    
    # Если нет активной сделки, просто создаем чат с владельцем
    owner = product.owner
    
    if not owner:
        return redirect('main:product_detail', slug=product_slug)
    
    # Если пользователь - владелец товара
    if owner == request.user:
        return redirect('main:product_detail', slug=product_slug)
    
    # Ищем существующий чат
    existing_chat = Chat.objects.filter(participants=request.user).filter(participants=owner).first()
    
    if existing_chat:
        return redirect('chats:chat_detail', chat_id=existing_chat.id)
    
    # Создаем новый чат
    new_chat = Chat.objects.create()
    new_chat.participants.add(request.user, owner)
    
    return redirect('chats:chat_detail', chat_id=new_chat.id)


@login_required
def delete_chat(request, chat_id):
    """Скрыть чат для текущего пользователя (удаление только для себя)"""
    if request.method == 'POST':
        from .models import ChatHidden
        chat = get_object_or_404(Chat, id=chat_id, participants=request.user)
        ChatHidden.objects.get_or_create(chat=chat, user=request.user)
        return JsonResponse({'status': 'ok'})
    return HttpResponse(status=400)