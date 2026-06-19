from uuid import UUID

from db.queries.products import search_products


async def find_catalog_matches(query_text: str, seller_id: UUID, top_k: int = 3) -> list[dict]:
    # ponytail: text search first; pgvector can swap in behind this function later.
    return await search_products(seller_id=seller_id, query=query_text, limit=top_k)


def format_catalog_reply(products: list[dict]) -> str:
    if not products:
        return "I couldn’t find a matching product yet. Can you share a bit more detail?"

    lines = ["Here are the closest matches:"]
    for product in products:
        lines.append(f"- {product['name']} — ₹{product['price']:,.0f}")
    return "\n".join(lines)
