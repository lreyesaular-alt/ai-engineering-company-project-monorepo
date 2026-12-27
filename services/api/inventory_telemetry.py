from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from sqlmodel import Session

from services.api.routers.telemetry import (
    SCHEMA,
    INSERT_TELEMETRY_SQL,
    validate_event,
    event_to_row,
)
from services.api.telemetry_models import TelemetryEvent


INVENTORY_EVENT_TYPES = frozenset(
    {
        "inbound_order_created",
        "outbound_order_created",
        "stock_waste_registered",
        "stock_threshold_triggered",
        "direct_stock_edit_rejected",
        "ingredient_price_variance_detected",
    }
)


def store_inventory_event(
    db: Session,
    event_type: str,
    properties: dict[str, Any],
    user_id: str,
) -> str:
    """
    Store an inventory event using the caller's transaction.

    The caller is responsible for committing or rolling back
    the transaction.
    """

    if event_type not in INVENTORY_EVENT_TYPES:
        raise ValueError(
            f"Unsupported inventory event: {event_type}"
        )

    event = TelemetryEvent(
        eventId=str(uuid4()),
        timestamp=datetime.now(timezone.utc),
        sessionId=None,
        userId=str(user_id),
        requestId=None,
        event_type=event_type,
        schemaVersion=SCHEMA["schemaVersion"],
        properties=properties,
    )

    validate_event(event)

    row = event_to_row(event)
    row["service"] = "brasaland-api"

    result = db.execute(
        INSERT_TELEMETRY_SQL,
        row,
    )

    inserted_id = result.scalar_one_or_none()

    if inserted_id is None:
        raise RuntimeError(
            "Inventory telemetry event was not inserted."
        )

    return str(inserted_id)