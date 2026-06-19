from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from core.auth import get_current_seller
from db.queries.conversations import (
    get_conversation,
    list_conversations,
    resume_conversation,
    takeover_conversation,
)
from db.queries.messages import append_message, list_messages

router = APIRouter(prefix="/api/conversations", tags=["conversations"])


@router.get("")
async def api_list_conversations(
    seller: dict = Depends(get_current_seller),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    state: str | None = Query(None),
    ai_paused: bool | None = Query(None),
) -> dict:
    items, total = await list_conversations(seller["id"], page, per_page, state, ai_paused)
    return {"items": items, "total": total}


@router.get("/{conversation_id}")
async def api_get_conversation(
    conversation_id: UUID,
    seller: dict = Depends(get_current_seller),
) -> dict:
    conv = await get_conversation(conversation_id, seller["id"])
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")
    return conv


@router.get("/{conversation_id}/messages")
async def api_list_messages(
    conversation_id: UUID,
    seller: dict = Depends(get_current_seller),
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
) -> list[dict]:
    conv = await get_conversation(conversation_id, seller["id"])
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")
    return await list_messages(conversation_id, seller["id"], page, per_page)


@router.post("/{conversation_id}/takeover")
async def api_takeover_conversation(
    conversation_id: UUID,
    seller: dict = Depends(get_current_seller),
    notes: str = "",
) -> dict:
    ok = await takeover_conversation(conversation_id, seller["id"], notes)
    if not ok:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Already taken over or not found")
    await append_message(conversation_id, seller["id"], "system", f"Seller taken over conversation. Notes: {notes}" if notes else "Seller taken over conversation.")
    return {"status": "taken_over"}


@router.post("/{conversation_id}/resume")
async def api_resume_conversation(
    conversation_id: UUID,
    seller: dict = Depends(get_current_seller),
) -> dict:
    ok = await resume_conversation(conversation_id, seller["id"])
    if not ok:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Not taken over or not found")
    await append_message(conversation_id, seller["id"], "system", "AI resumed conversation.")
    return {"status": "resumed"}


@router.post("/{conversation_id}/manual-reply")
async def api_manual_reply(
    conversation_id: UUID,
    seller: dict = Depends(get_current_seller),
    text: str = Query(...),
) -> dict:
    conv = await get_conversation(conversation_id, seller["id"])
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")
    await append_message(conversation_id, seller["id"], "seller", text)
    return {"status": "sent"}
