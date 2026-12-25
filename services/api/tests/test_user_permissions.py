from fastapi import FastAPI
from fastapi.testclient import TestClient
from tinydb import TinyDB
from tinydb.storages import MemoryStorage

from services.api.auth.dependencies import get_current_user
from services.api.auth import users_routes
from services.api.auth.dependencies import require_admin
from services.reporting import router as reporting_router


def test_user_permissions(monkeypatch):
    app = FastAPI()
    app.include_router(users_routes.router)

    user = {
        "id": 999,
        "email": "test@example.com",
        "is_active": True,
        "role": "user",
        "created_at": "2026-12-25T00:00:00Z",
        "hashed_password": "fake-hash",
    }

    def fake_db():
        db = TinyDB(storage=MemoryStorage)
        db.insert(user)
        return db

    monkeypatch.setattr(users_routes, "get_db", fake_db)

    with TestClient(app) as client:
        assert client.get("/users/").status_code in (401, 403)

        app.dependency_overrides[get_current_user] = lambda: user

        assert client.get("/users/me").status_code == 200
        assert client.get("/users/").status_code == 403

        app.dependency_overrides[get_current_user] = lambda: {
            **user, "role": "admin"
        }

        response = client.get("/users/")
        assert response.status_code == 200
        assert len(response.json()) == 1
        assert "hashed_password" not in response.json()[0]


def test_shared_admin_dependency():
    assert reporting_router.require_admin is require_admin
