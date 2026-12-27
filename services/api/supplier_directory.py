import json
from dataclasses import dataclass
from math import isfinite
from pathlib import Path

from services.api.inventory_rules import (
    get_location,
    get_supplier_category,
)


DB_FILE = (
    Path(__file__).resolve().parents[1]
    / "suppliers"
    / "suppliers.json"
)


class SupplierDirectoryError(Exception):
    pass


class SupplierValidationError(ValueError):
    pass


@dataclass(frozen=True)
class Supplier:
    id: str
    name: str
    country: str
    categories: tuple[str, ...]
    rate_per_unit: float
    currency: str
    status: str


def load_suppliers() -> list[Supplier]:
    try:
        data = json.loads(
            DB_FILE.read_text(encoding="utf-8-sig")
        )

        suppliers = []

        for record in data["_default"].values():
            rate = float(record["rate_per_unit"])

            if not isfinite(rate) or rate <= 0:
                raise ValueError("Invalid supplier rate")

            suppliers.append(
                Supplier(
                    id=str(record["id"]),
                    name=record["name"],
                    country=record["country"],
                    categories=tuple(record["categories"]),
                    rate_per_unit=rate,
                    currency=record["currency"],
                    status=record["status"],
                )
            )

        return suppliers

    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        OverflowError,
    ) as exc:
        raise SupplierDirectoryError(
            "Supplier directory is unavailable or invalid."
        ) from exc


def get_eligible_suppliers(
    location_id: int,
    ingredient_category: str,
) -> list[Supplier]:
    location = get_location(location_id)
    category = get_supplier_category(ingredient_category)

    return [
        supplier
        for supplier in load_suppliers()
        if supplier.status == "active"
        and supplier.country == location.supplier_country
        and supplier.currency == location.currency
        and category in supplier.categories
    ]


def resolve_supplier(
    supplier_name: str,
    location_id: int,
    ingredient_category: str,
    supplier_id: str | None = None,
) -> Supplier:
    normalized_name = supplier_name.strip().casefold()

    eligible = get_eligible_suppliers(
        location_id=location_id,
        ingredient_category=ingredient_category,
    )

    matches = [
        supplier
        for supplier in eligible
        if supplier.name.strip().casefold() == normalized_name
        and (
            supplier_id is None
            or supplier.id == supplier_id
        )
    ]

    if not matches:
        raise SupplierValidationError(
            "Supplier is not authorized for this "
            "location or ingredient category."
        )

    if len(matches) > 1:
        raise SupplierValidationError(
            "Multiple suppliers match the supplied name."
        )

    return matches[0]