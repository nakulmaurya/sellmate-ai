from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from core.auth import create_token, generate_reset_token, get_current_seller, hash_password, hash_token, verify_password
from db.queries.sellers import (
    clear_reset_token,
    create_seller,
    get_seller_by_email,
    get_seller_by_reset_token,
    set_reset_token,
    update_seller,
    update_seller_login,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


class RegisterBody(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: str = Field(min_length=5)
    password: str = Field(min_length=8)


class LoginBody(BaseModel):
    email: str
    password: str


class ResetPasswordBody(BaseModel):
    token: str
    new_password: str = Field(min_length=8)


@router.post("/register")
async def api_register(body: RegisterBody) -> dict:
    existing = await get_seller_by_email(body.email)
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")
    pwd_hash = hash_password(body.password)
    seller = await create_seller(body.name, body.email, pwd_hash)
    if not seller:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to create seller")
    token = create_token(seller["id"])
    return {"token": token, "seller": {"id": str(seller["id"]), "name": seller["name"], "email": seller["email"]}}


@router.post("/login")
async def api_login(body: LoginBody) -> dict:
    seller = await get_seller_by_email(body.email)
    if not seller or not seller.get("password_hash"):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    if not verify_password(body.password, seller["password_hash"]):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    if not seller.get("is_active", False):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account not approved yet. Contact the admin.")
    await update_seller_login(seller["id"])
    token = create_token(seller["id"])
    return {"token": token, "seller": {"id": str(seller["id"]), "name": seller["name"], "email": seller["email"]}}


@router.post("/logout")
async def api_logout(seller: dict = Depends(get_current_seller)) -> dict:
    return {"message": "Logged out"}


@router.get("/me")
async def api_me(seller: dict = Depends(get_current_seller)) -> dict:
    return {
        "id": str(seller["id"]),
        "name": seller["name"],
        "email": seller["email"],
        "n8n_webhook_url": seller.get("n8n_webhook_url"),
        "upi_id": seller.get("upi_id"),
        "bank_account": seller.get("bank_account"),
        "payment_mode": seller.get("payment_mode"),
        "instagram_enabled": seller.get("instagram_enabled", False),
        "floor_price_buffer": float(seller.get("floor_price_buffer", 0.10)),
        "is_active": seller.get("is_active", True),
    }


@router.put("/me")
async def api_update_me(
    name: str | None = Query(None),
    n8n_webhook_url: str | None = Query(None),
    upi_id: str | None = Query(None),
    bank_account: str | None = Query(None),
    payment_mode: str | None = Query(None),
    instagram_enabled: bool | None = Query(None),
    floor_price_buffer: float | None = Query(None),
    seller: dict = Depends(get_current_seller),
) -> dict:
    updated = await update_seller(
        seller_id=seller["id"],
        name=name,
        n8n_webhook_url=n8n_webhook_url,
        upi_id=upi_id,
        bank_account=bank_account,
        payment_mode=payment_mode,
        instagram_enabled=instagram_enabled,
        floor_price_buffer=floor_price_buffer,
    )
    if not updated:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to update profile")
    return {
        "id": str(updated["id"]),
        "name": updated["name"],
        "email": updated["email"],
        "n8n_webhook_url": updated.get("n8n_webhook_url"),
        "upi_id": updated.get("upi_id"),
        "payment_mode": updated.get("payment_mode"),
        "instagram_enabled": updated.get("instagram_enabled", False),
    }


@router.post("/forgot-password")
async def api_forgot_password(email: str = Query(...)) -> dict:
    seller = await get_seller_by_email(email)
    if not seller:
        return {"message": "If the email exists, a reset link has been sent"}
    raw_token, token_hash = generate_reset_token()
    expires_at = datetime.now(UTC) + timedelta(hours=1)
    await set_reset_token(seller["id"], token_hash, expires_at)
    return {"message": "If the email exists, a reset link has been sent", "reset_token": raw_token}


@router.post("/reset-password")
async def api_reset_password(body: ResetPasswordBody) -> dict:
    token_hash = hash_token(body.token)
    seller = await get_seller_by_reset_token(token_hash)
    if not seller:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired token")
    pwd_hash = hash_password(body.new_password)
    await update_seller(seller["id"], password_hash=pwd_hash)
    await clear_reset_token(seller["id"])
    return {"message": "Password reset successfully"}
