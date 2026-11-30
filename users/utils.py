from django.core.mail import send_mail
from django.conf import settings


def send_verification_email(email, code):
    html_message = (
        '<div style="font-family: -apple-system, BlinkMacSystemFont, \'Segoe UI\', sans-serif; '
        'max-width: 480px; margin: 0 auto; padding: 32px; background: #0C0C0C; color: white; '
        'border: 1px dashed #333;">'

        # Icon
        '<div style="text-align: center; margin-bottom: 24px;">'
        '<div style="width: 64px; height: 64px; border-radius: 50%; border: 1px dashed #333; '
        'display: inline-flex; align-items: center; justify-content: center;">'
        '<span style="font-size: 28px; color: #D2C4B3;">&#9993;</span>'
        '</div></div>'

        # Title
        '<h2 style="text-align: center; font-size: 22px; font-weight: 700; '
        'letter-spacing: 2px; margin: 0 0 8px 0; color: white;">ПОДТВЕРЖДЕНИЕ ПОЧТЫ</h2>'

        # Subtitle
        '<p style="text-align: center; color: #999; font-size: 14px; margin: 0 0 28px 0;">'
        'Ваш код подтверждения для Swaply</p>'

        # Code block
        f'<div style="background: #1A1A1A; border: 1px solid #262626; padding: 20px; '
        f'text-align: center; font-size: 32px; letter-spacing: 8px; color: #D2C4B3; '
        f'font-family: \'Courier New\', monospace; font-weight: 700; margin-bottom: 28px;">'
        f'{code}</div>'

        # Timer notice
        '<div style="text-align: center; margin-bottom: 24px;">'
        '<div style="display: inline-block; background: #1A1A1A; border: 1px solid #262626; '
        'padding: 8px 16px; border-radius: 4px;">'
        '<span style="color: #D2C4B3; font-size: 12px; font-weight: 600; '
        'letter-spacing: 1px; text-transform: uppercase;">'
        '&#9201; Код действителен 10 минут</span>'
        '</div></div>'

        # Divider
        '<div style="border-top: 1px dashed #333; margin: 24px 0;"></div>'

        # Footer
        '<p style="text-align: center; color: #666; font-size: 12px; margin: 0;">'
        'Если вы не запрашивали этот код — просто проигнорируйте это письмо.</p>'

        '</div>'
    )

    send_mail(
        subject='Swaply — Код подтверждения',
        message=f'Ваш код подтверждения Swaply: {code}\n\nКод действителен 10 минут.\nЕсли вы не запрашивали этот код, просто проигнорируйте это письмо.',
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[email],
        html_message=html_message,
        fail_silently=False,
    )
