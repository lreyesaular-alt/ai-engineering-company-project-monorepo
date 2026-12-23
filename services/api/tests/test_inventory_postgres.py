
import os

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlmodel import Session, create_engine


@pytest.fixture
def postgres_engine():
    database_url = os.getenv("BRASALAND_TEST_DATABASE_URL")

    if not database_url:
        pytest.skip("PostgreSQL integration database not configured")

    url = make_url(database_url)

    # Never run integration tests against production.
    if (
        url.drivername != "postgresql+psycopg"
        or url.host != "127.0.0.1"
        or url.database != "brasaland_test"
        or url.username != "brasaland_test"
    ):
        pytest.fail("Unsafe integration database configuration")

    engine = create_engine(database_url, echo=False)

    try:
        with engine.connect() as conn:
            database = conn.execute(
                text("SELECT current_database()")
            ).scalar_one()

            username = conn.execute(
                text("SELECT current_user")
            ).scalar_one()

            assert database == "brasaland_test"
            assert username == "brasaland_test"

        yield engine

    finally:
        engine.dispose()


@pytest.fixture
def postgres_client(postgres_engine, monkeypatch):
    from services.api.auth.dependencies import get_current_user
    from services.api.database import get_db
    from services.api.routers.inventory import router
    from services.api import supplier_directory
    from services.api.supplier_directory import Supplier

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
    ]

    monkeypatch.setattr(
        supplier_directory,
        "load_suppliers",
        lambda: suppliers,
    )

    app = FastAPI()
    app.include_router(router)

    def override_get_db():
        with Session(postgres_engine) as session:
            yield session

    def override_current_user():
        return {
            "id": 999,
            "email": "postgres-test@example.com",
            "is_active": True,
            "role": "user",
        }

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[
        get_current_user
    ] = override_current_user

    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.clear()


def create_product(client):
    from uuid import uuid4

    response = client.post(
        "/inventory/products",
        json={
            "name": "Tomate PostgreSQL",
            "sku": f"PG-TEST-{uuid4().hex[:12]}",
            "unit": "kg",
            "category": "FRUITS",
            "country": "España",
        },
    )

    assert response.status_code == 201, response.text
    return response.json()["id"]


