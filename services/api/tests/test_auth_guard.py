import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from services.api.auth.guard import AuthGuard, RegistrationGuard


@pytest.fixture
def client():
    app = FastAPI()

    @app.post("/auth/login")
    @app.post("/auth/register")
    async def endpoint(request: Request):
        return {"size": len(await request.body())}

    app.add_middleware(AuthGuard)
    app.add_middleware(RegistrationGuard)
    return TestClient(app)


@pytest.mark.parametrize("path", ["/auth/login", "/auth/register"])
def test_rate_limit(client, path):
    for _ in range(10):
        assert client.post(path, json={}).status_code == 200

    response = client.post(path, json={})
    assert response.status_code == 429
    assert response.headers["Retry-After"] == "60"


@pytest.mark.parametrize("path", ["/auth/login", "/auth/register"])
def test_body_limit(client, path):
    assert client.post(path, content=b"x" * 8192).status_code == 200
    assert client.post(path, content=b"x" * 8193).status_code == 413


def test_independent_limits(client):
    for _ in range(10):
        assert client.post("/auth/login", json={}).status_code == 200

    assert client.post("/auth/login", json={}).status_code == 429
    assert client.post("/auth/register", json={}).status_code == 200
