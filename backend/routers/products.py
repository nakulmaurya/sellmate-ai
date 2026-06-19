from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from core.auth import get_current_seller
from db.queries.products import (
    add_product_image,
    create_product,
    delete_product_image,
    get_product,
    get_product_images,
    list_products,
    search_products,
    soft_delete_product,
    update_product,
)

router = APIRouter(prefix="/api/products", tags=["products"])


class CreateProductBody(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    price: Decimal = Field(gt=0)
    floor_price: Decimal = Field(gt=0)
    description: str = ""
    currency: str = "INR"
    stock: int = 0


class UpdateProductBody(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    price: Decimal | None = Field(default=None, gt=0)
    floor_price: Decimal | None = Field(default=None, gt=0)
    currency: str | None = None
    stock: int | None = None
    is_active: bool | None = None


@router.get("")
async def api_list_products(
    seller: dict = Depends(get_current_seller),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    q: str = "",
) -> dict:
    if q:
        items = await search_products(seller["id"], q, limit=per_page)
        return {"items": items, "total": len(items)}
    items, total = await list_products(seller["id"], page, per_page)
    return {"items": items, "total": total}


@router.post("", status_code=status.HTTP_201_CREATED)
async def api_create_product(
    body: CreateProductBody,
    seller: dict = Depends(get_current_seller),
) -> dict:
    product = await create_product(seller["id"], body.model_dump())
    if not product:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to create product")
    return product


@router.get("/{product_id}")
async def api_get_product(product_id: UUID, seller: dict = Depends(get_current_seller)) -> dict:
    product = await get_product(product_id, seller["id"])
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    return product


@router.put("/{product_id}")
async def api_update_product(
    product_id: UUID,
    body: UpdateProductBody,
    seller: dict = Depends(get_current_seller),
) -> dict:
    data = body.model_dump(exclude_none=True)
    if not data:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No fields to update")
    product = await update_product(product_id, seller["id"], data)
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    return product


@router.delete("/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
async def api_delete_product(product_id: UUID, seller: dict = Depends(get_current_seller)) -> None:
    deleted = await soft_delete_product(product_id, seller["id"])
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")


@router.get("/{product_id}/images")
async def api_list_product_images(
    product_id: UUID,
    seller: dict = Depends(get_current_seller),
) -> list[dict]:
    return await get_product_images(product_id)


@router.post("/{product_id}/images", status_code=status.HTTP_201_CREATED)
async def api_add_product_image(
    product_id: UUID,
    seller: dict = Depends(get_current_seller),
    storage_key: str = Query(...),
    url: str = Query(...),
    position: int = Query(0),
) -> dict:
    image = await add_product_image(product_id, seller["id"], storage_key, url, position)
    if not image:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to add image")
    return image


@router.delete("/{product_id}/images/{image_id}", status_code=status.HTTP_204_NO_CONTENT)
async def api_delete_product_image(
    product_id: UUID,
    image_id: UUID,
    seller: dict = Depends(get_current_seller),
) -> None:
    deleted = await delete_product_image(image_id, seller["id"])
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Image not found")
