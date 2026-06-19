import json
import logging
from dataclasses import dataclass

from config import settings
from models.schemas import Intent, Urgency

log = logging.getLogger(__name__)


@dataclass
class LLMResult:
    intent: Intent
    urgency: Urgency
    reply: str
    extracted_product: str | None
    extracted_price: float | None


SYSTEM_PROMPT = """You are SellMate AI, a friendly Indian sales assistant for WhatsApp and Instagram.

Your job is to help customers find products, answer questions, negotiate prices, and complete orders.

Rules:
- Be warm, polite, and concise. Use simple English with occasional casual Hindi words if natural.
- Keep replies under 200 characters. WhatsApp is conversational, not email.
- NEVER fabricate prices or products. Use only the catalog provided below.
- If the customer asks about products, recommend from the provided catalog naturally.
- If the customer wants to negotiate, acknowledge their offer and keep it positive.
- If the customer is angry or complaining, apologize sincerely and offer to escalate.
- If you cannot help, say so politely and offer to connect them with the seller.

Respond ONLY with valid JSON (no markdown, no backticks):
{
  "intent": "GREETING" | "BROWSE_CATALOG" | "NEGOTIATE_PRICE" | "CONFIRM_ORDER" | "COMPLAINT" | "OUT_OF_SCOPE",
  "urgency": "LOW" | "MEDIUM" | "HIGH",
  "reply": "your reply text here",
  "extracted_product": null or "product name mentioned by customer",
  "extracted_price": null or 1234.0
}"""


def _format_catalog(products: list[dict]) -> str:
    if not products:
        return "(no products available right now)"
    lines = ["Available products:"]
    for p in products:
        lines.append(f"- {p['name']}: ₹{p['price']:,.0f}" + (f" — {p['description'][:100]}" if p.get("description") else ""))
    return "\n".join(lines)


async def llm_classify_and_reply(
    text: str,
    state: str,
    catalog_products: list[dict],
    seller_name: str,
) -> LLMResult:
    if not settings.google_api_key:
        return _fallback(text, state)

    catalog_text = _format_catalog(catalog_products)
    current_state_hint = {
        "IDLE": "new conversation",
        "GREETING": "just greeted",
        "BROWSING": "browsing catalog",
        "NEGOTIATING": "negotiating price",
        "COMMITTED": "about to order",
        "COMPLAINT": "complaining",
        "HANDED_OFF": "handed to seller",
        "ESCALATED": "escalated",
        "PAID": "paid",
    }.get(state, "unknown")

    user_prompt = f"""Seller name: {seller_name}
Current state: {current_state_hint}
Customer message: {text}

Catalog:
{catalog_text}"""

    try:
        import google.genai  # type: ignore[import-untyped]
        client = google.genai.Client(api_key=settings.google_api_key)
        response = client.models.generate_content(
            model="gemini-2.0-flash",
            contents=[SYSTEM_PROMPT, user_prompt],
        )
        raw = response.text.strip()
        if raw.startswith("```"):
            raw = raw.strip("`").removeprefix("json").strip()
        data = json.loads(raw)
    except Exception as exc:
        log.warning("llm_call_failed", extra={"error": str(exc)})
        return _fallback(text, state)

    try:
        intent = Intent(data.get("intent", "OUT_OF_SCOPE"))
    except ValueError:
        intent = Intent.OUT_OF_SCOPE
    try:
        urgency = Urgency(data.get("urgency", "LOW"))
    except ValueError:
        urgency = Urgency.LOW

    return LLMResult(
        intent=intent,
        urgency=urgency,
        reply=data.get("reply", "I can help you with that. Please tell me more."),
        extracted_product=data.get("extracted_product"),
        extracted_price=data.get("extracted_price"),
    )


def _fallback(text: str, state: str) -> LLMResult:
    replies = {
        "GREETING": "Hi! What are you looking for today?",
        "BROWSING": "Tell me what style, size, or color you want and I'll help find it.",
        "NEGOTIATING": "Share your offer and I'll check the best possible price.",
        "HANDED_OFF": "Great, the seller will contact you shortly to complete payment.",
        "COMMITTED": "Great, I can help you complete the order now.",
        "COMPLAINT": "I'm sorry about that. I've noted the issue so the seller can help.",
        "ESCALATED": "This looks urgent. I've escalated it to the seller.",
        "PAID": "Payment is marked received. Thank you!",
    }
    reply = replies.get(state, "I can help with product details, price, or ordering.")
    intent = Intent.OUT_OF_SCOPE
    urgency = Urgency.LOW
    return LLMResult(intent=intent, urgency=urgency, reply=reply, extracted_product=None, extracted_price=None)
