import os
from pathlib import Path

from tinydb import TinyDB

BASE_DIR = Path(__file__).resolve().parents[3]

AUTH_DATA_DIR = Path(
    os.getenv("AUTH_DATA_DIR")
    or BASE_DIR / "services" / "api" / "auth"
).resolve()

DB_FILE = AUTH_DATA_DIR / "auth.json"


def get_db():
    DB_FILE.parent.mkdir(parents=True, exist_ok=True)
    return TinyDB(DB_FILE)
