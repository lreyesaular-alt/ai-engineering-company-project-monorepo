from .db import synchronized_auth

from datetime import datetime, timezone

from tinydb import Query

from .db import get_db
from .security import hash_password


@synchronized_auth
def create_user(email: str, password: str, role: str = "user"):
    with get_db() as db:

        existing = db.get(Query().email == email)
        if existing:
            return None

        user = {
            "email": email,
            "hashed_password": hash_password(password),
            "is_active": True,
            "role": role,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }

        user_id = db.insert(user)
        user["id"] = user_id
        db.update({"id": user_id}, doc_ids=[user_id])

        return user


@synchronized_auth
def get_user_by_email(email: str):
    with get_db() as db:
        user = db.get(Query().email == email)
        return user


@synchronized_auth
def get_user_by_id(user_id: int):
    with get_db() as db:
        user = db.get(Query().id == user_id)
        return user


@synchronized_auth
def update_user(user_id: int, data: dict):
    with get_db() as db:
        user = db.get(Query().id == user_id)

        if not user:
            return None

        if "password" in data:
            data["hashed_password"] = hash_password(data.pop("password"))

        db.update(data, doc_ids=[user.doc_id])
        updated = db.get(doc_id=user.doc_id)

        return updated


@synchronized_auth
def delete_user(user_id: int):
    with get_db() as db:
        user = db.get(Query().id == user_id)

        if not user:
            return False

        db.remove(doc_ids=[user.doc_id])
        return True
