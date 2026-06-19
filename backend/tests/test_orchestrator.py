from datetime import UTC, datetime
from uuid import uuid4

import core.orchestrator as orchestrator
from models.schemas import ConversationState, InboundMessage, Intent, Platform, Urgency


async def test_orchestrator_persists_messages_and_returns_reply(monkeypatch) -> None:
    seller_id = uuid4()
    conversation_id = uuid4()
    calls = []

    async def fake_get_seller_by_id(_seller_id):
        return {"id": seller_id, "is_active": True, "payment_mode": "manual"}

    async def fake_get_or_create_conversation(**kwargs):
        calls.append(("conversation", kwargs))
        return {
            "id": conversation_id,
            "state": "IDLE",
            "platform": "whatsapp",
            "platform_migrated": False,
        }

    async def fake_append_message(*args):
        calls.append(("message", args))

    async def fake_update_conversation_after_reply(**kwargs):
        calls.append(("update", kwargs))

    async def fake_sync_lead_stage(**kwargs):
        pass

    async def fake_llm(text, state, catalog_products, seller_name):
        from core.llm import LLMResult
        return LLMResult(intent=Intent.GREETING, urgency=Urgency.LOW, reply="Hi! Welcome! How can I help you?", extracted_product=None, extracted_price=None)

    monkeypatch.setattr(orchestrator, "get_seller_by_id", fake_get_seller_by_id)
    monkeypatch.setattr(orchestrator, "get_or_create_conversation", fake_get_or_create_conversation)
    monkeypatch.setattr(orchestrator, "append_message", fake_append_message)
    monkeypatch.setattr(orchestrator, "update_conversation_after_reply", fake_update_conversation_after_reply)
    monkeypatch.setattr(orchestrator, "sync_lead_stage", fake_sync_lead_stage)
    async def fake_find_catalog_matches(*a, **kw):
        return []

    monkeypatch.setattr(orchestrator, "find_catalog_matches", fake_find_catalog_matches)
    monkeypatch.setattr(orchestrator, "keyword_prefilter", lambda _: None)
    monkeypatch.setattr(orchestrator, "llm_classify_and_reply", fake_llm)

    reply = await orchestrator.handle_inbound_message(
        InboundMessage(
            seller_id=seller_id,
            platform=Platform.WHATSAPP,
            customer_id="919999999999",
            text="hi",
            timestamp=datetime.now(UTC),
        )
    )

    assert reply is not None
    assert reply.next_state == ConversationState.GREETING
    assert reply.customer_id == "919999999999"
    assert calls[0][0] == "conversation"
    assert calls[1] == ("message", (conversation_id, seller_id, "user", "hi", None))
    assert calls[2][0] == "message"
    assert calls[3][0] == "update"


async def test_orchestrator_is_silent_during_takeover(monkeypatch) -> None:
    seller_id = uuid4()
    conversation_id = uuid4()
    messages = []

    async def fake_get_seller_by_id(_seller_id):
        return {"id": seller_id, "is_active": True, "payment_mode": "manual"}

    async def fake_get_or_create_conversation(**kwargs):
        return {"id": conversation_id, "state": "ESCALATED", "ai_paused": True}

    async def fake_append_message(*args):
        messages.append(args)

    async def fake_sync_lead_stage(**kwargs):
        pass

    monkeypatch.setattr(orchestrator, "get_seller_by_id", fake_get_seller_by_id)
    monkeypatch.setattr(orchestrator, "get_or_create_conversation", fake_get_or_create_conversation)
    monkeypatch.setattr(orchestrator, "append_message", fake_append_message)
    monkeypatch.setattr(orchestrator, "sync_lead_stage", fake_sync_lead_stage)

    reply = await orchestrator.handle_inbound_message(
        InboundMessage(
            seller_id=seller_id,
            platform=Platform.INSTAGRAM,
            customer_id="1784",
            text="hello?",
            timestamp=datetime.now(UTC),
        )
    )

    assert reply is None
    assert messages == [(conversation_id, seller_id, "user", "hello?", None)]


async def test_orchestrator_passes_catalog_to_llm(monkeypatch) -> None:
    seller_id = uuid4()
    conversation_id = uuid4()
    llm_args = {}

    async def fake_get_seller_by_id(_seller_id):
        return {"id": seller_id, "is_active": True, "payment_mode": "manual"}

    async def fake_get_or_create_conversation(**kwargs):
        return {
            "id": conversation_id,
            "state": "GREETING",
            "platform": "whatsapp",
            "platform_migrated": False,
        }

    async def fake_append_message(*args):
        return None

    async def fake_update_conversation_after_reply(**kwargs):
        return None

    async def fake_find_catalog_matches(query_text, seller_id, top_k=3):
        return [{"name": "Blue Kurta", "price": 1200}]

    async def fake_sync_lead_stage(**kwargs):
        pass

    async def fake_llm(text, state, catalog_products, seller_name):
        llm_args["text"] = text
        llm_args["catalog_products"] = catalog_products
        from core.llm import LLMResult
        return LLMResult(intent=Intent.BROWSE_CATALOG, urgency=Urgency.LOW, reply="We have Blue Kurta at ₹1,200!", extracted_product="Blue Kurta", extracted_price=None)

    monkeypatch.setattr(orchestrator, "get_seller_by_id", fake_get_seller_by_id)
    monkeypatch.setattr(orchestrator, "get_or_create_conversation", fake_get_or_create_conversation)
    monkeypatch.setattr(orchestrator, "append_message", fake_append_message)
    monkeypatch.setattr(orchestrator, "update_conversation_after_reply", fake_update_conversation_after_reply)
    monkeypatch.setattr(orchestrator, "find_catalog_matches", fake_find_catalog_matches)
    monkeypatch.setattr(orchestrator, "sync_lead_stage", fake_sync_lead_stage)
    monkeypatch.setattr(orchestrator, "keyword_prefilter", lambda _: None)
    monkeypatch.setattr(orchestrator, "llm_classify_and_reply", fake_llm)

    reply = await orchestrator.handle_inbound_message(
        InboundMessage(
            seller_id=seller_id,
            platform=Platform.WHATSAPP,
            customer_id="919999999999",
            text="blue kurta",
            timestamp=datetime.now(UTC),
        )
    )

    assert reply is not None
    assert reply.next_state == ConversationState.BROWSING
    assert "Blue Kurta" in reply.text
    assert llm_args["catalog_products"] == [{"name": "Blue Kurta", "price": 1200}]
