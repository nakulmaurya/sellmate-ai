from uuid import uuid4

import core.notifications as notifications
from models.schemas import ConversationState, Platform, Urgency


def test_should_notify_triggers_on_handed_off() -> None:
    assert notifications.should_notify(ConversationState.HANDED_OFF, Urgency.LOW)


def test_should_notify_triggers_on_escalated() -> None:
    assert notifications.should_notify(ConversationState.ESCALATED, Urgency.LOW)


def test_should_notify_triggers_on_high_urgency() -> None:
    assert notifications.should_notify(ConversationState.BROWSING, Urgency.HIGH)


def test_should_notify_skips_normal_states() -> None:
    assert not notifications.should_notify(ConversationState.GREETING, Urgency.LOW)
    assert not notifications.should_notify(ConversationState.BROWSING, Urgency.LOW)
    assert not notifications.should_notify(ConversationState.NEGOTIATING, Urgency.LOW)


async def test_maybe_fire_notification_swallows_failure(monkeypatch) -> None:
    seller = {"id": uuid4(), "n8n_webhook_url": "https://example.com/webhook"}
    conversation = {"id": uuid4()}

    async def fake_post(*args, **kwargs):
        raise Exception("network down")

    monkeypatch.setattr("httpx.AsyncClient.post", fake_post)

    result = await notifications.maybe_fire_notification(
        conversation=conversation,
        seller=seller,
        next_state=ConversationState.HANDED_OFF,
        urgency=Urgency.LOW,
        customer_id="919999999999",
        platform=Platform.WHATSAPP,
        last_message="hi",
        last_reply="hello",
    )

    assert result is False


async def test_maybe_fire_notification_skips_when_no_webhook(monkeypatch) -> None:
    seller = {"id": uuid4(), "n8n_webhook_url": None}
    conversation = {"id": uuid4()}

    result = await notifications.maybe_fire_notification(
        conversation=conversation,
        seller=seller,
        next_state=ConversationState.HANDED_OFF,
        urgency=Urgency.LOW,
        customer_id="919999999999",
        platform=Platform.WHATSAPP,
        last_message="hi",
        last_reply="hello",
    )

    assert result is False