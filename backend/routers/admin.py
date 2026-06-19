from fastapi import APIRouter, Header, HTTPException, status
from pydantic import BaseModel

from config import settings
from db.queries.sellers import set_seller_active

router = APIRouter(prefix="/api/admin", tags=["admin"])


class StatusBody(BaseModel):
    is_active: bool


@router.patch("/sellers/{seller_id}/status")
async def api_set_seller_status(
    seller_id: str,
    body: StatusBody,
    authorization: str = Header(default=""),
) -> dict:
    if not settings.admin_secret:
        raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail="ADMIN_SECRET not configured")
    if authorization.removeprefix("Bearer ") != settings.admin_secret:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid admin secret")

    from uuid import UUID
    try:
        sid = UUID(seller_id)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid seller ID")

    seller = await set_seller_active(sid, body.is_active)
    if not seller:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Seller not found")
    return {"id": str(seller["id"]), "name": seller["name"], "email": seller["email"], "is_active": seller["is_active"]}
