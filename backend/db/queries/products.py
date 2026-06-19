from decimal import Decimal
from typing import Any
from uuid import UUID

from db.client import get_pool


async def search_products(seller_id: UUID, query: str, limit: int = 3) -> list[dict]:
    pool = await get_pool()
    cleaned = query.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT id, name, description, price, floor_price, currency, stock, media_url
            FROM products
            WHERE seller_id = $1
              AND is_active = TRUE
              AND deleted_at IS NULL
              AND stock > 0
              AND ($2 = '' OR name ILIKE '%' || $2 || '%' ESCAPE '\\' OR description ILIKE '%' || $2 || '%' ESCAPE '\\')
            ORDER BY updated_at DESC
            LIMIT $3
            """,
            seller_id,
            cleaned,
            limit,
        )
    return [dict(row) for row in rows]


async def get_product_floor_price(product_id: UUID, seller_id: UUID) -> Decimal | None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            SELECT floor_price
            FROM products
            WHERE id = $1
              AND seller_id = $2
              AND is_active = TRUE
              AND deleted_at IS NULL
            """,
            product_id,
            seller_id,
        )
    return Decimal(str(row["floor_price"])) if row else None


async def create_product(seller_id: UUID, data: dict[str, Any]) -> dict | None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            INSERT INTO products (seller_id, name, description, price, floor_price, currency, stock, media_url)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
            RETURNING id, seller_id, name, description, price, floor_price, currency, stock, media_url, is_active, created_at, updated_at
            """,
            seller_id,
            data["name"],
            data.get("description", ""),
            data["price"],
            data["floor_price"],
            data.get("currency", "INR"),
            data.get("stock", 0),
            data.get("media_url"),
        )
    return dict(row) if row else None


async def list_products(
    seller_id: UUID,
    page: int = 1,
    per_page: int = 20,
    include_inactive: bool = False,
) -> tuple[list[dict], int]:
    pool = await get_pool()
    offset = (page - 1) * per_page
    async with pool.acquire() as conn:
        where = "seller_id = $1 AND deleted_at IS NULL"
        args: list[Any] = [seller_id]
        if not include_inactive:
            where += " AND is_active = TRUE"

        count_row = await conn.fetchval(f"SELECT COUNT(*) FROM products WHERE {where}", *args)
        total = count_row or 0

        rows = await conn.fetch(
            f"""
            SELECT id, seller_id, name, description, price, floor_price, currency, stock, media_url, is_active, created_at, updated_at
            FROM products
            WHERE {where}
            ORDER BY updated_at DESC
            LIMIT $2 OFFSET $3
            """,
            seller_id,
            per_page,
            offset,
        )
    return [dict(r) for r in rows], total


async def get_product(product_id: UUID, seller_id: UUID) -> dict | None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            SELECT id, seller_id, name, description, price, floor_price, currency, stock, media_url, is_active, created_at, updated_at
            FROM products
            WHERE id = $1 AND seller_id = $2 AND deleted_at IS NULL
            """,
            product_id,
            seller_id,
        )
    return dict(row) if row else None


async def update_product(product_id: UUID, seller_id: UUID, data: dict[str, Any]) -> dict | None:
    pool = await get_pool()
    sets: list[str] = []
    args: list[Any] = []
    idx = 3
    for col in ("name", "description", "price", "floor_price", "currency", "stock", "media_url", "is_active"):
        if col in data:
            sets.append(f"{col} = ${idx}")
            args.append(data[col])
            idx += 1
    if not sets:
        return await get_product(product_id, seller_id)

    sets.append("updated_at = NOW()")
    args.extend([product_id, seller_id])
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            f"""
            UPDATE products
            SET {', '.join(sets)}
            WHERE id = $1 AND seller_id = $2 AND deleted_at IS NULL
            RETURNING id, seller_id, name, description, price, floor_price, currency, stock, media_url, is_active, created_at, updated_at
            """,
            product_id,
            seller_id,
            *args,
        )
    return dict(row) if row else None


async def soft_delete_product(product_id: UUID, seller_id: UUID) -> bool:
    pool = await get_pool()
    async with pool.acquire() as conn:
        result = await conn.execute(
            """
            UPDATE products
            SET deleted_at = NOW(), is_active = FALSE, updated_at = NOW()
            WHERE id = $1 AND seller_id = $2 AND deleted_at IS NULL
            """,
            product_id,
            seller_id,
        )
    return result != "UPDATE 0"


async def get_product_images(product_id: UUID) -> list[dict]:
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT id, product_id, storage_key, url, position, created_at
            FROM product_images
            WHERE product_id = $1
            ORDER BY position ASC
            """,
            product_id,
        )
    return [dict(r) for r in rows]


async def add_product_image(product_id: UUID, seller_id: UUID, storage_key: str, url: str, position: int = 0) -> dict | None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            INSERT INTO product_images (product_id, seller_id, storage_key, url, position)
            VALUES ($1, $2, $3, $4, $5)
            ON CONFLICT (product_id, position) DO UPDATE
            SET storage_key = EXCLUDED.storage_key, url = EXCLUDED.url
            RETURNING id, product_id, storage_key, url, position, created_at
            """,
            product_id,
            seller_id,
            storage_key,
            url,
            position,
        )
    return dict(row) if row else None


async def delete_product_image(image_id: UUID, seller_id: UUID) -> bool:
    pool = await get_pool()
    async with pool.acquire() as conn:
        result = await conn.execute(
            "DELETE FROM product_images WHERE id = $1 AND seller_id = $2",
            image_id,
            seller_id,
        )
    return result != "DELETE 0"
