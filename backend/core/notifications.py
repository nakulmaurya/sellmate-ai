import logging
from datetime import UTC, datetime
from uuid import UUID

import httpx

from models.schemas import ConversationState, NotificationPayload, Platform, Urgency

log = logging.getLogger(__name__)

_NOTIFY_STATES = {ConversationState.HANDED_OFF, ConversationState.ESCALATED}


def should_notify(next_state: ConversationState, urgency: Urgency) -> bool:
    return next_state in _NOTIFY_STATES or urgency == Urgency.HIGH


async def maybe_fire_notification(
    conversation: dict,
    seller: dict,
    next_state: ConversationState,
    urgency: Urgency,
    customer_id: str,
    platform: Platform,
    last_message: str,
    last_reply: str,
) -> bool:
    if not should_notify(next_state, urgency):
        return False

    webhook_url = seller.get("n8n_webhook_url")
    if not webhook_url:
        return False

    payload = NotificationPayload(
        event_type="HIGH_URGENCY" if urgency == Urgency.HIGH else next_state.value,
        conversation_id=_as_uuid(conversation["id"]),
        seller_id=_as_uuid(seller["id"]),
        customer_id=customer_id,
        platform=platform,
        current_state=next_state.value,
        urgency=urgency.value,
        last_message=last_message,
        last_reply=last_reply,
        metadata={
            "selected_product_name": conversation.get("selected_product_name"),
            "agreed_price": conversation.get("agreed_price"),
        },
        fired_at=datetime.now(UTC),
    )

    try:
        # ponytail: direct await keeps behavior observable; background queue can come later.
        async with httpx.AsyncClient(timeout=5) as client:
            response = await client.post(webhook_url, json=payload.model_dump(mode="json"))
        if not response.is_success:
            log.warning("notification_failed", extra={"status_code": response.status_code})
            return False
        return True
    except Exception:
        log.exception("notification_error")
        return False


def _as_uuid(value) -> UUID:
    return value if isinstance(value, UUID) else UUID(str(value))
