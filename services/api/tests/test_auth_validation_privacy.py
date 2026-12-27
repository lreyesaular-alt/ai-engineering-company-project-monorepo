import pytest
from fastapi.testclient import TestClient
from services.api.main import app


@pytest.mark.parametrize("path", ["/auth/login", "/auth/register"])
def test_password_not_exposed(path):
    password = "fake-sensitive-password-" * 5

    with TestClient(app) as client:
        response = client.post(
            path,
            json={"email": "test@example.com", "password": password},
        )

    assert response.status_code == 422
    assert password not in response.text
    assert response.json() == {
        "detail": "Email or password format is invalid"
    }
