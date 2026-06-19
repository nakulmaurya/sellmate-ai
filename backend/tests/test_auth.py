from uuid import uuid4

from fastapi.testclient import TestClient

import core.auth
from core.auth import create_token, decode_token, hash_password, verify_password
from main import create_app
import routers.auth as auth_router


def test_hash_and_verify_password() -> None:
    pwd = "secret123"
    stored = hash_password(pwd)
    assert verify_password(pwd, stored)
    assert not verify_password("wrong", stored)


def test_create_and_decode_token(monkeypatch) -> None:
    from config import settings
    monkeypatch.setattr(settings, "jwt_secret", "test-secret")
    seller_id = uuid4()
    token = create_token(seller_id)
    decoded = decode_token(token)
    assert decoded == seller_id


def test_decode_invalid_token_returns_none() -> None:
    assert decode_token("invalid-token") is None


def test_register_creates_seller_and_returns_token(monkeypatch) -> None:
    seller_id = uuid4()

    async def fake_get_by_email(_email):
        return None

    async def fake_create(name, email, pwd_hash):
        return {"id": seller_id, "name": name, "email": email}

    monkeypatch.setattr(auth_router, "get_seller_by_email", fake_get_by_email)
    monkeypatch.setattr(auth_router, "create_seller", fake_create)
    monkeypatch.setattr(auth_router, "hash_password", lambda p: "hashed:" + p)

    from config import settings
    monkeypatch.setattr(settings, "jwt_secret", "test-secret")

    client = TestClient(create_app())
    resp = client.post("/api/auth/register", json={"name": "Test", "email": "test@test.com", "password": "secret123"})
    assert resp.status_code == 200
    data = resp.json()
    assert "token" in data
    assert data["seller"]["email"] == "test@test.com"


def test_register_rejects_duplicate_email(monkeypatch) -> None:
    async def fake_get_by_email(_email):
        return {"id": uuid4(), "email": _email}

    monkeypatch.setattr(auth_router, "get_seller_by_email", fake_get_by_email)

    client = TestClient(create_app())
    resp = client.post("/api/auth/register", json={"name": "Test", "email": "dup@test.com", "password": "secret123"})
    assert resp.status_code == 409


def test_login_returns_token(monkeypatch) -> None:
    seller_id = uuid4()
    stored = hash_password("correct")

    async def fake_get_by_email(_email):
        return {"id": seller_id, "password_hash": stored, "name": "Test", "email": _email, "is_active": True}

    async def fake_update_login(_sid):
        pass

    monkeypatch.setattr(auth_router, "get_seller_by_email", fake_get_by_email)
    monkeypatch.setattr(auth_router, "update_seller_login", fake_update_login)

    from config import settings
    monkeypatch.setattr(settings, "jwt_secret", "test-secret")

    client = TestClient(create_app())
    resp = client.post("/api/auth/login", json={"email": "test@test.com", "password": "correct"})
    assert resp.status_code == 200
    assert "token" in resp.json()


def test_login_rejects_wrong_password(monkeypatch) -> None:
    stored = hash_password("correct")

    async def fake_get_by_email(_email):
        return {"id": uuid4(), "password_hash": stored, "name": "Test", "email": _email}

    monkeypatch.setattr(auth_router, "get_seller_by_email", fake_get_by_email)

    client = TestClient(create_app())
    resp = client.post("/api/auth/login", json={"email": "test@test.com", "password": "wrong"})
    assert resp.status_code == 401


def test_me_requires_token(monkeypatch) -> None:
    client = TestClient(create_app())
    resp = client.get("/api/auth/me")
    assert resp.status_code == 401


def test_me_with_valid_token(monkeypatch) -> None:
    seller_id = uuid4()

    from config import settings
    monkeypatch.setattr(settings, "jwt_secret", "test-secret")

    async def fake_get_by_id(_sid):
        return {"id": seller_id, "name": "Test", "email": "test@test.com", "is_active": True}

    monkeypatch.setattr(core.auth, "get_seller_by_id", fake_get_by_id)

    token = create_token(seller_id)
    client = TestClient(create_app())
    resp = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    assert resp.json()["email"] == "test@test.com"
