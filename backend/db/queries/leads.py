from datetime import datetime
from uuid import UUID

from db.client import get_pool


async def list_leads(
    seller_id: UUID,
    page: int = 1,
    per_page: int = 20,
    stage: str | None = None,
) -> tuple[list[dict], int]:
    pool = await get_pool()
    offset = (page - 1) * per_page
    where = "seller_id = $1"
    args: list = [seller_id]
    idx = 2
    if stage:
        where += f" AND stage = ${idx}"
        args.append(stage)
        idx += 1
    async with pool.acquire() as conn:
        total = (await conn.fetchval(f"SELECT COUNT(*) FROM leads WHERE {where}", *args)) or 0
        rows = await conn.fetch(
            f"""
            SELECT id, seller_id, conversation_id, customer_id, platform, customer_phone,
                   customer_name, product_id, product_name, estimated_value, stage, lost_reason,
                   notes, last_activity_at, created_at, updated_at
            FROM leads WHERE {where}
            ORDER BY updated_at DESC
            LIMIT ${idx} OFFSET ${idx + 1}
            """,
            *args,
            per_page,
            offset,
        )
    return [dict(r) for r in rows], total


async def list_leads_grouped(seller_id: UUID) -> list[dict]:
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT stage, COUNT(*)::int AS count,
                   JSON_AGG(
                       JSON_BUILD_OBJECT(
                           'id', id, 'customer_name', customer_name, 'customer_id', customer_id,
                           'platform', platform, 'product_name', product_name,
                           'estimated_value', estimated_value, 'last_activity_at', last_activity_at,
                           'created_at', created_at
                       ) ORDER BY updated_at DESC
                   ) FILTER (WHERE id IS NOT NULL) AS leads
            FROM leads
            WHERE seller_id = $1
            GROUP BY stage
            ORDER BY stage
            """,
            seller_id,
        )
    return [dict(r) for r in rows]


async def add_lead_note(lead_id: UUID, seller_id: UUID, note: str) -> dict | None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            UPDATE leads
            SET notes = CASE WHEN notes IS NULL THEN $3 ELSE notes || E'\n' || $3 END,
                updated_at = NOW()
            WHERE id = $1 AND seller_id = $2
            RETURNING id, notes, updated_at
            """,
            lead_id, seller_id, note,
        )
    return dict(row) if row else None


async def upsert_lead(
    seller_id: UUID,
    conversation_id: UUID,
    customer_id: str,
    platform: str,
    customer_name: str | None = None,
    product_name: str | None = None,
    estimated_value: float | None = None,
    stage: str | None = None,
) -> dict | None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            INSERT INTO leads (seller_id, conversation_id, customer_id, platform, customer_name, product_name, estimated_value, stage)
            VALUES ($1, $2, $3, $4, $5, $6, $7, COALESCE($8, 'NEW'))
            ON CONFLICT (conversation_id)
            DO UPDATE SET last_activity_at = NOW(), updated_at = NOW()
            RETURNING id, seller_id, customer_id, platform, customer_name, product_name, estimated_value, stage
            """,
            seller_id, conversation_id, customer_id, platform,
            customer_name, product_name, estimated_value, stage,
        )
    return dict(row) if row else None


async def update_lead_stage(
    lead_id: UUID,
    seller_id: UUID,
    stage: str,
    lost_reason: str | None = None,
    changed_by: UUID | None = None,
) -> dict | None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        old = await conn.fetchval(
            "SELECT stage FROM leads WHERE id = $1 AND seller_id = $2", lead_id, seller_id
        )
        if old is None:
            return None
        row = await conn.fetchrow(
            """
            UPDATE leads
            SET stage = $3, lost_reason = $4, last_activity_at = NOW(), updated_at = NOW()
            WHERE id = $1 AND seller_id = $2
            RETURNING id, seller_id, customer_id, platform, customer_name, product_name, estimated_value, stage, lost_reason
            """,
            lead_id, seller_id, stage, lost_reason,
        )
        if row:
            await conn.execute(
                """
                INSERT INTO lead_stage_history (lead_id, seller_id, from_stage, to_stage, changed_by)
                VALUES ($1, $2, $3, $4, $5)
                """,
                lead_id, seller_id, old, stage, changed_by,
            )
    return dict(row) if row else None


async def get_lead_stage_history(lead_id: UUID, seller_id: UUID) -> list[dict]:
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT h.id, h.lead_id, h.from_stage, h.to_stage, h.changed_by, h.reason, h.created_at
            FROM lead_stage_history h
            JOIN leads l ON l.id = h.lead_id
            WHERE h.lead_id = $1 AND l.seller_id = $2
            ORDER BY h.created_at DESC
            """,
            lead_id, seller_id,
        )
    return [dict(r) for r in rows]


async def get_analytics_summary(
    seller_id: UUID,
    period_start: datetime | None = None,
    period_end: datetime | None = None,
) -> dict:
    pool = await get_pool()
    async with pool.acquire() as conn:
        base_where = "seller_id = $1"
        args: list = [seller_id]
        idx = 2
        if period_start and period_end:
            date_where = f" AND created_at >= ${idx} AND created_at < ${idx + 1}"
            args.extend([period_start, period_end])
            idx += 2
        else:
            date_where = ""

        total_conversations = (await conn.fetchval(
            f"SELECT COUNT(*) FROM conversations WHERE {base_where}{date_where}", *args
        )) or 0
        active_conversations = (await conn.fetchval(
            f"SELECT COUNT(*) FROM conversations WHERE {base_where} AND ai_paused = FALSE AND state NOT IN ('PAID', 'BLOCKED')",
            seller_id,
        )) or 0
        total_leads = (await conn.fetchval(
            f"SELECT COUNT(*) FROM leads WHERE {base_where}{date_where}", *args
        )) or 0
        won_leads = (await conn.fetchval(
            f"SELECT COUNT(*) FROM leads WHERE {base_where} AND stage = 'WON'{date_where}", *args
        )) or 0
        total_revenue = (await conn.fetchval(
            f"SELECT COALESCE(SUM(estimated_value), 0) FROM leads WHERE {base_where} AND stage = 'WON'{date_where}", *args
        )) or 0
        paused = (await conn.fetchval(
            "SELECT COUNT(*) FROM conversations WHERE seller_id = $1 AND ai_paused = TRUE", seller_id
        )) or 0

        result = {
            "total_conversations": total_conversations,
            "active_conversations": active_conversations,
            "total_leads": total_leads,
            "won_leads": won_leads,
            "total_revenue": float(total_revenue),
            "paused_conversations": paused,
        }

        if period_start and period_end:
            duration = period_end - period_start
            prev_end = period_start
            prev_start = prev_end - duration
            prev_args: list = [seller_id, prev_start, prev_end]
            prev_revenue = (await conn.fetchval(
                "SELECT COALESCE(SUM(estimated_value), 0) FROM leads WHERE seller_id = $1 AND stage = 'WON' AND created_at >= $2 AND created_at < $3",
                *prev_args,
            )) or 0
            prev_leads = (await conn.fetchval(
                "SELECT COUNT(*) FROM leads WHERE seller_id = $1 AND created_at >= $2 AND created_at < $3",
                *prev_args,
            )) or 0
            prev_conversations = (await conn.fetchval(
                "SELECT COUNT(*) FROM conversations WHERE seller_id = $1 AND created_at >= $2 AND created_at < $3",
                *prev_args,
            )) or 0
            result["previous_period"] = {
                "total_conversations": prev_conversations,
                "total_leads": prev_leads,
                "total_revenue": float(prev_revenue),
            }

        return result
