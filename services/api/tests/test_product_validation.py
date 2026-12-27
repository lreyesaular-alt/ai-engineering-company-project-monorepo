from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError

from services.api.schemas import IngredientCreate
from services.api.routers.inventory import create_product


def product_data():
    return {
        "name": "Tomate",
        "sku": "TEST-001",
        "unit": "kg",
        "category": "FRUITS",
        "country": "Colombia",
    }


@pytest.mark.parametrize("field", [
    "name", "sku", "unit", "category", "country",
])
def test_blank_fields(field):
    data = product_data()
    data[field] = "   "

    with pytest.raises(ValidationError):
        IngredientCreate(**data)


@pytest.mark.parametrize("field,limit", [
    ("name", 200),
    ("sku", 128),
    ("unit", 32),
    ("category", 64),
    ("country", 64),
])
def test_field_length(field, limit):
    data = product_data()
    data[field] = "x" * (limit + 1)

    with pytest.raises(ValidationError):
        IngredientCreate(**data)


def test_trim_fields():
    data = product_data()
    data["name"] = "  Tomate  "
    assert IngredientCreate(**data).name == "Tomate"


def test_duplicate_sku():
    db = MagicMock()
    db.exec.return_value.first.return_value = object()

    with pytest.raises(HTTPException) as error:
        create_product(IngredientCreate(**product_data()), db=db)

    assert error.value.status_code == 400
    db.add.assert_not_called()


def test_concurrent_duplicate_conflict():
    db = MagicMock()
    db.exec.return_value.first.side_effect = [None, object()]
    db.commit.side_effect = IntegrityError(
        "INSERT", {}, Exception("duplicate")
    )

    with pytest.raises(HTTPException) as error:
        create_product(IngredientCreate(**product_data()), db=db)

    assert error.value.status_code == 400
    db.rollback.assert_called_once()
    db.refresh.assert_not_called()


def test_other_integrity_conflict():
    db = MagicMock()
    db.exec.return_value.first.return_value = None
    db.commit.side_effect = IntegrityError(
        "INSERT", {}, Exception("conflict")
    )

    with pytest.raises(HTTPException) as error:
        create_product(IngredientCreate(**product_data()), db=db)

    assert error.value.status_code == 409
    db.rollback.assert_called_once()
