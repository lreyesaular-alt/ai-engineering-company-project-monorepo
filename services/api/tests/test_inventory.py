import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from services.api.auth.dependencies import get_current_user
from services.api.database import get_db
from services.api.routers.inventory import router
from services.api.supplier_directory import Supplier
from services.api import supplier_directory
from services.api import inventory_operations
from services.api.routers import inventory


@pytest.fixture
def inventory_client(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    SQLModel.metadata.create_all(engine)

    events = []

    suppliers = [
        Supplier(
            id="test-co",
            name="Proveedor de prueba",
            country="Colombia",
            categories=("verduras_y_hortalizas",),
            rate_per_unit=4000.0,
            currency="COP",
            status="active",
        ),
        Supplier(
            id="test-us",
            name="Florida Test Supplier",
            country="USA",
            categories=("verduras_y_hortalizas",),
            rate_per_unit=2.0,
            currency="USD",
            status="active",
        ),
        Supplier(
            id="test-suspended",
            name="Proveedor suspendido",
            country="Colombia",
            categories=("verduras_y_hortalizas",),
            rate_per_unit=3000.0,
            currency="COP",
            status="suspended",
        ),
    ]

    def fake_load_suppliers():
        return suppliers

    def fake_store_inventory_event(
        db,
        event_type,
        properties,
        user_id,
    ):
        from services.api.routers.telemetry import (
            SCHEMA,
            validate_event,
            event_to_row,
        )
        from services.api.telemetry_models import TelemetryEvent
        from datetime import datetime, timezone
        from uuid import uuid4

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
        event_to_row(event)

        events.append(
            {
                "event_type": event_type,
                "properties": dict(properties),
                "user_id": user_id,
            }
        )

        return event.eventId

    monkeypatch.setattr(
        supplier_directory,
        "load_suppliers",
        fake_load_suppliers,
    )

    monkeypatch.setattr(
        inventory,
        "store_inventory_event",
        fake_store_inventory_event,
    )

    monkeypatch.setattr(
        inventory_operations,
        "store_inventory_event",
        fake_store_inventory_event,
    )

    test_app = FastAPI()
    test_app.include_router(router)

    def override_get_db():
        with Session(engine) as session:
            yield session

    def override_current_user():
        return {
            "id": 999,
            "email": "inventory-test@example.com",
            "is_active": True,
            "role": "user",
        }

    test_app.dependency_overrides[get_db] = override_get_db

    test_app.dependency_overrides[
        get_current_user
    ] = override_current_user

    try:
        with TestClient(test_app) as client:
            client.events = events
            yield client
    finally:
        test_app.dependency_overrides.clear()
        engine.dispose()


def create_ingredient(client):
    response = client.post(
        "/inventory/products",
        json={
            "name": "Tomate de prueba",
            "sku": "TOM-TEST",
            "unit": "kg",
            "category": "FRUITS",
            "country": "España",
        },
    )

    assert response.status_code == 201
    return response.json()


def create_inbound(
    client,
    ingredient_id,
    quantity=10,
    **overrides,
):
    payload = {
        "ingredient_id": ingredient_id,
        "quantity": quantity,
        "supplier_name": "Proveedor de prueba",
        "supplier_id": "test-co",
        "unit_price": 4000,
        "currency": "COP",
        "location_id": 1,
        "user_uuid": "fake-user",
    }

    payload.update(overrides)

    return client.post(
        "/inventory/orders/inbound",
        json=payload,
    )


def create_outbound(
    client,
    ingredient_id,
    quantity=3,
    reason="consumption",
    **overrides,
):
    payload = {
        "ingredient_id": ingredient_id,
        "quantity": quantity,
        "reason": reason,
        "location_id": 1,
        "user_uuid": "fake-user",
    }

    payload.update(overrides)

    return client.post(
        "/inventory/orders/outbound",
        json=payload,
    )


def get_stock(
    client,
    ingredient_id,
    location_id=None,
):
    url = f"/inventory/products/{ingredient_id}"

    if location_id is not None:
        url += f"?location_id={location_id}"

    response = client.get(url)

    assert response.status_code == 200
    return response.json()["current_stock"]


def get_events(client, event_type):
    return [
        event
        for event in client.events
        if event["event_type"] == event_type
    ]


def seed_stock(client, quantity=10):
    ingredient = create_ingredient(client)
    ingredient_id = ingredient["id"]

    response = create_inbound(
        client,
        ingredient_id,
        quantity=quantity,
    )

    assert response.status_code == 201
    return ingredient_id


# ============================================================
# ORIGINAL INVENTORY TESTS
# ============================================================


def test_inventory_requires_authentication(inventory_client):
    inventory_client.app.dependency_overrides.pop(
        get_current_user
    )

    response = inventory_client.get("/inventory/products")

    assert response.status_code in (401, 403)


def test_create_product(inventory_client):
    ingredient = create_ingredient(inventory_client)

    assert ingredient["name"] == "Tomate de prueba"
    assert ingredient["sku"] == "TOM-TEST"
    assert ingredient["current_stock"] == 0


def test_duplicate_sku_is_rejected(inventory_client):
    create_ingredient(inventory_client)

    response = inventory_client.post(
        "/inventory/products",
        json={
            "name": "Otro tomate",
            "sku": "TOM-TEST",
            "unit": "kg",
            "category": "FRUITS",
            "country": "España",
        },
    )

    assert response.status_code == 400


def test_product_not_found(inventory_client):
    response = inventory_client.get(
        "/inventory/products/999999"
    )

    assert response.status_code == 404


def test_inbound_increases_stock(inventory_client):
    ingredient_id = create_ingredient(
        inventory_client
    )["id"]

    response = create_inbound(
        inventory_client,
        ingredient_id,
        quantity=10,
    )

    assert response.status_code == 201
    assert response.json()["user_uuid"] == "999"
    assert get_stock(inventory_client, ingredient_id) == 10


def test_outbound_decreases_stock(inventory_client):
    ingredient_id = seed_stock(inventory_client)

    response = create_outbound(
        inventory_client,
        ingredient_id,
        quantity=3,
    )

    assert response.status_code == 201
    assert response.json()["user_uuid"] == "999"
    assert get_stock(inventory_client, ingredient_id) == 7


def test_insufficient_stock_is_rejected(inventory_client):
    ingredient_id = seed_stock(
        inventory_client,
        quantity=7,
    )

    response = create_outbound(
        inventory_client,
        ingredient_id,
        quantity=20,
    )

    assert response.status_code == 400
    assert "Insufficient stock" in response.json()["detail"]

    assert get_stock(inventory_client, ingredient_id) == 7

    history = inventory_client.get("/inventory/orders")

    assert history.status_code == 200
    assert len(history.json()) == 1
    assert history.json()[0]["type"] == "inbound"


def test_invalid_outbound_reason(inventory_client):
    ingredient_id = seed_stock(inventory_client)

    response = create_outbound(
        inventory_client,
        ingredient_id,
        quantity=2,
        reason="invalid",
    )

    assert response.status_code == 422
    assert get_stock(inventory_client, ingredient_id) == 10


def test_negative_quantity_is_rejected(inventory_client):
    ingredient_id = create_ingredient(
        inventory_client
    )["id"]

    response = create_inbound(
        inventory_client,
        ingredient_id,
        quantity=-5,
    )

    assert response.status_code == 422
    assert get_stock(inventory_client, ingredient_id) == 0


def test_outbound_can_consume_exact_stock(inventory_client):
    ingredient_id = seed_stock(
        inventory_client,
        quantity=7,
    )

    response = create_outbound(
        inventory_client,
        ingredient_id,
        quantity=7,
    )

    assert response.status_code == 201
    assert get_stock(inventory_client, ingredient_id) == 0


def test_inventory_history(inventory_client):
    ingredient_id = seed_stock(inventory_client)

    response = create_outbound(
        inventory_client,
        ingredient_id,
        quantity=3,
    )

    assert response.status_code == 201

    history = inventory_client.get("/inventory/orders")

    assert history.status_code == 200

    orders = history.json()

    assert len(orders) == 2
    assert orders[0]["type"] == "outbound"
    assert orders[1]["type"] == "inbound"

    assert orders[0]["quantity"] == 3
    assert orders[1]["quantity"] == 10

    assert all(
        order["user_uuid"] == "999"
        for order in orders
    )


# ============================================================
# ADVANCED INVENTORY TESTS
# ============================================================


def test_eligible_suppliers(inventory_client):
    ingredient_id = create_ingredient(
        inventory_client
    )["id"]

    response = inventory_client.get(
        f"/inventory/products/{ingredient_id}/suppliers"
        "?location_id=1"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["location_code"] == "COL-01"
    assert data["currency"] == "COP"

    assert len(data["suppliers"]) == 1
    assert data["suppliers"][0]["id"] == "test-co"


def test_suspended_supplier_is_rejected(inventory_client):
    ingredient_id = create_ingredient(
        inventory_client
    )["id"]

    response = create_inbound(
        inventory_client,
        ingredient_id,
        supplier_name="Proveedor suspendido",
        supplier_id="test-suspended",
    )

    assert response.status_code == 422
    assert get_stock(inventory_client, ingredient_id) == 0
    assert inventory_client.events == []


def test_foreign_supplier_is_rejected(inventory_client):
    ingredient_id = create_ingredient(
        inventory_client
    )["id"]

    response = create_inbound(
        inventory_client,
        ingredient_id,
        supplier_name="Florida Test Supplier",
        supplier_id="test-us",
    )

    assert response.status_code == 422


def test_wrong_currency_is_rejected(inventory_client):
    ingredient_id = create_ingredient(
        inventory_client
    )["id"]

    response = create_inbound(
        inventory_client,
        ingredient_id,
        currency="USD",
    )

    assert response.status_code == 422


def test_missing_purchase_price_is_rejected(inventory_client):
    ingredient_id = create_ingredient(
        inventory_client
    )["id"]

    response = create_inbound(
        inventory_client,
        ingredient_id,
        unit_price=None,
    )

    assert response.status_code == 422


def test_purchase_cost_telemetry(inventory_client):
    ingredient_id = seed_stock(
        inventory_client,
        quantity=5,
    )

    events = get_events(
        inventory_client,
        "inbound_order_created",
    )

    assert len(events) == 1

    event = events[0]

    assert event["user_id"] == "999"
    assert event["properties"]["total_cost"] == 20000
    assert event["properties"]["location_id"] == "COL-01"
    assert event["properties"]["country"] == "CO"
    assert event["properties"]["currency"] == "COP"
    assert event["properties"]["product_id"] == str(
        ingredient_id
    )


def test_florida_purchase(inventory_client):
    ingredient_id = create_ingredient(
        inventory_client
    )["id"]

    response = create_inbound(
        inventory_client,
        ingredient_id,
        quantity=5,
        supplier_name="Florida Test Supplier",
        supplier_id="test-us",
        unit_price=2,
        currency="USD",
        location_id=11,
    )

    assert response.status_code == 201

    event = get_events(
        inventory_client,
        "inbound_order_created",
    )[0]

    assert event["properties"]["location_id"] == "FLA-01"
    assert event["properties"]["country"] == "US"
    assert event["properties"]["total_cost"] == 10

    assert get_stock(
        inventory_client,
        ingredient_id,
        location_id=11,
    ) == 5


def test_stock_isolated_by_location(inventory_client):
    ingredient_id = seed_stock(inventory_client)

    response = create_outbound(
        inventory_client,
        ingredient_id,
        quantity=3,
        location_id=2,
    )

    assert response.status_code == 400

    assert get_stock(
        inventory_client,
        ingredient_id,
        location_id=1,
    ) == 10

    assert get_stock(
        inventory_client,
        ingredient_id,
        location_id=2,
    ) == 0


def test_waste_reason_required(inventory_client):
    ingredient_id = seed_stock(inventory_client)

    response = create_outbound(
        inventory_client,
        ingredient_id,
        reason="waste",
        unit_cost=4000,
        currency="COP",
        cost_reference="TEST-INVOICE",
    )

    assert response.status_code == 422


def test_waste_valuation_required(inventory_client):
    ingredient_id = seed_stock(inventory_client)

    response = create_outbound(
        inventory_client,
        ingredient_id,
        reason="waste",
        waste_reason="expired",
    )

    assert response.status_code == 422


def test_waste_cost_telemetry(inventory_client):
    ingredient_id = seed_stock(inventory_client)

    response = create_outbound(
        inventory_client,
        ingredient_id,
        quantity=2,
        reason="waste",
        waste_reason="expired",
        unit_cost=4000,
        currency="COP",
        cost_reference="TEST-INVOICE",
    )

    assert response.status_code == 201

    data = response.json()

    assert data["unit_cost"] == 4000
    assert data["cost_reference"] == "TEST-INVOICE"

    events = get_events(
        inventory_client,
        "stock_waste_registered",
    )

    assert len(events) == 1
    assert events[0]["properties"]["total_cost"] == 8000
    assert events[0]["properties"]["reason"] == "expired"

    assert get_stock(inventory_client, ingredient_id) == 8


def test_waste_wrong_currency(inventory_client):
    ingredient_id = seed_stock(inventory_client)

    response = create_outbound(
        inventory_client,
        ingredient_id,
        reason="waste",
        waste_reason="expired",
        unit_cost=4000,
        currency="USD",
        cost_reference="TEST-INVOICE",
    )

    assert response.status_code == 422
    assert get_stock(inventory_client, ingredient_id) == 10


def test_consumption_cannot_have_valuation(inventory_client):
    ingredient_id = seed_stock(inventory_client)

    response = create_outbound(
        inventory_client,
        ingredient_id,
        unit_cost=4000,
        currency="COP",
        cost_reference="TEST-INVOICE",
    )

    assert response.status_code == 422


def test_price_variance_alert(inventory_client):
    ingredient_id = seed_stock(inventory_client)

    response = create_inbound(
        inventory_client,
        ingredient_id,
        unit_price=4800,
    )

    assert response.status_code == 201

    events = get_events(
        inventory_client,
        "ingredient_price_variance_detected",
    )

    assert len(events) == 1
    assert events[0]["properties"]["variance_percentage"] == 20

    prices = inventory_client.get(
        f"/inventory/products/{ingredient_id}/prices"
    )

    assert prices.status_code == 200
    assert len(prices.json()) == 2
    assert prices.json()[0]["unit_price"] == 4800


def test_exact_ten_percent_no_alert(inventory_client):
    ingredient_id = seed_stock(inventory_client)

    response = create_inbound(
        inventory_client,
        ingredient_id,
        unit_price=4400,
    )

    assert response.status_code == 201

    assert get_events(
        inventory_client,
        "ingredient_price_variance_detected",
    ) == []


def test_threshold_crossing(inventory_client):
    ingredient_id = seed_stock(inventory_client)

    response = inventory_client.put(
        "/inventory/thresholds",
        json={
            "ingredient_id": ingredient_id,
            "location_id": 1,
            "threshold_quantity": 8,
        },
    )

    assert response.status_code == 200

    response = create_outbound(
        inventory_client,
        ingredient_id,
        quantity=2,
    )

    assert response.status_code == 201

    events = get_events(
        inventory_client,
        "stock_threshold_triggered",
    )

    assert len(events) == 1
    assert events[0]["properties"]["quantity"] == 8

    response = create_outbound(
        inventory_client,
        ingredient_id,
        quantity=1,
    )

    assert response.status_code == 201

    assert len(
        get_events(
            inventory_client,
            "stock_threshold_triggered",
        )
    ) == 1


def test_threshold_update(inventory_client):
    ingredient_id = seed_stock(inventory_client)

    for quantity in (8, 5):
        response = inventory_client.put(
            "/inventory/thresholds",
            json={
                "ingredient_id": ingredient_id,
                "location_id": 1,
                "threshold_quantity": quantity,
            },
        )

        assert response.status_code == 200

    response = inventory_client.get(
        "/inventory/thresholds?location_id=1"
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["threshold_quantity"] == 5


def test_direct_stock_edit_rejected(inventory_client):
    ingredient_id = seed_stock(inventory_client)

    response = inventory_client.post(
        f"/inventory/products/{ingredient_id}/stock"
        "?location_id=1"
    )

    assert response.status_code == 409

    assert get_stock(inventory_client, ingredient_id) == 10

    assert len(
        get_events(
            inventory_client,
            "direct_stock_edit_rejected",
        )
    ) == 1


def test_purchase_rollback_on_telemetry_failure(
    inventory_client,
    monkeypatch,
):
    ingredient_id = create_ingredient(
        inventory_client
    )["id"]

    def fail_telemetry(*args, **kwargs):
        raise RuntimeError("Simulated telemetry failure")

    monkeypatch.setattr(
        inventory,
        "store_inventory_event",
        fail_telemetry,
    )

    response = create_inbound(
        inventory_client,
        ingredient_id,
    )

    assert response.status_code == 503
    assert get_stock(inventory_client, ingredient_id) == 0

    history = inventory_client.get("/inventory/orders")

    assert history.status_code == 200
    assert history.json() == []


def test_outbound_rollback_on_telemetry_failure(
    inventory_client,
    monkeypatch,
):
    ingredient_id = seed_stock(inventory_client)

    def fail_telemetry(*args, **kwargs):
        raise RuntimeError("Simulated telemetry failure")

    monkeypatch.setattr(
        inventory,
        "store_inventory_event",
        fail_telemetry,
    )

    response = create_outbound(
        inventory_client,
        ingredient_id,
        quantity=3,
    )

    assert response.status_code == 503
    assert get_stock(inventory_client, ingredient_id) == 10

    history = inventory_client.get("/inventory/orders")

    assert history.status_code == 200
    assert len(history.json()) == 1
    assert history.json()[0]["type"] == "inbound"