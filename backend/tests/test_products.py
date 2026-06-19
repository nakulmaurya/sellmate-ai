from uuid import uuid4

from fastapi.testclient import TestClient

from core.auth import get_current_seller
from main import create_app
import routers.products as products_router


def _fake_seller(seller_id):
    async def fake():
        return {"id": seller_id, "name": "Test", "is_active": True}
    return fake


def _client(seller_id):
    app = create_app()
    app.dependency_overrides[get_current_seller] = _fake_seller(seller_id)
    return TestClient(app)


def test_list_products_empty(monkeypatch) -> None:
    seller_id = uuid4()

    async def fake_list(_seller_id, page=1, per_page=20, include_inactive=False):
        return [], 0

    async def fake_search(_seller_id, q, limit=20):
        return []

    monkeypatch.setattr(products_router, "list_products", fake_list)
    monkeypatch.setattr(products_router, "search_products", fake_search)

    client = _client(seller_id)
    resp = client.get("/api/products", headers={"Authorization": "Bearer test"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["items"] == []
    assert data["total"] == 0


def test_create_product(monkeypatch) -> None:
    seller_id = uuid4()
    product_id = uuid4()

    async def fake_create(_seller_id, data):
        return {
            "id": product_id,
            "seller_id": seller_id,
            "name": data["name"],
            "description": "",
            "price": data["price"],
            "floor_price": data["floor_price"],
            "currency": "INR",
            "stock": 0,
            "media_url": None,
            "is_active": True,
        }

    monkeypatch.setattr(products_router, "create_product", fake_create)

    client = _client(seller_id)
    resp = client.post(
        "/api/products",
        json={"name": "Test Product", "price": 1000, "floor_price": 800},
        headers={"Authorization": "Bearer test"},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "Test Product"
    assert data["seller_id"] == str(seller_id)


def test_get_product_not_found(monkeypatch) -> None:
    seller_id = uuid4()
    product_id = uuid4()

    async def fake_get(_pid, _sid):
        return None

    monkeypatch.setattr(products_router, "get_product", fake_get)

    client = _client(seller_id)
    resp = client.get(f"/api/products/{product_id}", headers={"Authorization": "Bearer test"})
    assert resp.status_code == 404


def test_delete_product(monkeypatch) -> None:
    seller_id = uuid4()
    product_id = uuid4()

    async def fake_delete(_pid, _sid):
        return True

    monkeypatch.setattr(products_router, "soft_delete_product", fake_delete)

    client = _client(seller_id)
    resp = client.delete(f"/api/products/{product_id}", headers={"Authorization": "Bearer test"})
    assert resp.status_code == 204
