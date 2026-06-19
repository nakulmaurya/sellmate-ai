import json
from datetime import UTC, datetime

from fastapi import APIRouter, Header, HTTPException, Request, Response, status

from config import settings
from core.messaging import send_message
from core.meta import verify_meta_signature
from core.orchestrator import handle_inbound_message
from db.queries.sellers import get_seller_by_ig_business_account_id
from models.schemas import InboundMessage, Platform

router = APIRouter(prefix="/webhook/instagram", tags=["instagram"])
MAX_WEBHOOK_BODY_BYTES = 256 * 1024


@router.get("")
async def verify_instagram_webhook(request: Request) -> Response:
    params = request.query_params
    verify_token = params.get("hub.verify_token")
    if not settings.instagram_verify_token or verify_token != settings.instagram_verify_token:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid verify token")

    challenge = params.get("hub.challenge")
    if challenge is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing challenge")

    return Response(content=challenge, media_type="text/plain")


@router.post("")
async def receive_instagram_message(
    request: Request,
    x_hub_signature_256: str = Header(default=""),
) -> dict:
    raw_body = await request.body()
    if len(raw_body) > MAX_WEBHOOK_BODY_BYTES:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="Payload too large")

    if not verify_meta_signature(raw_body, x_hub_signature_256, settings.instagram_app_secret):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid signature")

    try:
        payload = json.loads(raw_body)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid JSON") from exc

    event = _extract_first_instagram_message(payload)
    if event is None:
        return {"status": "ignored"}

    seller = await get_seller_by_ig_business_account_id(event["ig_business_account_id"])
    if seller is None:
        return {"status": "ignored"}

    msg = InboundMessage(
        seller_id=seller["id"],
        platform=Platform.INSTAGRAM,
        customer_id=event["customer_id"],
        text=event["text"],
        media_url=event["media_url"],
        timestamp=event["timestamp"],
    )
    reply = await handle_inbound_message(msg)
    if reply:
        await send_message(reply.platform, reply.customer_id, reply.text, seller)

    return {"status": "accepted"}


def _extract_first_instagram_message(payload: dict) -> dict | None:
    try:
        messaging = payload["entry"][0]["messaging"][0]
    except (KeyError, IndexError, TypeError):
        return None

    if messaging.get("message", {}).get("is_echo"):
        return None
    message = messaging.get("message")
    if not message:
        return None

    try:
        timestamp_ms = int(messaging.get("timestamp", 0))
        timestamp = datetime.fromtimestamp(timestamp_ms / 1000, UTC) if timestamp_ms else datetime.now(UTC)
        account_id = messaging["recipient"]["id"]
        customer_id = messaging["sender"]["id"]
    except (KeyError, TypeError, ValueError, OverflowError):
        return None

    return {
        "ig_business_account_id": account_id,
        "customer_id": customer_id,
        "text": message.get("text", ""),
        "media_url": message.get("attachments", [{}])[0].get("payload", {}).get("url"),
        "timestamp": timestamp,
    }