def purchase(client, ingredient_id, **overrides):
    payload = {
        "ingredient_id": ingredient_id,
        "quantity": 10,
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


def outbound(client, ingredient_id, **overrides):
    payload = {
        "ingredient_id": ingredient_id,
        "quantity": 2,
        "reason": "consumption",
        "location_id": 1,
        "user_uuid": "fake-user",
    }

    payload.update(overrides)

    return client.post(
        "/inventory/orders/outbound",
        json=payload,
    )


def stock(client, ingredient_id, location_id=1):
    response = client.get(
        f"/inventory/products/{ingredient_id}"
        f"?location_id={location_id}"
    )

    assert response.status_code == 200
    return response.json()["current_stock"]


def stored_events(engine, ingredient_id, event_type):
    with engine.connect() as conn:
        return conn.execute(
            text("""
                SELECT tags
                FROM public.telemetry_events
                WHERE service = 'brasaland-api'
                  AND event_type = :event_type
                  AND tags ->> 'product_id' = :product_id
                ORDER BY timestamp
            """),
            {
                "event_type": event_type,
                "product_id": str(ingredient_id),
            },
        ).scalars().all()


def test_purchase_persists_in_postgres(
    postgres_client,
    postgres_engine,
):
    ingredient_id = create_product(postgres_client)

    response = purchase(
        postgres_client,
        ingredient_id,
    )

    assert response.status_code == 201, response.text
    assert stock(postgres_client, ingredient_id) == 10

    with postgres_engine.connect() as conn:
        entry = conn.execute(
            text("""
                SELECT quantity, unit_price, currency,
                       supplier_id, user_uuid
                FROM public.ingredient_entries
                WHERE ingredient_id = :ingredient_id
            """),
            {"ingredient_id": ingredient_id},
        ).mappings().one()

        assert entry["quantity"] == 10
        assert entry["unit_price"] == 4000
        assert entry["currency"] == "COP"
        assert entry["supplier_id"] == "test-co"
        assert entry["user_uuid"] == "999"

        price_count = conn.execute(
            text("""
                SELECT COUNT(*)
                FROM public.ingredient_price_records
                WHERE ingredient_id = :ingredient_id
            """),
            {"ingredient_id": ingredient_id},
        ).scalar_one()

        assert price_count == 1

    events = stored_events(
        postgres_engine,
        ingredient_id,
        "inbound_order_created",
    )

    assert len(events) == 1
    assert events[0]["total_cost"] == 40000
    assert events[0]["currency"] == "COP"
    assert events[0]["location_id"] == "COL-01"


def test_florida_stock_isolation(
    postgres_client,
    postgres_engine,
):
    ingredient_id = create_product(postgres_client)

    response = purchase(
        postgres_client,
        ingredient_id,
        quantity=5,
        supplier_name="Florida Test Supplier",
        supplier_id="test-us",
        unit_price=2,
        currency="USD",
        location_id=11,
    )

    assert response.status_code == 201, response.text

    assert stock(postgres_client, ingredient_id, 11) == 5
    assert stock(postgres_client, ingredient_id, 1) == 0

    events = stored_events(
        postgres_engine,
        ingredient_id,
        "inbound_order_created",
    )

    assert len(events) == 1
    assert events[0]["total_cost"] == 10
    assert events[0]["currency"] == "USD"
    assert events[0]["location_id"] == "FLA-01"

    response = outbound(
        postgres_client,
        ingredient_id,
        location_id=1,
    )

    assert response.status_code == 400


def test_waste_and_threshold_persist(
    postgres_client,
    postgres_engine,
):
    ingredient_id = create_product(postgres_client)

    response = purchase(postgres_client, ingredient_id)
    assert response.status_code == 201, response.text

    response = postgres_client.put(
        "/inventory/thresholds",
        json={
            "ingredient_id": ingredient_id,
            "location_id": 1,
            "threshold_quantity": 8,
        },
    )

    assert response.status_code == 200, response.text

    response = outbound(
        postgres_client,
        ingredient_id,
        reason="waste",
        waste_reason="expired",
        unit_cost=4000,
        currency="COP",
        cost_reference="PG-TEST-INVOICE",
    )

    assert response.status_code == 201, response.text
    assert stock(postgres_client, ingredient_id) == 8

    waste_events = stored_events(
        postgres_engine,
        ingredient_id,
        "stock_waste_registered",
    )

    assert len(waste_events) == 1
    assert waste_events[0]["total_cost"] == 8000

    threshold_events = stored_events(
        postgres_engine,
        ingredient_id,
        "stock_threshold_triggered",
    )

    assert len(threshold_events) == 1
    assert threshold_events[0]["quantity"] == 8

    with postgres_engine.connect() as conn:
        exit_row = conn.execute(
            text("""
                SELECT quantity, reason, waste_reason,
                       unit_cost, currency, cost_reference
                FROM public.ingredient_exits
                WHERE ingredient_id = :ingredient_id
            """),
            {"ingredient_id": ingredient_id},
        ).mappings().one()

        assert exit_row["quantity"] == 2
        assert exit_row["reason"] == "waste"
        assert exit_row["waste_reason"] == "expired"
        assert exit_row["unit_cost"] == 4000
        assert exit_row["currency"] == "COP"
        assert exit_row["cost_reference"] == "PG-TEST-INVOICE"


def test_price_variance_persists(
    postgres_client,
    postgres_engine,
):
    ingredient_id = create_product(postgres_client)

    response = purchase(postgres_client, ingredient_id)
    assert response.status_code == 201, response.text

    response = purchase(
        postgres_client,
        ingredient_id,
        unit_price=4800,
    )

    assert response.status_code == 201, response.text
    assert stock(postgres_client, ingredient_id) == 20

    events = stored_events(
        postgres_engine,
        ingredient_id,
        "ingredient_price_variance_detected",
    )

    assert len(events) == 1
    assert events[0]["variance_percentage"] == 20


def test_transaction_rolls_back_after_event_insert(
    postgres_client,
    postgres_engine,
    monkeypatch,
):
    from services.api.routers import inventory

    ingredient_id = create_product(postgres_client)

    original_store = inventory.store_inventory_event

    def fail_after_insert(*args, **kwargs):
        original_store(*args, **kwargs)
        raise RuntimeError("Integration rollback test")

    monkeypatch.setattr(
        inventory,
        "store_inventory_event",
        fail_after_insert,
    )

    response = purchase(postgres_client, ingredient_id)

    assert response.status_code == 503
    assert stock(postgres_client, ingredient_id) == 0

    events = stored_events(
        postgres_engine,
        ingredient_id,
        "inbound_order_created",
    )

    assert events == []

    with postgres_engine.connect() as conn:
        for table in (
            "ingredient_entries",
            "ingredient_price_records",
        ):
            count = conn.execute(
                text(
                    f"SELECT COUNT(*) FROM public.{table} "
                    "WHERE ingredient_id = :ingredient_id"
                ),
                {"ingredient_id": ingredient_id},
            ).scalar_one()

            assert count == 0
