from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlmodel import Session, select

from services.api.auth.dependencies import get_current_user
from services.api.database import get_db
from services.api.models import (
    Ingredient,
    IngredientEntry,
    IngredientExit,
    IngredientPriceRecord,
    InventoryThreshold,
)
from services.api.inventory_rules import get_location
from services.api.inventory_operations import (
    build_event_properties,
    calculate_total_cost,
    check_stock_threshold,
    register_purchase_price,
    validate_purchase,
    validate_waste_reason,
)
from services.api.inventory_telemetry import store_inventory_event
from services.api.supplier_directory import (
    SupplierDirectoryError,
    get_eligible_suppliers,
)
from services.api.schemas import (
    IngredientCreate,
    IngredientEntryCreate,
    IngredientEntryResponse,
    IngredientExitCreate,
    IngredientExitResponse,
    IngredientOrderResponse,
    IngredientResponse,
    IngredientPriceRecordResponse,
    InventoryThresholdCreate,
    InventoryThresholdResponse,
)


router = APIRouter(
    prefix="/inventory",
    tags=["Inventory"],
    dependencies=[Depends(get_current_user)],
)


def calculate_stock(
    ingredient_id: int,
    db: Session,
    location_id: int | None = None,
) -> float:

    inbound_query = select(
        func.coalesce(func.sum(IngredientEntry.quantity), 0.0)
    ).where(
        IngredientEntry.ingredient_id == ingredient_id
    )

    outbound_query = select(
        func.coalesce(func.sum(IngredientExit.quantity), 0.0)
    ).where(
        IngredientExit.ingredient_id == ingredient_id
    )

    if location_id is not None:
        inbound_query = inbound_query.where(
            IngredientEntry.location_id == location_id
        )

        outbound_query = outbound_query.where(
            IngredientExit.location_id == location_id
        )

    inbound = db.exec(inbound_query).one()
    outbound = db.exec(outbound_query).one()

    return float(inbound) - float(outbound)


def get_ingredient_or_404(
    ingredient_id: int,
    db: Session,
    lock: bool = False,
) -> Ingredient:

    query = select(Ingredient).where(
        Ingredient.id == ingredient_id
    )

    if lock:
        query = query.with_for_update()

    ingredient = db.exec(query).first()

    if ingredient is None:
        raise HTTPException(
            status_code=404,
            detail="Ingredient not found.",
        )

    return ingredient


def build_ingredient_response(
    ingredient: Ingredient,
    db: Session,
    location_id: int | None = None,
) -> IngredientResponse:

    return IngredientResponse(
        id=ingredient.id,
        name=ingredient.name,
        sku=ingredient.sku,
        unit=ingredient.unit,
        category=ingredient.category,
        country=ingredient.country,
        current_stock=calculate_stock(
            ingredient.id,
            db,
            location_id,
        ),
    )


@router.get(
    "/products",
    response_model=list[IngredientResponse],
)
def get_products(
    location_id: int | None = Query(
        default=None,
        ge=1,
        le=14,
    ),
    db: Session = Depends(get_db),
):
    ingredients = db.exec(
        select(Ingredient)
    ).all()

    return [
        build_ingredient_response(
            ingredient,
            db,
            location_id,
        )
        for ingredient in ingredients
    ]


