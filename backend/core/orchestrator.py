from models.schemas import ConversationState, InboundMessage, OutboundMessage, PaymentMode
from core.catalog import find_catalog_matches
from core.guardrail import enforce_floor_price
from core.intent import keyword_prefilter
from core.leads import sync_lead_stage
from core.llm import llm_classify_and_reply
from core.notifications import maybe_fire_notification
from core.platform_migration import build_whatsapp_migration_prompt, should_migrate_to_whatsapp
from core.state_machine import advance_state
from db.queries.conversations import (
    get_or_create_conversation,
    mark_platform_migration_prompted,
    update_conversation_after_reply,
)
from db.queries.messages import append_message
from db.queries.products import get_product_floor_price
from db.queries.sellers import get_seller_by_id


async def handle_inbound_message(msg: InboundMessage) -> OutboundMessage | None:
    seller = await get_seller_by_id(msg.seller_id)
    if not seller or not seller.get("is_active", True):
        return None

    conv = await get_or_create_conversation(
        seller_id=msg.seller_id,
        platform=msg.platform,
        customer_id=msg.customer_id,
        customer_phone=msg.customer_id if msg.platform.value == "whatsapp" else None,
        instagram_user_id=msg.customer_id if msg.platform.value == "instagram" else None,
    )
    await append_message(conv["id"], msg.seller_id, "user", msg.text, msg.media_url)

    if conv.get("ai_paused"):
        return None

    current_state = conv["state"]
    payment_mode = PaymentMode(seller.get("payment_mode", PaymentMode.MANUAL.value))

    classification = keyword_prefilter(msg.text)

    if not classification:
        catalog_products = []
        if current_state in ("IDLE", "GREETING", "BROWSING"):
            catalog_products = await find_catalog_matches(msg.text, msg.seller_id)
        llm_result = await llm_classify_and_reply(
            text=msg.text,
            state=current_state,
            catalog_products=catalog_products,
            seller_name=seller.get("name", "the seller"),
        )
        classification = llm_result
        reply_text = llm_result.reply
    else:
        reply_text = ""

    next_state = advance_state(ConversationState(current_state), classification, payment_mode)

    if should_migrate_to_whatsapp(conv, next_state):
        reply_text = build_whatsapp_migration_prompt(seller)
        await mark_platform_migration_prompted(conv["id"], msg.seller_id)

    if not reply_text:
        reply_text = _reply_for_state(next_state)

    floor_price = None
    if conv.get("selected_product_id"):
        floor_price = await get_product_floor_price(conv["selected_product_id"], msg.seller_id)

    safe_reply = enforce_floor_price(
        reply_text,
        floor_price,
        conv.get("selected_product_name") or "this item",
    )

    await append_message(conv["id"], msg.seller_id, "assistant", safe_reply)
    await update_conversation_after_reply(
        conversation_id=conv["id"],
        seller_id=msg.seller_id,
        state=next_state,
        urgency=classification.urgency,
        last_customer_message=msg.text,
        last_reply=safe_reply,
    )
    await sync_lead_stage(
        seller_id=msg.seller_id,
        conversation_id=conv["id"],
        state=next_state,
        msg=msg,
        product_name=conv.get("selected_product_name"),
        estimated_value=float(conv["agreed_price"]) if conv.get("agreed_price") else None,
    )
    await maybe_fire_notification(
        conversation=conv,
        seller=seller,
        next_state=next_state,
        urgency=classification.urgency,
        customer_id=msg.customer_id,
        platform=msg.platform,
        last_message=msg.text,
        last_reply=safe_reply,
    )

    return OutboundMessage(
        platform=msg.platform,
        customer_id=msg.customer_id,
        text=safe_reply,
        next_state=next_state,
    )


def _reply_for_state(state: ConversationState) -> str:
    replies = {
        ConversationState.GREETING: "Hi! What are you looking for today?",
        ConversationState.BROWSING: "Tell me what style, size, or color you want and I’ll help find it.",
        ConversationState.NEGOTIATING: "Share your offer and I’ll check the best possible price.",
        ConversationState.HANDED_OFF: "Great, the seller will contact you shortly to complete payment.",
        ConversationState.COMMITTED: "Great, I can help you complete the order now.",
        ConversationState.COMPLAINT: "I’m sorry about that. I’ve noted the issue so the seller can help.",
        ConversationState.ESCALATED: "This looks urgent. I’ve escalated it to the seller.",
        ConversationState.PAID: "Payment is marked received. Thank you!",
    }
    return replies.get(state, "I can help with product details, price, or ordering.")
