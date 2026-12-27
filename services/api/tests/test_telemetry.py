import json
from unittest.mock import MagicMock, patch
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError

from services.api.routers.telemetry import router


app = FastAPI()
app.include_router(router)

client = TestClient(app)


def valid_event():
    return {
        "eventId": str(uuid4()),
        "timestamp": "2026-11-11T12:00:00Z",
        "sessionId": None,
        "userId": None,
        "event_type": "page_viewed",
        "schemaVersion": "1.0.0",
        "requestId": None,
        "properties": {
            "page_id": "dashboard",
            "page_section": "inventory",
        },
    }


@pytest.fixture(autouse=True)
def mock_telemetry_database():

    connection = MagicMock()
    transaction = MagicMock()

    transaction.__enter__.return_value = connection
    transaction.__exit__.return_value = False

    stored_ids = set()

    def simulate_insert(statement, row):

        result = MagicMock()
        event_id = row["id"]

        if event_id in stored_ids:
            result.scalar_one_or_none.return_value = None

        else:
            stored_ids.add(event_id)
            result.scalar_one_or_none.return_value = event_id

        return result

    connection.execute.side_effect = simulate_insert

    with patch(
        "services.api.routers.telemetry.engine.begin",
        return_value=transaction,
    ) as begin:

        yield begin, connection, stored_ids


def test_telemetry_accepts_valid_event(
    mock_telemetry_database,
):

    begin, connection, stored_ids = mock_telemetry_database

    event = valid_event()

    response = client.post(
        "/telemetry/events",
        json={"events": [event]},
    )

    assert response.status_code == 200

    assert response.json() == {
        "received": 1,
        "stored": 1,
        "rejected": 0,
        "duplicates": 0,
    }

    begin.assert_called_once()
    connection.execute.assert_called_once()

    row = connection.execute.call_args.args[1]

    assert row["id"] == event["eventId"]
    assert row["service"] == "brasaland-backoffice"
    assert row["event_type"] == "page_viewed"
    assert row["level"] == "info"
    assert len(stored_ids) == 1


def test_telemetry_accepts_batch(
    mock_telemetry_database,
):

    begin, connection, stored_ids = mock_telemetry_database

    response = client.post(
        "/telemetry/events",
        json={"events": [valid_event(), valid_event()]},
    )

    assert response.status_code == 200

    assert response.json() == {
        "received": 2,
        "stored": 2,
        "rejected": 0,
        "duplicates": 0,
    }

    begin.assert_called_once()
    assert connection.execute.call_count == 2
    assert len(stored_ids) == 2


@pytest.mark.parametrize(
    "change",
    [
        lambda event: event.pop("eventId"),
        lambda event: event.pop("userId"),
        lambda event: event.update(
            event_type="unknown_event"
        ),
        lambda event: event["properties"].update(
            email="test@example.com"
        ),
        lambda event: event["properties"].pop("page_id"),
        lambda event: event.update(
            schemaVersion="2.0.0"
        ),
        lambda event: event.update(
            timestamp="2026-11-11T12:00:00"
        ),
        lambda event: event.update(eventId=""),
    ],
    ids=[
        "missing_event_id",
        "missing_nullable_envelope_field",
        "unknown_event",
        "unknown_property",
        "missing_required_property",
        "wrong_schema_version",
        "timestamp_without_timezone",
        "empty_event_id",
    ],
)
def test_telemetry_rejects_invalid_event(
    change,
    mock_telemetry_database,
):

    begin, connection, stored_ids = mock_telemetry_database

    event = valid_event()
    change(event)

    response = client.post(
        "/telemetry/events",
        json={"events": [event]},
    )

    assert response.status_code == 200

    assert response.json() == {
        "received": 1,
        "stored": 0,
        "rejected": 1,
        "duplicates": 0,
    }

    begin.assert_not_called()
    connection.execute.assert_not_called()

    assert len(stored_ids) == 0