@router.post(
    "/products",
    response_model=IngredientResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_product(
    ingredient_data: IngredientCreate,
    db: Session = Depends(get_db),
):
    existing = db.exec(
        select(Ingredient).where(
            Ingredient.sku == ingredient_data.sku
        )
    ).first()

    if existing:
        raise HTTPException(
            status_code=400,
            detail="Ingredient SKU already exists.",
        )

    ingredient = Ingredient(
        name=ingredient_data.name,
        sku=ingredient_data.sku,
        unit=ingredient_data.unit,
        category=ingredient_data.category,
        country=ingredient_data.country,
    )

    try:
        db.add(ingredient)
        db.commit()
    except IntegrityError as error:
        db.rollback()

        existing = db.exec(
            select(Ingredient).where(
                Ingredient.sku == ingredient_data.sku
            )
        ).first()

        if existing:
            raise HTTPException(
                status_code=400,
                detail="Ingredient SKU already exists.",
            ) from error

        raise HTTPException(
            status_code=409,
            detail="Ingredient integrity conflict.",
        ) from error

    db.refresh(ingredient)

    return build_ingredient_response(
        ingredient,
        db,
    )


@router.get(
    "/products/{id}",
    response_model=IngredientResponse,
)
def get_product(
    id: int,
    location_id: int | None = Query(
        default=None,
        ge=1,
        le=14,
    ),
    db: Session = Depends(get_db),
):
    ingredient = get_ingredient_or_404(
        id,
        db,
    )

    return build_ingredient_response(
        ingredient,
        db,
        location_id,
    )


@router.get("/products/{id}/suppliers")
def get_product_suppliers(
    id: int,
    location_id: int = Query(
        ...,
        ge=1,
        le=14,
    ),
    db: Session = Depends(get_db),
):
    ingredient = get_ingredient_or_404(
        id,
        db,
    )

    location = get_location(location_id)

    try:
        suppliers = get_eligible_suppliers(
            location_id,
            ingredient.category,
        )

    except SupplierDirectoryError as error:
        raise HTTPException(
            status_code=503,
            detail="Supplier directory unavailable.",
        ) from error

    except ValueError as error:
        raise HTTPException(
            status_code=422,
            detail=str(error),
        ) from error

    return {
        "ingredient_id": ingredient.id,
        "location_id": location.id,
        "location_code": location.code,
        "country": location.country,
        "currency": location.currency,
        "suppliers": [
            {
                "id": supplier.id,
                "name": supplier.name,
                "country": supplier.country,
                "currency": supplier.currency,
                "rate_per_unit": supplier.rate_per_unit,
            }
            for supplier in suppliers
        ],
    }


@router.post(
    "/orders/inbound",
    response_model=IngredientEntryResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_inbound_order(
    entry_data: IngredientEntryCreate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    ingredient = get_ingredient_or_404(
        entry_data.ingredient_id,
        db,
        lock=True,
    )

    user_id = str(current_user["id"])

    try:
        location, supplier = validate_purchase(
            ingredient=ingredient,
            location_id=entry_data.location_id,
            supplier_name=entry_data.supplier_name,
            supplier_id=entry_data.supplier_id,
            unit_price=entry_data.unit_price,
            currency=entry_data.currency,
        )

        total_cost = calculate_total_cost(
            entry_data.quantity,
            entry_data.unit_price,
        )

    except SupplierDirectoryError as error:
        db.rollback()

        raise HTTPException(
            status_code=503,
            detail="Supplier directory unavailable.",
        ) from error

    except ValueError as error:
        db.rollback()

        raise HTTPException(
            status_code=422,
            detail=str(error),
        ) from error

    try:
        entry = IngredientEntry(
            ingredient_id=ingredient.id,
            quantity=entry_data.quantity,
            supplier_name=supplier.name,
            supplier_id=supplier.id,
            unit_price=entry_data.unit_price,
            currency=location.currency,
            location_id=location.id,
            user_uuid=user_id,
        )

        db.add(entry)
        db.flush()

        properties = build_event_properties(
            ingredient,
            location.id,
        )

        properties.update(
            {
                "quantity": entry.quantity,
                "unit": ingredient.unit,
                "currency": location.currency,
                "supplier_id": supplier.id,
                "order_id": str(entry.id),
                "total_cost": total_cost,
            }
        )

        store_inventory_event(
            db=db,
            event_type="inbound_order_created",
            properties=properties,
            user_id=user_id,
        )

        register_purchase_price(
            db=db,
            ingredient=ingredient,
            location_id=location.id,
            supplier_id=supplier.id,
            unit_price=entry.unit_price,
            currency=location.currency,
            user_id=user_id,
        )

        db.commit()

    except (SQLAlchemyError, ValueError, RuntimeError) as error:
        db.rollback()

        raise HTTPException(
            status_code=503,
            detail="Purchase could not be recorded.",
        ) from error

    db.refresh(entry)

    return entry


@router.post(
    "/orders/outbound",
    response_model=IngredientExitResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_outbound_order(
    exit_data: IngredientExitCreate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    ingredient = get_ingredient_or_404(
        exit_data.ingredient_id,
        db,
        lock=True,
    )

    location = get_location(
        exit_data.location_id
    )

    user_id = str(current_user["id"])
    total_cost = None

    try:
        validate_waste_reason(
            exit_data.reason,
            exit_data.waste_reason,
        )

        if exit_data.reason == "waste":

            if exit_data.unit_cost is None:
                raise ValueError(
                    "Waste valuation is required."
                )

            if exit_data.currency != location.currency:
                raise ValueError(
                    f"Currency must be {location.currency}."
                )

            if not exit_data.cost_reference:
                raise ValueError(
                    "Cost reference is required."
                )

            total_cost = calculate_total_cost(
                exit_data.quantity,
                exit_data.unit_cost,
            )

    except ValueError as error:
        db.rollback()

        raise HTTPException(
            status_code=422,
            detail=str(error),
        ) from error

    available = calculate_stock(
        ingredient.id,
        db,
        location.id,
    )

    if exit_data.quantity > available:
        detail = (
            f"Insufficient stock at {location.code}. "
            f"Available: {available}, "
            f"requested: {exit_data.quantity}."
        )

        db.rollback()

        raise HTTPException(
            status_code=400,
            detail=detail,
        )

    try:
        exit_record = IngredientExit(
            ingredient_id=ingredient.id,
            quantity=exit_data.quantity,
            reason=exit_data.reason,
            waste_reason=exit_data.waste_reason,
            unit_cost=exit_data.unit_cost,
            currency=exit_data.currency,
            cost_reference=exit_data.cost_reference,
            location_id=location.id,
            user_uuid=user_id,
        )

        db.add(exit_record)
        db.flush()

        properties = build_event_properties(
            ingredient,
            location.id,
        )

        properties.update(
            {
                "quantity": exit_record.quantity,
                "unit": ingredient.unit,
                "currency": location.currency,
                "order_id": str(exit_record.id),
            }
        )

        if exit_data.reason == "waste":
            properties["reason"] = exit_data.waste_reason

        store_inventory_event(
            db=db,
            event_type="outbound_order_created",
            properties=properties,
            user_id=user_id,
        )

        if exit_data.reason == "waste":

            waste_properties = dict(properties)
            waste_properties["total_cost"] = total_cost

            store_inventory_event(
                db=db,
                event_type="stock_waste_registered",
                properties=waste_properties,
                user_id=user_id,
            )

        current_stock = calculate_stock(
            ingredient.id,
            db,
            location.id,
        )

        check_stock_threshold(
            db=db,
            ingredient=ingredient,
            location_id=location.id,
            previous_stock=available,
            current_stock=current_stock,
            user_id=user_id,
        )

        db.commit()

    except (SQLAlchemyError, ValueError, RuntimeError) as error:
        db.rollback()

        raise HTTPException(
            status_code=503,
            detail="Outbound order could not be recorded.",
        ) from error

    db.refresh(exit_record)

    return exit_record


@router.get(
    "/thresholds",
    response_model=list[InventoryThresholdResponse],
)
def get_thresholds(
    location_id: int | None = Query(
        default=None,
        ge=1,
        le=14,
    ),
    db: Session = Depends(get_db),
):
    query = select(InventoryThreshold)

    if location_id is not None:
        query = query.where(
            InventoryThreshold.location_id == location_id
        )

    return db.exec(query).all()


@router.put(
    "/thresholds",
    response_model=InventoryThresholdResponse,
)
def set_threshold(
    threshold_data: InventoryThresholdCreate,
    db: Session = Depends(get_db),
):
    ingredient = get_ingredient_or_404(
        threshold_data.ingredient_id,
        db,
        lock=True,
    )

    threshold = db.exec(
        select(InventoryThreshold).where(
            InventoryThreshold.ingredient_id == ingredient.id,
            InventoryThreshold.location_id
            == threshold_data.location_id,
        )
    ).first()

    if threshold is None:
        threshold = InventoryThreshold(
            ingredient_id=ingredient.id,
            location_id=threshold_data.location_id,
            threshold_quantity=threshold_data.threshold_quantity,
        )

    else:
        threshold.threshold_quantity = (
            threshold_data.threshold_quantity
        )

    try:
        db.add(threshold)
        db.commit()

    except SQLAlchemyError as error:
        db.rollback()

        raise HTTPException(
            status_code=503,
            detail="Threshold could not be saved.",
        ) from error

    db.refresh(threshold)

    return threshold


@router.get(
    "/products/{id}/prices",
    response_model=list[IngredientPriceRecordResponse],
)
def get_product_prices(
    id: int,
    location_id: int | None = Query(
        default=None,
        ge=1,
        le=14,
    ),
    db: Session = Depends(get_db),
):
    get_ingredient_or_404(id, db)

    query = select(IngredientPriceRecord).where(
        IngredientPriceRecord.ingredient_id == id
    )

    if location_id is not None:
        query = query.where(
            IngredientPriceRecord.location_id == location_id
        )

    query = query.order_by(
        IngredientPriceRecord.created_at.desc(),
        IngredientPriceRecord.id.desc(),
    )

    return db.exec(query).all()


@router.post("/products/{id}/stock")
def reject_direct_stock_edit(
    id: int,
    location_id: int = Query(
        ...,
        ge=1,
        le=14,
    ),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    ingredient = get_ingredient_or_404(
        id,
        db,
    )

    properties = build_event_properties(
        ingredient,
        location_id,
    )

    properties.update(
        {
            "operation_type": "direct_stock_edit",
            "rejection_result": "rejected",
        }
    )

    try:
        store_inventory_event(
            db=db,
            event_type="direct_stock_edit_rejected",
            properties=properties,
            user_id=str(current_user["id"]),
        )

        db.commit()

    except (SQLAlchemyError, ValueError, RuntimeError) as error:
        db.rollback()

        raise HTTPException(
            status_code=503,
            detail="Stock edit blocked. Audit storage unavailable.",
        ) from error

    raise HTTPException(
        status_code=409,
        detail=(
            "Direct stock edits are not allowed. "
            "Use inventory orders."
        ),
    )


@router.get(
    "/orders",
    response_model=list[IngredientOrderResponse],
)
def get_orders(
    location_id: int | None = Query(
        default=None,
        ge=1,
        le=14,
    ),
    db: Session = Depends(get_db),
):
    inbound_query = select(
        IngredientEntry,
        Ingredient,
    ).join(
        Ingredient,
        Ingredient.id == IngredientEntry.ingredient_id,
    )

    outbound_query = select(
        IngredientExit,
        Ingredient,
    ).join(
        Ingredient,
        Ingredient.id == IngredientExit.ingredient_id,
    )

    if location_id is not None:
        inbound_query = inbound_query.where(
            IngredientEntry.location_id == location_id
        )

        outbound_query = outbound_query.where(
            IngredientExit.location_id == location_id
        )

    inbound_entries = db.exec(inbound_query).all()
    outbound_exits = db.exec(outbound_query).all()

    orders = []

    for entry, ingredient in inbound_entries:
        orders.append(
            IngredientOrderResponse(
                id=entry.id,
                ingredient_id=entry.ingredient_id,
                ingredient_name=ingredient.name,
                type="inbound",
                quantity=entry.quantity,
                supplier_name=entry.supplier_name,
                supplier_id=entry.supplier_id,
                unit_price=entry.unit_price,
                currency=entry.currency,
                reason=None,
                waste_reason=None,
                location_id=entry.location_id,
                created_at=entry.created_at,
                user_uuid=entry.user_uuid,
            )
        )

    for exit_record, ingredient in outbound_exits:
        orders.append(
            IngredientOrderResponse(
                id=exit_record.id,
                ingredient_id=exit_record.ingredient_id,
                ingredient_name=ingredient.name,
                type="outbound",
                quantity=exit_record.quantity,
                supplier_name=None,
                supplier_id=None,
                unit_price=None,
                currency=exit_record.currency,
                reason=exit_record.reason,
                waste_reason=exit_record.waste_reason,
                unit_cost=exit_record.unit_cost,
                cost_reference=exit_record.cost_reference,
                location_id=exit_record.location_id,
                created_at=exit_record.created_at,
                user_uuid=exit_record.user_uuid,
            )
        )

    orders.sort(
        key=lambda order: order.created_at,
        reverse=True,
    )

    return orders