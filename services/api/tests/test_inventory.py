import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from services.api.auth.dependencies import get_current_user
from services.api.database import get_db
from services.api.routers.inventory import router


@pytest.fixture
def inventory_client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    SQLModel.metadata.create_all(engine)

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


def create_inbound(client, ingredient_id, quantity=10):
    return client.post(
        "/inventory/orders/inbound",
        json={
            "ingredient_id": ingredient_id,
            "quantity": quantity,
            "supplier_name": "Proveedor de prueba",
            "location_id": 1,
            "user_uuid": "fake-user",
        },
    )


def create_outbound(
    client,
    ingredient_id,
    quantity=3,
    reason="consumption",
):
    return client.post(
        "/inventory/orders/outbound",
        json={
            "ingredient_id": ingredient_id,
            "quantity": quantity,
            "reason": reason,
            "location_id": 1,
            "user_uuid": "fake-user",
        },
    )


def get_stock(client, ingredient_id):
    response = client.get(
        f"/inventory/products/{ingredient_id}"
    )

    assert response.status_code == 200
    return response.json()["current_stock"]


# ============================================================
# AUTHENTICATION
# ============================================================


def test_inventory_requires_authentication(inventory_client):
    inventory_client.app.dependency_overrides.pop(
        get_current_user
    )

    response = inventory_client.get("/inventory/products")

    assert response.status_code in (401, 403)


# ============================================================
# PRODUCTS
# ============================================================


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


# ============================================================
# STOCK MOVEMENTS
# ============================================================


def test_inbound_increases_stock(inventory_client):
    ingredient = create_ingredient(inventory_client)
    ingredient_id = ingredient["id"]

    response = create_inbound(
        inventory_client,
        ingredient_id,
        quantity=10,
    )

    assert response.status_code == 201
    assert response.json()["user_uuid"] == "999"
    assert get_stock(inventory_client, ingredient_id) == 10


def test_outbound_decreases_stock(inventory_client):
    ingredient = create_ingredient(inventory_client)
    ingredient_id = ingredient["id"]

    inbound = create_inbound(
        inventory_client,
        ingredient_id,
        quantity=10,
    )

    assert inbound.status_code == 201

    outbound = create_outbound(
        inventory_client,
        ingredient_id,
        quantity=3,
    )

    assert outbound.status_code == 201
    assert outbound.json()["user_uuid"] == "999"
    assert get_stock(inventory_client, ingredient_id) == 7


def test_insufficient_stock_is_rejected(inventory_client):
    ingredient = create_ingredient(inventory_client)
    ingredient_id = ingredient["id"]

    inbound = create_inbound(
        inventory_client,
        ingredient_id,
        quantity=7,
    )

    assert inbound.status_code == 201

    outbound = create_outbound(
        inventory_client,
        ingredient_id,
        quantity=20,
    )

    assert outbound.status_code == 400
    assert "Insufficient stock" in outbound.json()["detail"]

    assert get_stock(inventory_client, ingredient_id) == 7

    history = inventory_client.get("/inventory/orders")

    assert history.status_code == 200
    assert len(history.json()) == 1
    assert history.json()[0]["type"] == "inbound"


def test_invalid_outbound_reason(inventory_client):
    ingredient = create_ingredient(inventory_client)
    ingredient_id = ingredient["id"]

    inbound = create_inbound(
        inventory_client,
        ingredient_id,
        quantity=10,
    )

    assert inbound.status_code == 201

    response = create_outbound(
        inventory_client,
        ingredient_id,
        quantity=2,
        reason="invalid",
    )

    assert response.status_code == 422
    assert get_stock(inventory_client, ingredient_id) == 10


def test_negative_quantity_is_rejected(inventory_client):
    ingredient = create_ingredient(inventory_client)
    ingredient_id = ingredient["id"]

    response = create_inbound(
        inventory_client,
        ingredient_id,
        quantity=-5,
    )

    assert response.status_code == 422
    assert get_stock(inventory_client, ingredient_id) == 0


def test_outbound_can_consume_exact_stock(inventory_client):
    ingredient = create_ingredient(inventory_client)
    ingredient_id = ingredient["id"]

    inbound = create_inbound(
        inventory_client,
        ingredient_id,
        quantity=7,
    )

    assert inbound.status_code == 201

    outbound = create_outbound(
        inventory_client,
        ingredient_id,
        quantity=7,
    )

    assert outbound.status_code == 201
    assert get_stock(inventory_client, ingredient_id) == 0


# ============================================================
# INVENTORY HISTORY
# ============================================================


def test_inventory_history(inventory_client):
    ingredient = create_ingredient(inventory_client)
    ingredient_id = ingredient["id"]

    inbound = create_inbound(
        inventory_client,
        ingredient_id,
        quantity=10,
    )

    assert inbound.status_code == 201

    outbound = create_outbound(
        inventory_client,
        ingredient_id,
        quantity=3,
    )

    assert outbound.status_code == 201

    response = inventory_client.get("/inventory/orders")

    assert response.status_code == 200

    orders = response.json()

    assert len(orders) == 2
    assert orders[0]["type"] == "outbound"
    assert orders[1]["type"] == "inbound"

    assert orders[0]["quantity"] == 3
    assert orders[1]["quantity"] == 10

    assert all(
        order["user_uuid"] == "999"
        for order in orders
    )