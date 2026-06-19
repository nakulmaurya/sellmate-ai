from uuid import UUID

from db.client import get_pool


async def list_payments(
    seller_id: UUID,
    page: int = 1,
    per_page: int = 20,
    status: str | None = None,
) -> tuple[list[dict], int]:
    pool = await get_pool()
    offset = (page - 1) * per_page
    where = "seller_id = $1"
    args: list = [seller_id]
    idx = 2
    if status:
        where += f" AND status = ${idx}"
        args.append(status)
        idx += 1
    async with pool.acquire() as conn:
        total = (await conn.fetchval(f"SELECT COUNT(*) FROM payment_records WHERE {where}", *args)) or 0
        rows = await conn.fetch(
            f"""
            SELECT id, conversation_id, seller_id, amount, currency, method, reference_id,
                   payment_link, status, verified_at, verified_by, notes, created_at, updated_at
            FROM payment_records WHERE {where}
            ORDER BY created_at DESC
            LIMIT ${idx} OFFSET ${idx + 1}
            """,
            *args,
            per_page,
            offset,
        )
    return [dict(r) for r in rows], total


async def create_payment(
    seller_id: UUID,
    conversation_id: UUID,
    amount: float,
    method: str = "UPI",
    reference_id: str | None = None,
    payment_link: str | None = None,
) -> dict | None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            INSERT INTO payment_records (seller_id, conversation_id, amount, method, reference_id, payment_link)
            VALUES ($1, $2, $3, $4, $5, $6)
            RETURNING id, seller_id, conversation_id, amount, method, reference_id, payment_link, status, created_at
            """,
            seller_id, conversation_id, amount, method, reference_id, payment_link,
        )
    return dict(row) if row else None


async def update_payment_status(
    payment_id: UUID,
    seller_id: UUID,
    status: str,
    verified_by: UUID | None = None,
) -> dict | None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            UPDATE payment_records
            SET status = $3, verified_by = $4, verified_at = CASE WHEN $3 IN ('VERIFIED','FAILED') THEN NOW() ELSE NULL END, updated_at = NOW()
            WHERE id = $1 AND seller_id = $2
            RETURNING id, seller_id, conversation_id, amount, status, verified_at, notes
            """,
            payment_id, seller_id, status, verified_by,
        )
    return dict(row) if row else None
