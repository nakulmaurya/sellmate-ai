from uuid import UUID

from db.client import get_pool
from models.schemas import ConversationState, Platform, Urgency


async def get_or_create_conversation(
    seller_id: UUID,
    platform: Platform,
    customer_id: str,
    customer_phone: str | None = None,
    instagram_user_id: str | None = None,
) -> dict:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            INSERT INTO conversations (
                seller_id, platform, customer_id, customer_phone, instagram_user_id
            )
            VALUES ($1, $2, $3, $4, $5)
            ON CONFLICT (seller_id, platform, customer_id)
            DO UPDATE SET updated_at = NOW()
            RETURNING *
            """,
            seller_id,
            platform.value,
            customer_id,
            customer_phone,
            instagram_user_id,
        )
    return dict(row)


async def update_conversation_after_reply(
    conversation_id: UUID,
    seller_id: UUID,
    state: ConversationState,
    urgency: Urgency,
    last_customer_message: str,
    last_reply: str,
) -> None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            """
            UPDATE conversations
            SET state = $1,
                urgency = $2,
                last_customer_message = $3,
                last_reply = $4,
                updated_at = NOW()
            WHERE id = $5 AND seller_id = $6
            """,
            state.value,
            urgency.value,
            last_customer_message,
            last_reply,
            conversation_id,
            seller_id,
        )


async def mark_platform_migration_prompted(conversation_id: UUID, seller_id: UUID) -> None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            """
            UPDATE conversations
            SET platform_migration_prompted = TRUE,
                updated_at = NOW()
            WHERE id = $1 AND seller_id = $2
            """,
            conversation_id,
            seller_id,
        )


async def list_conversations(
    seller_id: UUID,
    page: int = 1,
    per_page: int = 20,
    state: str | None = None,
    ai_paused: bool | None = None,
) -> tuple[list[dict], int]:
    pool = await get_pool()
    offset = (page - 1) * per_page
    where = "seller_id = $1"
    args: list = [seller_id]
    idx = 2
    if state:
        where += f" AND state = ${idx}"
        args.append(state)
        idx += 1
    if ai_paused is not None:
        where += f" AND ai_paused = ${idx}"
        args.append(ai_paused)
        idx += 1
    async with pool.acquire() as conn:
        count_row = await conn.fetchval(f"SELECT COUNT(*) FROM conversations WHERE {where}", *args)
        total = count_row or 0
        args.append(per_page)
        args.append(offset)
        rows = await conn.fetch(
            f"""
            SELECT id, seller_id, platform, customer_id, customer_phone, state, urgency,
                   selected_product_name, agreed_price, last_customer_message, last_reply,
                   ai_paused, created_at, updated_at
            FROM conversations
            WHERE {where}
            ORDER BY updated_at DESC
            LIMIT ${idx} OFFSET ${idx + 1}
            """,
            *args,
        )
    return [dict(r) for r in rows], total


async def get_conversation(conversation_id: UUID, seller_id: UUID) -> dict | None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            SELECT id, seller_id, platform, customer_id, customer_phone, state, urgency,
                   selected_product_id, selected_product_name, agreed_price,
                   last_customer_message, last_reply, ai_paused, takeover_by, takeover_at,
                   takeover_notes, manual_payment_status, created_at, updated_at
            FROM conversations
            WHERE id = $1 AND seller_id = $2
            """,
            conversation_id,
            seller_id,
        )
    return dict(row) if row else None


async def takeover_conversation(conversation_id: UUID, seller_id: UUID, notes: str = "") -> bool:
    pool = await get_pool()
    async with pool.acquire() as conn:
        result = await conn.execute(
            """
            UPDATE conversations
            SET ai_paused = TRUE,
                takeover_by = $1,
                takeover_at = NOW(),
                takeover_notes = $3,
                state = 'HANDED_OFF',
                updated_at = NOW()
            WHERE id = $2 AND seller_id = $1 AND ai_paused = FALSE
            """,
            seller_id,
            conversation_id,
            notes,
        )
    return result != "UPDATE 0"


async def resume_conversation(conversation_id: UUID, seller_id: UUID) -> bool:
    pool = await get_pool()
    async with pool.acquire() as conn:
        result = await conn.execute(
            """
            UPDATE conversations
            SET ai_paused = FALSE,
                takeover_by = NULL,
                takeover_at = NULL,
                state = 'BROWSING',
                updated_at = NOW()
            WHERE id = $1 AND seller_id = $2 AND ai_paused = TRUE
            """,
            conversation_id,
            seller_id,
        )
    return result != "UPDATE 0"
