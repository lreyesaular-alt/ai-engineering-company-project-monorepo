from fastapi.testclient import TestClient

from services.api.main import app


def test_summary_requires_authentication():
    with TestClient(app) as client:
        response = client.get("/api/incidents/summary")
        assert response.status_code == 401


def test_summary_rejects_invalid_token():
    with TestClient(app) as client:
        response = client.get(
            "/api/incidents/summary",
            headers={"Authorization": "Bearer invalid-test-token"},
        )
        assert response.status_code == 401


def test_health_remains_public():
    with TestClient(app) as client:
        response = client.get("/api/health")
        assert response.status_code == 200
