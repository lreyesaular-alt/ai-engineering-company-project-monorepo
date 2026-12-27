
from unittest.mock import Mock, patch
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from services.api.auth.dependencies import get_current_user
from services.api.database import get_db
from services.api.routers.incident_analysis import router


MODULE = "services.api.routers.incident_analysis"
ENDPOINT = "/api/incidents/analyze"
MAX_SIZE = 10 * 1024 * 1024


@pytest.fixture
def environment(tmp_path):
    app = FastAPI()
    app.include_router(router)

    db = Mock()
    user = {"id": 999, "role": "user", "is_active": True}

    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_current_user] = lambda: user

    upload_dir = tmp_path / "uploads"

    with patch(f"{MODULE}.UPLOAD_DIR", upload_dir), patch("services.async_storage.UPLOAD_DIR", upload_dir):
        with patch(
            f"{MODULE}.get_upload_path",
            side_effect=lambda task_id: (
                upload_dir / f"{task_id.hex}.csv"
            ),
        ):
            with patch(f"{MODULE}.register_task") as register:
                with patch(
                    f"{MODULE}.analyze_incidents_csv_task.apply_async"
                ) as publish:
                    with TestClient(app) as client:
                        yield (
                            client,
                            app,
                            db,
                            upload_dir,
                            register,
                            publish,
                        )


def upload(client, filename, contents):
    return client.post(
        ENDPOINT,
        files={"file": (filename, contents, "text/csv")},
    )


def test_authentication_required(environment):
    client, app, db, folder, register, publish = environment

    del app.dependency_overrides[get_current_user]

    response = upload(client, "test.csv", b"test")

    assert response.status_code in (401, 403)
    register.assert_not_called()
    publish.assert_not_called()
    assert not list(folder.glob("*.csv"))


def test_missing_file(environment):
    client, app, db, folder, register, publish = environment

    response = client.post(ENDPOINT)

    assert response.status_code == 422
    register.assert_not_called()
    publish.assert_not_called()


@pytest.mark.parametrize(
    "filename", ["test.txt", "test.pdf", "test.csv.exe"]
)
def test_invalid_extension(environment, filename):
    client, app, db, folder, register, publish = environment

    response = upload(client, filename, b"test")

    assert response.status_code == 400
    register.assert_not_called()
    publish.assert_not_called()
    assert not list(folder.glob("*.csv"))


def test_empty_file(environment):
    client, app, db, folder, register, publish = environment

    response = upload(client, "test.csv", b"")

    assert response.status_code == 400
    register.assert_not_called()
    publish.assert_not_called()
    assert not list(folder.glob("*.csv"))


def test_oversized_file(environment):
    client, app, db, folder, register, publish = environment

    response = upload(
        client, "test.csv", b"x" * (MAX_SIZE + 1)
    )

    assert response.status_code == 413
    register.assert_not_called()
    publish.assert_not_called()
    assert not list(folder.glob("*.csv"))


@pytest.mark.parametrize(
    "filename", ["test.csv", "TEST.CSV", "../../test.csv"]
)
def test_valid_upload(environment, filename):
    client, app, db, folder, register, publish = environment

    contents = b"category,status\nSUPPLY,OPEN\n"

    calls = Mock()
    calls.attach_mock(register, "register")
    calls.attach_mock(publish, "publish")

    response = upload(client, filename, contents)

    assert response.status_code == 202

    task_id = UUID(response.json()["task_id"])
    path = folder / f"{task_id.hex}.csv"

    assert path.exists()
    assert path.read_bytes() == contents
    assert path.parent == folder

    register.assert_called_once_with(
        db=db,
        task_id=task_id,
        owner_id="999",
        task_name="brasaland.analyze_incidents_csv",
    )

    publish.assert_called_once_with(
        args=[str(path)],
        task_id=str(task_id),
    )

    assert [
        call[0] for call in calls.mock_calls
    ] == ["register", "publish"]


def test_exact_size_limit(environment):
    client, app, db, folder, register, publish = environment

    response = upload(
        client, "test.csv", b"x" * MAX_SIZE
    )

    assert response.status_code == 202

    task_id = UUID(response.json()["task_id"])
    path = folder / f"{task_id.hex}.csv"

    assert path.stat().st_size == MAX_SIZE


def test_registration_failure(environment):
    client, app, db, folder, register, publish = environment

    register.side_effect = RuntimeError("internal_secret")

    response = upload(client, "test.csv", b"test")

    assert response.status_code == 503
    assert "internal_secret" not in response.text

    db.rollback.assert_called_once()
    publish.assert_not_called()
    assert not list(folder.glob("*.csv"))


def test_publication_failure(environment):
    client, app, db, folder, register, publish = environment

    publish.side_effect = ConnectionError("internal_secret")

    response = upload(client, "test.csv", b"test")

    assert response.status_code == 503
    assert "internal_secret" not in response.text

    register.assert_called_once()
    publish.assert_called_once()

    task_id = UUID(publish.call_args.kwargs["task_id"])
    path = folder / f"{task_id.hex}.csv"

    assert path.exists()
    assert path.read_bytes() == b"test"


def test_existing_file_is_not_overwritten(environment):
    client, app, db, folder, register, publish = environment

    task_id = uuid4()

    folder.mkdir(parents=True, exist_ok=True)

    path = folder / f"{task_id.hex}.csv"
    path.write_bytes(b"original")

    with patch(f"{MODULE}.uuid4", return_value=task_id):
        response = upload(client, "test.csv", b"replacement")

    assert response.status_code == 503
    assert path.read_bytes() == b"original"

    register.assert_not_called()
    publish.assert_not_called()
