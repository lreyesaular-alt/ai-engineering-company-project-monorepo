
from types import SimpleNamespace
from unittest.mock import Mock, patch
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from services.api.auth.dependencies import get_current_user
from services.api.database import get_db
from services.api.routers.tasks import router


MODULE = "services.api.routers.tasks"


@pytest.fixture
def environment():
    app = FastAPI()
    app.include_router(router)

    db = Mock()
    user = {"id": 999, "role": "user", "is_active": True}

    app.dependency_overrides[get_db] = lambda: db

    app.dependency_overrides[get_current_user] = (
        lambda: user
    )

    with TestClient(app) as client:
        yield client, db, app, user


@pytest.mark.parametrize("method", ["POST", "GET"])
def test_authentication_required(environment, method):
    client, db, app, user = environment

    del app.dependency_overrides[get_current_user]

    with patch(f"{MODULE}.register_task") as register:
        with patch(f"{MODULE}.get_owned_task") as lookup:
            if method == "POST":
                response = client.post(
                    "/tasks", json={"seconds": 5}
                )
            else:
                response = client.get(f"/tasks/{uuid4()}")

            assert response.status_code in (401, 403)
            register.assert_not_called()
            lookup.assert_not_called()


@pytest.mark.parametrize("seconds", [1, 5, 30])
def test_create_task(environment, seconds):
    client, db, app, user = environment

    calls = Mock()

    with patch(f"{MODULE}.register_task") as register:
        with patch(
            f"{MODULE}.test_async_task.apply_async"
        ) as publish:
            calls.attach_mock(register, "register")
            calls.attach_mock(publish, "publish")

            response = client.post(
                "/tasks", json={"seconds": seconds}
            )

            assert response.status_code == 202

            task_id = response.json()["task_id"]

            register.assert_called_once_with(
                db=db,
                task_id=UUID(task_id),
                owner_id="999",
                task_name="brasaland.test_async_task",
            )

            publish.assert_called_once_with(
                args=[seconds],
                task_id=task_id,
            )

            assert [
                call[0] for call in calls.mock_calls
            ] == ["register", "publish"]


def test_default_duration(environment):
    client, db, app, user = environment

    with patch(f"{MODULE}.register_task"):
        with patch(
            f"{MODULE}.test_async_task.apply_async"
        ) as publish:
            response = client.post("/tasks", json={})

            assert response.status_code == 202
            assert publish.call_args.kwargs["args"] == [5]


@pytest.mark.parametrize(
    "seconds", [0, -1, 31, 100, "abc", 1.5]
)
def test_invalid_duration(environment, seconds):
    client, db, app, user = environment

    with patch(f"{MODULE}.register_task") as register:
        with patch(
            f"{MODULE}.test_async_task.apply_async"
        ) as publish:
            response = client.post(
                "/tasks", json={"seconds": seconds}
            )

            assert response.status_code == 422
            register.assert_not_called()
            publish.assert_not_called()


def test_registration_failure(environment):
    client, db, app, user = environment

    with patch(
        f"{MODULE}.register_task",
        side_effect=RuntimeError("internal_secret"),
    ):
        with patch(
            f"{MODULE}.test_async_task.apply_async"
        ) as publish:
            response = client.post(
                "/tasks", json={"seconds": 5}
            )

            assert response.status_code == 503
            assert "internal_secret" not in response.text

            db.rollback.assert_called_once()
            publish.assert_not_called()


def test_publication_failure(environment):
    client, db, app, user = environment

    with patch(f"{MODULE}.register_task") as register:
        with patch(
            f"{MODULE}.test_async_task.apply_async",
            side_effect=ConnectionError("internal_secret"),
        ):
            response = client.post(
                "/tasks", json={"seconds": 5}
            )

            assert response.status_code == 503
            assert "internal_secret" not in response.text

            register.assert_called_once()


@pytest.mark.parametrize(
    "celery_state,expected",
    [
        ("PENDING", "pending"),
        ("STARTED", "started"),
        ("SUCCESS", "success"),
        ("FAILURE", "failure"),
        ("RETRY", "pending"),
        ("REVOKED", "revoked"),
    ],
)
def test_task_states(environment, celery_state, expected):
    client, db, app, user = environment
    task_id = uuid4()

    task = SimpleNamespace(
        state=celery_state,
        result={"seconds": 5},
    )

    if celery_state == "FAILURE":
        task.result = ValueError("internal_secret")

    with patch(
        f"{MODULE}.get_owned_task",
        return_value=object(),
    ) as lookup:
        with patch(
            f"{MODULE}.AsyncResult",
            return_value=task,
        ):
            response = client.get(f"/tasks/{task_id}")

            assert response.status_code == 200

            body = response.json()

            assert body["task_id"] == str(task_id)
            assert body["status"] == expected

            lookup.assert_called_once_with(
                db=db,
                task_id=task_id,
                owner_id="999",
            )

            if celery_state == "SUCCESS":
                assert body["result"] == {"seconds": 5}
            elif celery_state == "FAILURE":
                assert body["error"] == (
                    "La tarea no pudo completarse."
                )
                assert "internal_secret" not in response.text
                assert "result" not in body
            else:
                assert "result" not in body
                assert "error" not in body


@pytest.mark.parametrize("owner_id", [999, 998])
def test_task_not_found(environment, owner_id):
    client, db, app, user = environment

    user["id"] = owner_id

    with patch(
        f"{MODULE}.get_owned_task",
        return_value=None,
    ):
        with patch(f"{MODULE}.AsyncResult") as redis:
            response = client.get(f"/tasks/{uuid4()}")

            assert response.status_code == 404
            assert response.json() == {
                "detail": "Tarea no encontrada."
            }

            redis.assert_not_called()


def test_invalid_task_id(environment):
    client, db, app, user = environment

    with patch(f"{MODULE}.get_owned_task") as lookup:
        response = client.get("/tasks/invalid-id")

        assert response.status_code == 422
        lookup.assert_not_called()


def test_database_lookup_failure(environment):
    client, db, app, user = environment

    with patch(
        f"{MODULE}.get_owned_task",
        side_effect=RuntimeError("internal_secret"),
    ):
        with patch(f"{MODULE}.AsyncResult") as redis:
            response = client.get(f"/tasks/{uuid4()}")

            assert response.status_code == 503
            assert "internal_secret" not in response.text

            redis.assert_not_called()


def test_redis_lookup_failure(environment):
    client, db, app, user = environment

    with patch(
        f"{MODULE}.get_owned_task",
        return_value=object(),
    ):
        with patch(
            f"{MODULE}.AsyncResult",
            side_effect=ConnectionError("internal_secret"),
        ):
            response = client.get(f"/tasks/{uuid4()}")

            assert response.status_code == 503
            assert "internal_secret" not in response.text
