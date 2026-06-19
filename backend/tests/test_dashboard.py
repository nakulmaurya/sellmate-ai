from uuid import uuid4

from fastapi.testclient import TestClient

from core.auth import get_current_seller
from main import create_app
import routers.dashboard as dash_router


def _fake_seller(seller_id):
    async def fake():
        return {"id": seller_id, "name": "Test", "is_active": True}
    return fake


def _client(seller_id):
    app = create_app()
    app.dependency_overrides[get_current_seller] = _fake_seller(seller_id)
    return TestClient(app)


def test_analytics(monkeypatch) -> None:
    seller_id = uuid4()

    async def fake_analytics(_sid, period_start=None, period_end=None):
        return {
            "total_conversations": 10,
            "active_conversations": 5,
            "total_leads": 8,
            "won_leads": 3,
            "total_revenue": 15000.0,
            "paused_conversations": 2,
        }

    monkeypatch.setattr(dash_router, "get_analytics_summary", fake_analytics)

    client = _client(seller_id)
    resp = client.get("/api/dashboard/analytics", headers={"Authorization": "Bearer test"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_conversations"] == 10
    assert data["total_revenue"] == 15000.0


def test_list_leads_grouped(monkeypatch) -> None:
    seller_id = uuid4()

    async def fake_grouped(_sid):
        return [{"stage": "NEW", "count": 2, "leads": []}]

    monkeypatch.setattr(dash_router, "list_leads_grouped", fake_grouped)

    client = _client(seller_id)
    resp = client.get("/api/dashboard/leads", headers={"Authorization": "Bearer test"})
    assert resp.status_code == 200
    assert "grouped" in resp.json()


def test_list_leads_filtered(monkeypatch) -> None:
    seller_id = uuid4()

    async def fake_list(_sid, page=1, per_page=20, stage=None):
        return [], 0

    monkeypatch.setattr(dash_router, "list_leads", fake_list)

    client = _client(seller_id)
    resp = client.get("/api/dashboard/leads?stage=WON", headers={"Authorization": "Bearer test"})
    assert resp.status_code == 200
    assert resp.json()["items"] == []


def test_update_lead_stage(monkeypatch) -> None:
    seller_id = uuid4()
    lead_id = uuid4()

    async def fake_update(_lid, _sid, stage, lost_reason=None, changed_by=None):
        return {"id": lead_id, "stage": stage, "lost_reason": lost_reason}

    monkeypatch.setattr(dash_router, "update_lead_stage", fake_update)

    client = _client(seller_id)
    resp = client.patch(f"/api/dashboard/leads/{lead_id}/stage?stage=WON", headers={"Authorization": "Bearer test"})
    assert resp.status_code == 200
    assert resp.json()["stage"] == "WON"


def test_list_payments(monkeypatch) -> None:
    seller_id = uuid4()

    async def fake_list(_sid, page=1, per_page=20, status=None):
        return [{"id": str(uuid4()), "amount": 1000, "status": "PENDING"}], 1

    monkeypatch.setattr(dash_router, "list_payments", fake_list)

    client = _client(seller_id)
    resp = client.get("/api/dashboard/payments", headers={"Authorization": "Bearer test"})
    assert resp.status_code == 200
    assert resp.json()["total"] == 1


def test_create_payment(monkeypatch) -> None:
    seller_id = uuid4()
    conv_id = uuid4()
    payment_id = uuid4()

    async def fake_create(_sid, _cid, amount, method="UPI", reference_id=None, payment_link=None):
        return {"id": payment_id, "amount": amount, "status": "PENDING"}

    monkeypatch.setattr(dash_router, "create_payment", fake_create)

    client = _client(seller_id)
    resp = client.post(
        f"/api/dashboard/payments?conversation_id={conv_id}&amount=5000",
        headers={"Authorization": "Bearer test"},
    )
    assert resp.status_code == 201
    assert resp.json()["amount"] == 5000


def test_update_payment_status(monkeypatch) -> None:
    seller_id = uuid4()
    payment_id = uuid4()

    async def fake_update(_pid, _sid, status, verified_by=None):
        return {"id": _pid, "status": status}

    monkeypatch.setattr(dash_router, "update_payment_status", fake_update)

    client = _client(seller_id)
    resp = client.patch(
        f"/api/dashboard/payments/{payment_id}/status?status=VERIFIED",
        headers={"Authorization": "Bearer test"},
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "VERIFIED"
