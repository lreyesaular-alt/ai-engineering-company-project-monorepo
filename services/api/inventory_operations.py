from decimal import Decimal
from math import isfinite
from typing import Any

from sqlmodel import Session, select

from services.api.inventory_rules import (
    InventoryLocation,
    get_location,
)
from services.api.inventory_telemetry import store_inventory_event
from services.api.models import (
    Ingredient,
    IngredientPriceRecord,
    InventoryThreshold,
)
from services.api.supplier_directory import (
    Supplier,
    resolve_supplier,
)


PRICE_VARIANCE_THRESHOLD = Decimal("10")

WASTE_REASONS = frozenset(
    {
        "expired",
        "kitchen_error",
        "theft_suspected",
    }
)


def calculate_total_cost(
    quantity: float,
    unit_price: float,
) -> float:

    if not isfinite(quantity) or quantity <= 0:
        raise ValueError("Quantity must be positive and finite.")

    if not isfinite(unit_price) or unit_price <= 0:
        raise ValueError("Unit price must be positive and finite.")

    total = (
        Decimal(str(quantity))
        * Decimal(str(unit_price))
    )

    result = float(total)

    if not isfinite(result):
        raise ValueError("Total cost exceeds the supported range.")

    return result


def validate_purchase(
    ingredient: Ingredient,
    location_id: int,
    supplier_name: str,
    supplier_id: str | None,
    unit_price: float | None,
    currency: str | None,
) -> tuple[InventoryLocation, Supplier]:

    location = get_location(location_id)

    if unit_price is None:
        raise ValueError("Purchase unit price is required.")

    if not isfinite(unit_price) or unit_price <= 0:
        raise ValueError("Unit price must be positive and finite.")

    if currency != location.currency:
        raise ValueError(
            f"Currency must be {location.currency} "
            f"for location {location.code}."
        )

    supplier = resolve_supplier(
        supplier_name=supplier_name,
        location_id=location_id,
        ingredient_category=ingredient.category,
        supplier_id=supplier_id,
    )

    return location, supplier


def build_event_properties(
    ingredient: Ingredient,
    location_id: int,
) -> dict[str, Any]:

    location = get_location(location_id)

    return {
        "location_id": location.code,
        "country": location.country,
        "product_id": str(ingredient.id),
        "product_category": ingredient.category,
    }


def register_purchase_price(
    db: Session,
    ingredient: Ingredient,
    location_id: int,
    supplier_id: str,
    unit_price: float,
    currency: str,
    user_id: str,
) -> None:

    previous = db.exec(
        select(IngredientPriceRecord)
        .where(
            IngredientPriceRecord.ingredient_id == ingredient.id,
            IngredientPriceRecord.supplier_id == supplier_id,
            IngredientPriceRecord.location_id == location_id,
            IngredientPriceRecord.currency == currency,
        )
        .order_by(
            IngredientPriceRecord.created_at.desc(),
            IngredientPriceRecord.id.desc(),
        )
    ).first()

    record = IngredientPriceRecord(
        ingredient_id=ingredient.id,
        supplier_id=supplier_id,
        unit_price=unit_price,
        currency=currency,
        location_id=location_id,
    )

    db.add(record)

    if previous is None:
        return

    if (
        not isfinite(previous.unit_price)
        or previous.unit_price <= 0
    ):
        raise ValueError("Invalid historical purchase price.")

    old_price = Decimal(str(previous.unit_price))
    new_price = Decimal(str(unit_price))

    variance = (
        (new_price - old_price)
        / old_price
        * Decimal("100")
    )

    if abs(variance) <= PRICE_VARIANCE_THRESHOLD:
        return

    variance_value = float(variance)

    if not isfinite(variance_value):
        raise ValueError("Price variance exceeds supported range.")

    properties = build_event_properties(
        ingredient,
        location_id,
    )

    properties.update(
        {
            "currency": currency,
            "previous_price": previous.unit_price,
            "new_price": unit_price,
            "variance_percentage": variance_value,
            "supplier_id": supplier_id,
        }
    )

    store_inventory_event(
        db=db,
        event_type="ingredient_price_variance_detected",
        properties=properties,
        user_id=user_id,
    )


def check_stock_threshold(
    db: Session,
    ingredient: Ingredient,
    location_id: int,
    previous_stock: float,
    current_stock: float,
    user_id: str,
) -> None:

    threshold = db.exec(
        select(InventoryThreshold).where(
            InventoryThreshold.ingredient_id == ingredient.id,
            InventoryThreshold.location_id == location_id,
        )
    ).first()

    if threshold is None:
        return

    threshold_quantity = threshold.threshold_quantity

    if not isfinite(threshold_quantity) or threshold_quantity < 0:
        raise ValueError("Invalid inventory threshold.")

    crossed_threshold = (
        previous_stock > threshold_quantity
        and current_stock <= threshold_quantity
    )

    if not crossed_threshold:
        return

    properties = build_event_properties(
        ingredient,
        location_id,
    )

    properties.update(
        {
            "quantity": current_stock,
            "unit": ingredient.unit,
            "threshold_quantity": threshold_quantity,
        }
    )

    store_inventory_event(
        db=db,
        event_type="stock_threshold_triggered",
        properties=properties,
        user_id=user_id,
    )


def validate_waste_reason(
    reason: str,
    waste_reason: str | None,
) -> None:

    if reason not in {"consumption", "waste"}:
        raise ValueError("Invalid outbound order reason.")

    if reason == "waste":
        if waste_reason not in WASTE_REASONS:
            raise ValueError(
                "Waste reason must be expired, "
                "kitchen_error or theft_suspected."
            )

    elif waste_reason is not None:
        raise ValueError(
            "Waste reason is only allowed for waste orders."
        )