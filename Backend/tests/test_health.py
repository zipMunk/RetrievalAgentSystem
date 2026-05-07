"""Health endpoint tests."""

from fastapi.testclient import TestClient

from app.main import app


def test_health() -> None:
    """Health endpoint returns service status."""

    client = TestClient(app)
    response = client.get("/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "healthy"
    assert "service" in payload
    assert "env" in payload
