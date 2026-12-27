from unittest.mock import patch

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from services.api.auth.models import UserCreate
from services.api.auth.routes import register


@pytest.mark.parametrize("password", [
    "short",
    "a" * 73,
    "\u00e9" * 37,
])
def test_invalid_password(password):
    with pytest.raises(ValidationError):
        UserCreate(email="test@example.com", password=password)


@pytest.mark.parametrize("password", [
    "a" * 72,
    "\u00e9" * 36,
])
def test_valid_password_boundary(password):
    user = UserCreate(email="test@example.com", password=password)
    assert user.password == password


def test_registration_cannot_assign_admin():
    user = UserCreate(
        email="test@example.com",
        password="test-password",
        role="admin",
    )

    assert "role" not in user.model_dump()


def test_concurrent_registration_conflict():
    user = UserCreate(
        email="test@example.com",
        password="test-password",
    )

    with patch(
        "services.api.auth.routes.get_user_by_email",
        return_value=None,
    ), patch(
        "services.api.auth.routes.create_user",
        return_value=None,
    ):
        with pytest.raises(HTTPException) as error:
            register(user)

    assert error.value.status_code == 409
