import hashlib
import hmac
from uuid import uuid4

from fastapi.testclient import TestClient

from config import settings
from main import create_app
from models.schemas import ConversationState, OutboundMessage, Platform
import routers.instagram as instagram_router
import routers.whatsapp as whatsapp_router


def _signature(payload: bytes, secret: str) -> str:
    return "sha256=" + hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()


def test_whatsapp_webhook_verification(monkeypatch) -> None:
    monkeypatch.setattr(settings, "whatsapp_verify_token", "verify-me")
    client = TestClient(create_app())

    response = client.get(
        "/webhook/whatsapp",
        params={"hub.verify_token": "verify-me", "hub.challenge": "123"},
    )

    assert response.status_code == 200
    assert response.text == "123"


def test_instagram_webhook_verification(monkeypatch) -> None:
    monkeypatch.setattr(settings, "instagram_verify_token", "verify-ig")
    client = TestClient(create_app())

    response = client.get(
        "/webhook/instagram",
        params={"hub.verify_token": "verify-ig", "hub.challenge": "456"},
    )

    assert response.status_code == 200
    assert response.text == "456"


def test_whatsapp_webhook_verification_fails_closed_when_token_unset(monkeypatch) -> None:
    monkeypatch.setattr(settings, "whatsapp_verify_token", None)
    client = TestClient(create_app())

    response = client.get("/webhook/whatsapp", params={"hub.challenge": "123"})

    assert response.status_code == 403


def test_whatsapp_post_rejects_invalid_signature(monkeypatch) -> None:
    monkeypatch.setattr(settings, "whatsapp_app_secret", "wa-secret")
    client = TestClient(create_app())

    response = client.post(
        "/webhook/whatsapp",
        content=b"{}",
        headers={"X-Hub-Signature-256": "sha256=bad"},
    )

    assert response.status_code == 401


def test_instagram_post_ignores_non_message_event(monkeypatch) -> None:
    monkeypatch.setattr(settings, "instagram_app_secret", "ig-secret")
    payload = b'{"entry":[{"messaging":[{"read":{"mid":"1"}}]}]}'
    client = TestClient(create_app())

    response = client.post(
        "/webhook/instagram",
        content=payload,
        headers={"X-Hub-Signature-256": _signature(payload, "ig-secret")},
    )

    assert response.status_code == 200
    assert response.json() == {"status": "ignored"}


def test_whatsapp_post_ignores_malformed_signed_message(monkeypatch) -> None:
    monkeypatch.setattr(settings, "whatsapp_app_secret", "wa-secret")
    payload = b'{"entry":[{"changes":[{"value":{"metadata":{},"messages":[{"from":"919999999999","timestamp":"bad"}]}}]}]}'
    client = TestClient(create_app())

    response = client.post(
        "/webhook/whatsapp",
        content=payload,
        headers={"X-Hub-Signature-256": _signature(payload, "wa-secret")},
    )

    assert response.status_code == 200
    assert response.json() == {"status": "ignored"}


def test_whatsapp_post_normalizes_message_and_delegates(monkeypatch) -> None:
    seller_id = uuid4()
    seen = {}

    async def fake_get_seller_by_wa_phone_number_id(phone_number_id):
        seen["phone_number_id"] = phone_number_id
        return {"id": seller_id, "is_active": True, "wa_phone_number_id": phone_number_id}

    async def fake_handle_inbound_message(msg):
        seen["msg"] = msg
        return OutboundMessage(
            platform=Platform.WHATSAPP,
            customer_id=msg.customer_id,
            text="hi back",
            next_state=ConversationState.GREETING,
        )

    async def fake_send_message(platform, customer_id, text, seller):
        seen["sent"] = (platform, customer_id, text, seller["id"])
        return True

    monkeypatch.setattr(settings, "whatsapp_app_secret", "wa-secret")
    monkeypatch.setattr(whatsapp_router, "get_seller_by_wa_phone_number_id", fake_get_seller_by_wa_phone_number_id)
    monkeypatch.setattr(whatsapp_router, "handle_inbound_message", fake_handle_inbound_message)
    monkeypatch.setattr(whatsapp_router, "send_message", fake_send_message)

    payload = b'{"entry":[{"changes":[{"value":{"metadata":{"phone_number_id":"123"},"messages":[{"from":"919999999999","timestamp":"1710000000","text":{"body":"hi"}}]}}]}]}'
    client = TestClient(create_app())

    response = client.post(
        "/webhook/whatsapp",
        content=payload,
        headers={"X-Hub-Signature-256": _signature(payload, "wa-secret")},
    )

    assert response.status_code == 200
    assert response.json() == {"status": "accepted"}
    assert seen["phone_number_id"] == "123"
    assert seen["msg"].platform == Platform.WHATSAPP
    assert seen["msg"].customer_id == "919999999999"
    assert seen["sent"] == (Platform.WHATSAPP, "919999999999", "hi back", seller_id)


def test_instagram_post_normalizes_message_and_delegates(monkeypatch) -> None:
    seller_id = uuid4()
    seen = {}

    async def fake_get_seller_by_ig_business_account_id(account_id):
        seen["account_id"] = account_id
        return {"id": seller_id, "is_active": True, "ig_business_account_id": account_id}

    async def fake_handle_inbound_message(msg):
        seen["msg"] = msg
        return OutboundMessage(
            platform=Platform.INSTAGRAM,
            customer_id=msg.customer_id,
            text="ig back",
            next_state=ConversationState.GREETING,
        )

    async def fake_send_message(platform, customer_id, text, seller):
        seen["sent"] = (platform, customer_id, text, seller["id"])
        return True

    monkeypatch.setattr(settings, "instagram_app_secret", "ig-secret")
    monkeypatch.setattr(instagram_router, "get_seller_by_ig_business_account_id", fake_get_seller_by_ig_business_account_id)
    monkeypatch.setattr(instagram_router, "handle_inbound_message", fake_handle_inbound_message)
    monkeypatch.setattr(instagram_router, "send_message", fake_send_message)

    payload = b'{"entry":[{"messaging":[{"sender":{"id":"1784"},"recipient":{"id":"igbiz"},"timestamp":1710000000000,"message":{"text":"hi"}}]}]}'
    client = TestClient(create_app())

    response = client.post(
        "/webhook/instagram",
        content=payload,
        headers={"X-Hub-Signature-256": _signature(payload, "ig-secret")},
    )

    assert response.status_code == 200
    assert response.json() == {"status": "accepted"}
    assert seen["account_id"] == "igbiz"
    assert seen["msg"].platform == Platform.INSTAGRAM
    assert seen["msg"].customer_id == "1784"
    assert seen["sent"] == (Platform.INSTAGRAM, "1784", "ig back", seller_id)
