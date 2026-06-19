import logging
from asyncio import Lock

import asyncpg

from config import settings

log = logging.getLogger(__name__)
_pool: asyncpg.Pool | None = None
_pool_lock = Lock()


async def get_pool() -> asyncpg.Pool:
    global _pool
    if _pool is None:
        async with _pool_lock:
            if _pool is None:
                if not settings.database_url:
                    raise RuntimeError("DATABASE_URL is required for database access")

                _pool = await asyncpg.create_pool(
                    dsn=settings.database_url,
                    min_size=1,
                    max_size=10,
                    command_timeout=30,
                )
                log.info("db_pool_created", extra={"max_size": 10})
    return _pool


async def close_pool() -> None:
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None
        log.info("db_pool_closed")


async def check_database() -> bool:
    if not settings.database_url:
        return False

    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.fetchval("SELECT 1")
    return True
