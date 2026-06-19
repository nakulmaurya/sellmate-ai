from uuid import uuid4

from fastapi.testclient import TestClient

from config import settings
from main import create_app


def test_set_seller_status_requires_admin_secret() -> None:
    client = TestClient(create_app())
    resp = client.patch(f"/api/admin/sellers/{uuid4()}/status", json={"is_active": True})
    assert resp.status_code == 501  # ADMIN_SECRET not configured


def test_set_seller_status_rejects_wrong_secret(monkeypatch) -> None:
    monkeypatch.setattr(settings, "admin_secret", "supersecret")
    client = TestClient(create_app())
    resp = client.patch(
        f"/api/admin/sellers/{uuid4()}/status",
        json={"is_active": True},
        headers={"Authorization": "Bearer wrong"},
    )
    assert resp.status_code == 403


def test_set_seller_status_rejects_invalid_uuid(monkeypatch) -> None:
    monkeypatch.setattr(settings, "admin_secret", "supersecret")
    client = TestClient(create_app())
    resp = client.patch(
        "/api/admin/sellers/not-a-uuid/status",
        json={"is_active": True},
        headers={"Authorization": "Bearer supersecret"},
    )
    assert resp.status_code == 400
