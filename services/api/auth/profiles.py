from .db import synchronized_auth

from tinydb import TinyDB, Query

from .db import AUTH_DATA_DIR

DB_FILE = AUTH_DATA_DIR / "profiles.json"


def get_profiles_db():
    DB_FILE.parent.mkdir(parents=True, exist_ok=True)
    return TinyDB(DB_FILE)


@synchronized_auth
def get_profile_by_user_id(user_id: int):
    with get_profiles_db() as db:
        profile = db.get(Query().user_id == user_id)
        return profile


@synchronized_auth
def create_profile(user_id: int, name: str, phone: str | None = None, address: str | None = None):
    with get_profiles_db() as db:

        profile = {
            "user_id": user_id,
            "name": name,
            "phone": phone,
            "address": address,
        }

        profile_id = db.insert(profile)
        profile["id"] = profile_id
        db.update({"id": profile_id}, doc_ids=[profile_id])

        return profile


@synchronized_auth
def update_profile(user_id: int, data: dict):
    with get_profiles_db() as db:
        profile = db.get(Query().user_id == user_id)

        if not profile:
            return None

        db.update(data, doc_ids=[profile.doc_id])
        updated = db.get(doc_id=profile.doc_id)

        return updated
