import logging

import httpx

from config import settings
from models.schemas import Platform

log = logging.getLogger(__name__)


async def send_message(platform: Platform, customer_id: str, text: str, seller: dict) -> bool:
    if platform == Platform.WHATSAPP:
        return await _send_whatsapp(customer_id, text, seller)
    if platform == Platform.INSTAGRAM:
        return await _send_instagram(customer_id, text, seller)
    return False


async def _send_whatsapp(customer_id: str, text: str, seller: dict) -> bool:
    phone_number_id = seller.get("wa_phone_number_id") or settings.wa_phone_number_id
    if not phone_number_id or not settings.whatsapp_access_token:
        log.info("whatsapp_send_skipped_not_configured")
        return False

    async with httpx.AsyncClient(timeout=10) as client:
        response = await client.post(
            f"https://graph.facebook.com/v19.0/{phone_number_id}/messages",
            headers={"Authorization": f"Bearer {settings.whatsapp_access_token}"},
            json={
                "messaging_product": "whatsapp",
                "to": customer_id,
                "type": "text",
                "text": {"body": text},
            },
        )
    return response.is_success


async def _send_instagram(customer_id: str, text: str, seller: dict) -> bool:
    token = seller.get("instagram_access_token")
    if not token:
        log.info("instagram_send_skipped_not_configured")
        return False

    async with httpx.AsyncClient(timeout=10) as client:
        response = await client.post(
            "https://graph.facebook.com/v19.0/me/messages",
            params={"access_token": token},
            json={"recipient": {"id": customer_id}, "message": {"text": text}},
        )
    return response.is_success
