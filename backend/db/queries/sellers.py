from datetime import datetime
from uuid import UUID

from db.client import get_pool


async def get_seller_by_id(seller_id: UUID) -> dict | None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT id, name, email, is_active, n8n_webhook_url, upi_id, bank_account, "
            "payment_mode, instagram_enabled, floor_price_buffer, wa_phone_number_id, "
            "whatsapp_number, customer_support_phone, instagram_access_token, "
            "ig_business_account_id, created_at, last_login_at FROM sellers WHERE id = $1",
            seller_id,
        )
    return dict(row) if row else None


async def get_seller_by_wa_phone_number_id(phone_number_id: str) -> dict | None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT id, name, email, is_active, n8n_webhook_url, wa_phone_number_id, "
            "whatsapp_number, instagram_enabled, floor_price_buffer FROM sellers "
            "WHERE wa_phone_number_id = $1 AND is_active = TRUE",
            phone_number_id,
        )
    return dict(row) if row else None


async def get_seller_by_ig_business_account_id(ig_business_account_id: str) -> dict | None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT id, name, email, is_active, n8n_webhook_url, instagram_access_token, "
            "ig_business_account_id, instagram_enabled, floor_price_buffer FROM sellers "
            "WHERE ig_business_account_id = $1 AND instagram_enabled = TRUE AND is_active = TRUE",
            ig_business_account_id,
        )
    return dict(row) if row else None


async def get_seller_by_email(email: str) -> dict | None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT * FROM sellers WHERE email = $1",  # password_hash needed for login
            email,
        )
    return dict(row) if row else None


async def create_seller(name: str, email: str, password_hash: str) -> dict | None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            INSERT INTO sellers (name, email, password_hash)
            VALUES ($1, $2, $3)
            RETURNING id, name, email, is_active, created_at
            """,
            name,
            email,
            password_hash,
        )
    return dict(row) if row else None


async def update_seller_login(seller_id: UUID) -> None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            """
            UPDATE sellers
            SET last_login_at = NOW(), failed_login_count = 0
            WHERE id = $1
            """,
            seller_id,
        )


async def update_seller(
    seller_id: UUID,
    name: str | None = None,
    email: str | None = None,
    password_hash: str | None = None,
    n8n_webhook_url: str | None = None,
    upi_id: str | None = None,
    bank_account: str | None = None,
    payment_mode: str | None = None,
    instagram_enabled: bool | None = None,
    floor_price_buffer: float | None = None,
) -> dict | None:
    pool = await get_pool()
    sets: list[str] = []
    args: list = []
    idx = 1
    if name is not None:
        sets.append(f"name = ${idx}")
        args.append(name)
        idx += 1
    if email is not None:
        sets.append(f"email = ${idx}")
        args.append(email)
        idx += 1
    if password_hash is not None:
        sets.append(f"password_hash = ${idx}")
        args.append(password_hash)
        idx += 1
    if n8n_webhook_url is not None:
        sets.append(f"n8n_webhook_url = ${idx}")
        args.append(n8n_webhook_url)
        idx += 1
    if upi_id is not None:
        sets.append(f"upi_id = ${idx}")
        args.append(upi_id)
        idx += 1
    if bank_account is not None:
        sets.append(f"bank_account = ${idx}")
        args.append(bank_account)
        idx += 1
    if payment_mode is not None:
        sets.append(f"payment_mode = ${idx}")
        args.append(payment_mode)
        idx += 1
    if instagram_enabled is not None:
        sets.append(f"instagram_enabled = ${idx}")
        args.append(instagram_enabled)
        idx += 1
    if floor_price_buffer is not None:
        sets.append(f"floor_price_buffer = ${idx}")
        args.append(floor_price_buffer)
        idx += 1
    if not sets:
        return await get_seller_by_id(seller_id)
    args.append(seller_id)
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            f"UPDATE sellers SET {', '.join(sets)} WHERE id = ${idx} RETURNING id, name, email, n8n_webhook_url, upi_id, bank_account, payment_mode, instagram_enabled, floor_price_buffer, is_active",
            *args,
        )
    return dict(row) if row else None


async def set_reset_token(seller_id: UUID, token_hash: str, expires_at: datetime) -> bool:
    pool = await get_pool()
    async with pool.acquire() as conn:
        result = await conn.execute(
            "UPDATE sellers SET reset_token_hash = $2, reset_token_exp = $3 WHERE id = $1",
            seller_id, token_hash, expires_at,
        )
    return result != "UPDATE 0"


async def clear_reset_token(seller_id: UUID) -> None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            "UPDATE sellers SET reset_token_hash = NULL, reset_token_exp = NULL WHERE id = $1",
            seller_id,
        )


async def set_seller_active(seller_id: UUID, is_active: bool) -> dict | None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "UPDATE sellers SET is_active = $2, updated_at = NOW() WHERE id = $1 RETURNING id, name, email, is_active",
            seller_id, is_active,
        )
    return dict(row) if row else None


async def get_seller_by_reset_token(token_hash: str) -> dict | None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT * FROM sellers WHERE reset_token_hash = $1 AND reset_token_exp > NOW()",  # password_hash needed for reset
            token_hash,
        )
    return dict(row) if row else None
