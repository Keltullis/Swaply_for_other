from .models import Notification


def create_notification(user, title, message, notification_type='info', link=''):
    return Notification.objects.create(
        user=user,
        title=title,
        message=message,
        notification_type=notification_type,
        link=link,
    )


def create_trade_offer_received_notification(recipient, initiator_name, deal_code, deal_url):
    return create_notification(
        user=recipient,
        title='Новая заявка на обмен',
        message=f'Вам пришла заявка на обмен от {initiator_name}. Номер сделки: {deal_code}',
        notification_type='trade_offer',
        link=deal_url,
    )


def create_trade_offer_sent_notification(recipient, owner_name, deal_code, deal_url):
    return create_notification(
        user=recipient,
        title='Заявка отправлена',
        message=f'Вы успешно отправили заявку на обмен {owner_name}. Номер сделки: {deal_code}',
        notification_type='trade_offer',
        link=deal_url,
    )


def create_profile_updated_notification(user, changed_fields):
    if not changed_fields:
        return None

    fields_str = ', '.join(changed_fields)
    return create_notification(
        user=user,
        title='Профиль обновлён',
        message=f'Были успешно изменены: {fields_str}',
        notification_type='system',
        link='',
    )
