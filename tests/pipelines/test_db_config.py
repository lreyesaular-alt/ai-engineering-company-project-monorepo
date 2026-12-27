
from unittest.mock import Mock

import pytest

from data.pipelines import db_config


TEST_URL = (
    "postgresql+psycopg://test_user:test_password"
    "@127.0.0.1:5432/test_database"
)


def test_environment_has_priority(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", TEST_URL)

    dotenv_mock = Mock(
        return_value={"DATABASE_URL": "unused"}
    )
    monkeypatch.setattr(
        db_config, "dotenv_values", dotenv_mock
    )

    assert db_config.get_database_url() == TEST_URL
    dotenv_mock.assert_not_called()


def test_dotenv_fallback(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)

    monkeypatch.setattr(
        db_config,
        "dotenv_values",
        lambda path: {"DATABASE_URL": TEST_URL},
    )

    assert db_config.get_database_url() == TEST_URL


@pytest.mark.parametrize("value", ["", "   "])
def test_empty_environment_is_rejected(monkeypatch, value):
    monkeypatch.setenv("DATABASE_URL", value)

    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        db_config.get_database_url()


def test_missing_configuration_is_rejected(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)

    monkeypatch.setattr(
        db_config,
        "dotenv_values",
        lambda path: {},
    )

    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        db_config.get_database_url()


def test_empty_dotenv_is_rejected(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)

    monkeypatch.setattr(
        db_config,
        "dotenv_values",
        lambda path: {"DATABASE_URL": "   "},
    )

    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        db_config.get_database_url()


def test_database_url_is_trimmed(monkeypatch):
    monkeypatch.setenv(
        "DATABASE_URL", f"  {TEST_URL}  "
    )

    assert db_config.get_database_url() == TEST_URL


def test_engine_configuration(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", TEST_URL)

    engine_mock = Mock()
    monkeypatch.setattr(
        db_config, "create_engine", engine_mock
    )

    result = db_config.get_engine()

    engine_mock.assert_called_once_with(
        TEST_URL,
        echo=False,
        hide_parameters=True,
        connect_args={"connect_timeout": 10},
    )

    assert result is engine_mock.return_value
