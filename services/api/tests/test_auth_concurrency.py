from concurrent.futures import ThreadPoolExecutor

import pytest

from services.api.auth import db, users, profiles, profiles_routes
from services.api.auth.models import ProfileCreate


@pytest.fixture(autouse=True)
def isolated_storage(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_FILE", tmp_path / "auth.json")
    monkeypatch.setattr(profiles, "DB_FILE", tmp_path / "profiles.json")
    monkeypatch.setattr(users, "hash_password", lambda password: "fake-test-hash")


def parallel(function):
    with ThreadPoolExecutor(max_workers=10) as executor:
        return list(executor.map(function, range(20)))


def test_concurrent_unique_users():
    results = parallel(
        lambda i: users.create_user(f"test{i}@example.com", "fake")
    )

    assert all(result is not None for result in results)
    assert len({result["id"] for result in results}) == 20

    with db.get_db() as storage:
        assert len(storage.all()) == 20


def test_concurrent_duplicate_email():
    results = parallel(
        lambda i: users.create_user("same@example.com", "fake")
    )

    assert sum(result is not None for result in results) == 1

    with db.get_db() as storage:
        assert len(storage.all()) == 1


def test_concurrent_profile_upsert():
    results = parallel(
        lambda i: profiles_routes.update_my_profile(
            ProfileCreate(
                name=f"Test {i}",
                phone=None,
                address=None,
            ),
            current_user={"id": 123},
        )
    )

    assert all(result is not None for result in results)

    with profiles.get_profiles_db() as storage:
        records = storage.all()
        assert len(records) == 1
        assert records[0]["user_id"] == 123
