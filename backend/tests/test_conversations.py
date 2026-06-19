from uuid import uuid4

from fastapi.testclient import TestClient

from core.auth import get_current_seller
from main import create_app
import routers.conversations as conv_router


def _fake_seller(seller_id):
    async def fake():
        return {"id": seller_id, "name": "Test", "is_active": True}
    return fake


def _client(seller_id):
    app = create_app()
    app.dependency_overrides[get_current_seller] = _fake_seller(seller_id)
    return TestClient(app)


def test_list_conversations_empty(monkeypatch) -> None:
    seller_id = uuid4()

    async def fake_list(_sid, page=1, per_page=20, state=None, ai_paused=None):
        return [], 0

    monkeypatch.setattr(conv_router, "list_conversations", fake_list)

    client = _client(seller_id)
    resp = client.get("/api/conversations", headers={"Authorization": "Bearer test"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["items"] == []
    assert data["total"] == 0


def test_get_conversation_not_found(monkeypatch) -> None:
    seller_id = uuid4()
    conv_id = uuid4()

    async def fake_get(_cid, _sid):
        return None

    monkeypatch.setattr(conv_router, "get_conversation", fake_get)

    client = _client(seller_id)
    resp = client.get(f"/api/conversations/{conv_id}", headers={"Authorization": "Bearer test"})
    assert resp.status_code == 404


def test_get_conversation_ok(monkeypatch) -> None:
    seller_id = uuid4()
    conv_id = uuid4()

    async def fake_get(_cid, _sid):
        return {"id": conv_id, "seller_id": seller_id, "state": "BROWSING"}

    monkeypatch.setattr(conv_router, "get_conversation", fake_get)

    client = _client(seller_id)
    resp = client.get(f"/api/conversations/{conv_id}", headers={"Authorization": "Bearer test"})
    assert resp.status_code == 200
    assert resp.json()["state"] == "BROWSING"


def test_takeover_conversation(monkeypatch) -> None:
    seller_id = uuid4()
    conv_id = uuid4()
    actions = []

    async def fake_takeover(_cid, _sid, notes=""):
        actions.append(("takeover", notes))
        return True

    async def fake_append(*args):
        actions.append(("append", args))

    monkeypatch.setattr(conv_router, "takeover_conversation", fake_takeover)
    monkeypatch.setattr(conv_router, "append_message", fake_append)

    client = _client(seller_id)
    resp = client.post(f"/api/conversations/{conv_id}/takeover?notes=urgent", headers={"Authorization": "Bearer test"})
    assert resp.status_code == 200
    assert resp.json()["status"] == "taken_over"


def test_resume_conversation(monkeypatch) -> None:
    seller_id = uuid4()
    conv_id = uuid4()
    actions = []

    async def fake_resume(_cid, _sid):
        actions.append("resume")
        return True

    async def fake_append(*args):
        actions.append(("append", args))

    monkeypatch.setattr(conv_router, "resume_conversation", fake_resume)
    monkeypatch.setattr(conv_router, "append_message", fake_append)

    client = _client(seller_id)
    resp = client.post(f"/api/conversations/{conv_id}/resume", headers={"Authorization": "Bearer test"})
    assert resp.status_code == 200
    assert resp.json()["status"] == "resumed"


def test_manual_reply(monkeypatch) -> None:
    seller_id = uuid4()
    conv_id = uuid4()

    async def fake_get(_cid, _sid):
        return {"id": conv_id, "seller_id": seller_id}

    async def fake_append(*args):
        pass

    monkeypatch.setattr(conv_router, "get_conversation", fake_get)
    monkeypatch.setattr(conv_router, "append_message", fake_append)

    client = _client(seller_id)
    resp = client.post(f"/api/conversations/{conv_id}/manual-reply?text=Hello%20customer", headers={"Authorization": "Bearer test"})
    assert resp.status_code == 200
    assert resp.json()["status"] == "sent"
