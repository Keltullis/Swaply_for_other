from django.urls import reverse
from notifications.utils import (
    create_trade_offer_received_notification,
    create_trade_offer_sent_notification,
)


def notify_on_deal_created(deal, chat):
    deal_url = reverse('users:deal_detail', kwargs={'deal_id': deal.pk})

    initiator_name = f"{deal.initiator.first_name} {deal.initiator.last_name}".strip()
    if not initiator_name:
        initiator_name = deal.initiator.username

    owner_name = f"{deal.owner.first_name} {deal.owner.last_name}".strip()
    if not owner_name:
        owner_name = deal.owner.username

    create_trade_offer_received_notification(
        recipient=deal.owner,
        initiator_name=initiator_name,
        deal_code=deal.deal_code,
        deal_url=deal_url,
    )

    create_trade_offer_sent_notification(
        recipient=deal.initiator,
        owner_name=owner_name,
        deal_code=deal.deal_code,
        deal_url=deal_url,
    )