def test_telemetry_accepts_mixed_batch(
    mock_telemetry_database,
):

    begin, connection, stored_ids = mock_telemetry_database

    invalid_event = valid_event()
    invalid_event["event_type"] = "unknown_event"

    response = client.post(
        "/telemetry/events",
        json={
            "events": [
                valid_event(),
                invalid_event,
            ]
        },
    )

    assert response.status_code == 200

    assert response.json() == {
        "received": 2,
        "stored": 1,
        "rejected": 1,
        "duplicates": 0,
    }

    begin.assert_called_once()
    connection.execute.assert_called_once()

    assert len(stored_ids) == 1


def test_telemetry_rejects_non_object_event(
    mock_telemetry_database,
):

    begin, connection, stored_ids = mock_telemetry_database

    response = client.post(
        "/telemetry/events",
        json={
            "events": [
                valid_event(),
                "invalid",
            ]
        },
    )

    assert response.status_code == 200

    assert response.json() == {
        "received": 2,
        "stored": 1,
        "rejected": 1,
        "duplicates": 0,
    }

    begin.assert_called_once()
    connection.execute.assert_called_once()

    assert len(stored_ids) == 1


def test_telemetry_returns_503_on_database_error(
    mock_telemetry_database,
):

    begin, connection, _ = mock_telemetry_database

    connection.execute.side_effect = SQLAlchemyError(
        "simulated database error"
    )

    response = client.post(
        "/telemetry/events",
        json={"events": [valid_event()]},
    )

    assert response.status_code == 503

    assert response.json() == {
        "detail": "Telemetry storage unavailable"
    }

    begin.assert_called_once()


def test_telemetry_rejects_empty_batch(
    mock_telemetry_database,
):

    begin, connection, _ = mock_telemetry_database

    response = client.post(
        "/telemetry/events",
        json={"events": []},
    )

    assert response.status_code == 422

    begin.assert_not_called()
    connection.execute.assert_not_called()


def test_telemetry_rejects_more_than_20_events(
    mock_telemetry_database,
):

    begin, connection, _ = mock_telemetry_database

    response = client.post(
        "/telemetry/events",
        json={
            "events": [
                valid_event()
                for _ in range(21)
            ]
        },
    )

    assert response.status_code == 422

    begin.assert_not_called()
    connection.execute.assert_not_called()


def test_telemetry_rejects_unknown_batch_field(
    mock_telemetry_database,
):

    begin, connection, _ = mock_telemetry_database

    response = client.post(
        "/telemetry/events",
        json={
            "events": [valid_event()],
            "unexpected": True,
        },
    )

    assert response.status_code == 422

    begin.assert_not_called()
    connection.execute.assert_not_called()


def test_telemetry_ignores_duplicate_in_same_batch(
    mock_telemetry_database,
):

    begin, connection, stored_ids = mock_telemetry_database

    event = valid_event()

    response = client.post(
        "/telemetry/events",
        json={"events": [event, event]},
    )

    assert response.status_code == 200

    assert response.json() == {
        "received": 2,
        "stored": 1,
        "rejected": 0,
        "duplicates": 1,
    }

    begin.assert_called_once()
    assert connection.execute.call_count == 2
    assert len(stored_ids) == 1


def test_telemetry_ignores_repeated_request(
    mock_telemetry_database,
):

    begin, connection, stored_ids = mock_telemetry_database

    event = valid_event()

    first_response = client.post(
        "/telemetry/events",
        json={"events": [event]},
    )

    second_response = client.post(
        "/telemetry/events",
        json={"events": [event]},
    )

    assert first_response.status_code == 200
    assert second_response.status_code == 200

    assert first_response.json() == {
        "received": 1,
        "stored": 1,
        "rejected": 0,
        "duplicates": 0,
    }

    assert second_response.json() == {
        "received": 1,
        "stored": 0,
        "rejected": 0,
        "duplicates": 1,
    }

    assert begin.call_count == 2
    assert connection.execute.call_count == 2
    assert len(stored_ids) == 1


def test_telemetry_normalizes_legacy_event_id(
    mock_telemetry_database,
):

    _, connection, stored_ids = mock_telemetry_database

    event = valid_event()
    event["eventId"] = "legacy-event-001"

    first_response = client.post(
        "/telemetry/events",
        json={"events": [event]},
    )

    second_response = client.post(
        "/telemetry/events",
        json={"events": [event]},
    )

    assert first_response.status_code == 200
    assert second_response.status_code == 200

    assert first_response.json()["stored"] == 1
    assert second_response.json()["duplicates"] == 1

    first_row = connection.execute.call_args_list[0].args[1]
    second_row = connection.execute.call_args_list[1].args[1]

    assert first_row["id"] == second_row["id"]
    assert UUID(first_row["id"]).version == 5
    assert len(stored_ids) == 1


