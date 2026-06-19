from uuid import UUID

from db.client import get_pool


async def append_message(
    conversation_id: UUID,
    seller_id: UUID,
    role: str,
    content: str,
    media_url: str | None = None,
) -> None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            """
            INSERT INTO messages (conversation_id, role, content, media_url)
            SELECT $1, $3, $4, $5
            WHERE EXISTS (
                SELECT 1 FROM conversations WHERE id = $1 AND seller_id = $2
            )
            """,
            conversation_id,
            seller_id,
            role,
            content,
            media_url,
        )


async def list_messages(
    conversation_id: UUID,
    seller_id: UUID,
    page: int = 1,
    per_page: int = 50,
) -> list[dict]:
    pool = await get_pool()
    offset = (page - 1) * per_page
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT m.id, m.conversation_id, m.role, m.content, m.media_url, m.created_at
            FROM messages m
            JOIN conversations c ON c.id = m.conversation_id
            WHERE m.conversation_id = $1 AND c.seller_id = $2
            ORDER BY m.created_at ASC
            LIMIT $3 OFFSET $4
            """,
            conversation_id,
            seller_id,
            per_page,
            offset,
        )
    return [dict(r) for r in rows]
