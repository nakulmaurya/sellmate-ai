from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from core.auth import get_current_seller
from db.queries.leads import (
    add_lead_note,
    get_analytics_summary,
    get_lead_stage_history,
    list_leads,
    list_leads_grouped,
    update_lead_stage,
)
from db.queries.payments import create_payment, list_payments, update_payment_status

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/analytics")
async def api_analytics(
    seller: dict = Depends(get_current_seller),
    period_start: datetime | None = Query(None),
    period_end: datetime | None = Query(None),
) -> dict:
    return await get_analytics_summary(seller["id"], period_start, period_end)


@router.get("/leads")
async def api_list_leads(
    seller: dict = Depends(get_current_seller),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    stage: str | None = Query(None),
) -> dict:
    if not stage:
        grouped = await list_leads_grouped(seller["id"])
        return {"grouped": grouped}
    items, total = await list_leads(seller["id"], page, per_page, stage)
    return {"items": items, "total": total}


@router.patch("/leads/{lead_id}/stage")
async def api_update_lead_stage(
    lead_id: UUID,
    seller: dict = Depends(get_current_seller),
    stage: str = Query(...),
    lost_reason: str | None = Query(None),
) -> dict:
    lead = await update_lead_stage(lead_id, seller["id"], stage, lost_reason, seller["id"])
    if not lead:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lead not found")
    return lead


@router.post("/leads/{lead_id}/notes")
async def api_add_lead_note(
    lead_id: UUID,
    seller: dict = Depends(get_current_seller),
    note: str = Query(..., min_length=1),
) -> dict:
    result = await add_lead_note(lead_id, seller["id"], note)
    if not result:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lead not found")
    return result


@router.get("/leads/{lead_id}/history")
async def api_lead_stage_history(
    lead_id: UUID,
    seller: dict = Depends(get_current_seller),
) -> list[dict]:
    return await get_lead_stage_history(lead_id, seller["id"])


@router.get("/payments")
async def api_list_payments(
    seller: dict = Depends(get_current_seller),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    status: str | None = Query(None),
) -> dict:
    items, total = await list_payments(seller["id"], page, per_page, status)
    return {"items": items, "total": total}


@router.post("/payments", status_code=status.HTTP_201_CREATED)
async def api_create_payment(
    seller: dict = Depends(get_current_seller),
    conversation_id: UUID = Query(...),
    amount: float = Query(...),
    method: str = Query("UPI"),
    reference_id: str | None = Query(None),
    payment_link: str | None = Query(None),
) -> dict:
    payment = await create_payment(seller["id"], conversation_id, amount, method, reference_id, payment_link)
    if not payment:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to create payment")
    return payment


@router.patch("/payments/{payment_id}/status")
async def api_update_payment_status(
    payment_id: UUID,
    seller: dict = Depends(get_current_seller),
    status: str = Query(...),
) -> dict:
    payment = await update_payment_status(payment_id, seller["id"], status, seller["id"])
    if not payment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Payment not found")
    return payment
