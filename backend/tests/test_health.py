from fastapi.testclient import TestClient

from main import create_app


def test_health_without_database_url_returns_ok() -> None:
    client = TestClient(create_app())

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "db": "not_configured"}
    assert "x-request-id" in response.headers
