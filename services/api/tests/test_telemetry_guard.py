from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from services.api.telemetry_guard import TelemetryGuard


def make_client():
    app = FastAPI()

    @app.post("/telemetry/events")
    @app.post("/other")
    async def receive(request: Request):
        return {"size": len(await request.body())}

    app.add_middleware(TelemetryGuard)
    return TestClient(app)


def test_normal_payload():
    with make_client() as client:
        response = client.post("/telemetry/events", content=b"test")
        assert response.status_code == 200
        assert response.json()["size"] == 4


def test_exact_size_limit():
    with make_client() as client:
        response = client.post(
            "/telemetry/events",
            content=b"x" * TelemetryGuard.MAX_BODY,
        )
        assert response.status_code == 200


def test_oversized_payload():
    with make_client() as client:
        response = client.post(
            "/telemetry/events",
            content=b"x" * (TelemetryGuard.MAX_BODY + 1),
        )
        assert response.status_code == 413


def test_rate_limit():
    with make_client() as client:
        for _ in range(TelemetryGuard.MAX_REQUESTS):
            assert client.post("/telemetry/events").status_code == 200

        response = client.post("/telemetry/events")
        assert response.status_code == 429
        assert response.headers["Retry-After"] == "60"


def test_other_routes_unaffected():
    with make_client() as client:
        response = client.post(
            "/other",
            content=b"x" * (TelemetryGuard.MAX_BODY + 1),
        )
        assert response.status_code == 200
