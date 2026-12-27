
import os
from pathlib import Path

from dotenv import dotenv_values
from sqlalchemy import create_engine


def get_database_url() -> str:
    """Resuelve la conexión dando prioridad al entorno."""

    database_url = os.getenv("DATABASE_URL")

    if database_url is None:
        repo_root = Path(__file__).resolve().parents[2]
        env_path = repo_root / "services" / "api" / ".env"

        database_url = dotenv_values(env_path).get(
            "DATABASE_URL"
        )

    if not database_url or not database_url.strip():
        raise RuntimeError(
            "DATABASE_URL no está configurada."
        )

    return database_url.strip()


def get_engine():
    """Crea un motor PostgreSQL para el pipeline."""

    return create_engine(
        get_database_url(),
        echo=False,
        hide_parameters=True,
        connect_args={"connect_timeout": 10},
    )