def test_telemetry_preserves_metadata(
    mock_telemetry_database,
):

    _, connection, _ = mock_telemetry_database

    event = valid_event()

    event["sessionId"] = "test-session"
    event["userId"] = "999"
    event["requestId"] = "test-request"

    response = client.post(
        "/telemetry/events",
        json={"events": [event]},
    )

    assert response.status_code == 200
    assert response.json()["stored"] == 1

    row = connection.execute.call_args.args[1]
    tags = json.loads(row["tags"])

    assert tags["page_id"] == "dashboard"
    assert tags["page_section"] == "inventory"

    assert tags["_telemetry"] == {
        "eventId": event["eventId"],
        "sessionId": "test-session",
        "userId": "999",
        "requestId": "test-request",
        "schemaVersion": "1.0.0",
    }


def test_telemetry_counts_mixed_results(
    mock_telemetry_database,
):

    _, connection, stored_ids = mock_telemetry_database

    first_event = valid_event()
    second_event = valid_event()

    invalid_event = valid_event()
    invalid_event["event_type"] = "unknown_event"

    response = client.post(
        "/telemetry/events",
        json={
            "events": [
                first_event,
                second_event,
                invalid_event,
                first_event,
            ]
        },
    )

    assert response.status_code == 200

    assert response.json() == {
        "received": 4,
        "stored": 2,
        "rejected": 1,
        "duplicates": 1,
    }

    assert connection.execute.call_count == 3
    assert len(stored_ids) == 2

    # ============================================================
# INTERNAL INVENTORY EVENT SECURITY
# ============================================================


def forged_inventory_event(event_type):
    event = valid_event()

    event["event_type"] = event_type
    event["userId"] = "999"

    event["properties"] = {
        "location_id": "COL-01",
        "country": "CO",
        "product_id": "1",
        "product_category": "FRUITS",
        "quantity": 10,
        "unit": "kg",
        "currency": "COP",
        "order_id": "fake-order",
        "total_cost": 40000,
    }

    if event_type == "inbound_order_created":
        event["properties"]["supplier_id"] = "3"

    elif event_type == "stock_waste_registered":
        event["properties"]["reason"] = "expired"

    return event


@pytest.mark.parametrize(
    "event_type",
    [
        "inbound_order_created",
        "stock_waste_registered",
    ],
)
def test_public_receiver_rejects_financial_events(
    event_type,
    mock_telemetry_database,
):
    from services.api.routers.telemetry import validate_event
    from services.api.telemetry_models import TelemetryEvent

    begin, connection, stored_ids = mock_telemetry_database

    event = forged_inventory_event(event_type)

    # Confirm that the event satisfies its original contract.
    validate_event(
        TelemetryEvent.model_validate(event)
    )

    response = client.post(
        "/telemetry/events",
        json={"events": [event]},
    )

    assert response.status_code == 200

    assert response.json() == {
        "received": 1,
        "stored": 0,
        "rejected": 1,
        "duplicates": 0,
    }

    begin.assert_not_called()
    connection.execute.assert_not_called()

    assert len(stored_ids) == 0


def test_public_receiver_filters_financial_events_in_batch(
    mock_telemetry_database,
):
    begin, connection, stored_ids = mock_telemetry_database

    legitimate_event = valid_event()

    response = client.post(
        "/telemetry/events",
        json={
            "events": [
                legitimate_event,
                forged_inventory_event(
                    "inbound_order_created"
                ),
                forged_inventory_event(
                    "stock_waste_registered"
                ),
            ]
        },
    )

    assert response.status_code == 200

    assert response.json() == {
        "received": 3,
        "stored": 1,
        "rejected": 2,
        "duplicates": 0,
    }

    begin.assert_called_once()
    connection.execute.assert_called_once()

    assert stored_ids == {
        legitimate_event["eventId"]
    }

    row = connection.execute.call_args.args[1]

    assert row["event_type"] == "page_viewed"