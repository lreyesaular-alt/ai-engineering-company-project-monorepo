from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, UniqueConstraint
from sqlmodel import Field, SQLModel


class Incident(SQLModel, table=True):
    __tablename__ = "incidents"

    id: int | None = Field(
        default=None,
        primary_key=True,
    )

    location_id: str
    category: str
    description: str
    reporter_id: str
    status: str
    satisfaction_score: float | None = None

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
    )


class Ingredient(SQLModel, table=True):
    __tablename__ = "ingredients"

    id: int | None = Field(
        default=None,
        primary_key=True,
    )

    name: str

    sku: str = Field(
        unique=True,
        index=True,
    )

    unit: str
    category: str
    country: str


class IngredientEntry(SQLModel, table=True):
    __tablename__ = "ingredient_entries"

    id: int | None = Field(
        default=None,
        primary_key=True,
    )

    ingredient_id: int = Field(
        foreign_key="ingredients.id",
    )

    quantity: float
    supplier_name: str

    supplier_id: str | None = None
    unit_price: float | None = None
    currency: str | None = None

    location_id: int

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
    )

    user_uuid: str


class IngredientExit(SQLModel, table=True):
    __tablename__ = "ingredient_exits"

    __table_args__ = (
        CheckConstraint(
            "unit_cost IS NULL OR unit_cost > 0",
            name="ck_ingredient_exit_unit_cost",
        ),
        CheckConstraint(
            "currency IS NULL OR currency IN ('COP', 'USD')",
            name="ck_ingredient_exit_currency",
        ),
        CheckConstraint(
            """
            cost_reference IS NULL
            OR (
                LENGTH(TRIM(cost_reference)) > 0
                AND LENGTH(cost_reference) <= 255
            )
            """,
            name="ck_ingredient_exit_cost_reference",
        ),
        CheckConstraint(
            """
            (
                unit_cost IS NULL
                AND currency IS NULL
                AND cost_reference IS NULL
            )
            OR (
                reason = 'waste'
                AND unit_cost IS NOT NULL
                AND currency IS NOT NULL
                AND cost_reference IS NOT NULL
            )
            """,
            name="ck_ingredient_exit_valuation",
        ),
    )

    id: int | None = Field(
        default=None,
        primary_key=True,
    )

    ingredient_id: int = Field(
        foreign_key="ingredients.id",
    )

    quantity: float
    reason: str
    waste_reason: str | None = None

    unit_cost: float | None = Field(
        default=None,
        gt=0,
    )

    currency: str | None = None

    cost_reference: str | None = Field(
        default=None,
        max_length=255,
    )

    location_id: int

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
    )

    user_uuid: str


class InventoryThreshold(SQLModel, table=True):
    __tablename__ = "inventory_thresholds"

    __table_args__ = (
        UniqueConstraint(
            "ingredient_id",
            "location_id",
            name="uq_inventory_threshold_location",
        ),
        CheckConstraint(
            "threshold_quantity >= 0",
            name="ck_inventory_threshold_quantity",
        ),
        CheckConstraint(
            "location_id BETWEEN 1 AND 14",
            name="ck_inventory_threshold_location",
        ),
    )

    id: int | None = Field(
        default=None,
        primary_key=True,
    )

    ingredient_id: int = Field(
        foreign_key="ingredients.id",
    )

    location_id: int = Field(
        ge=1,
        le=14,
        index=True,
    )

    threshold_quantity: float = Field(ge=0)


class IngredientPriceRecord(SQLModel, table=True):
    __tablename__ = "ingredient_price_records"

    __table_args__ = (
        CheckConstraint(
            "unit_price > 0",
            name="ck_ingredient_price_positive",
        ),
        CheckConstraint(
            "currency IN ('COP', 'USD')",
            name="ck_ingredient_price_currency",
        ),
        CheckConstraint(
            "location_id BETWEEN 1 AND 14",
            name="ck_ingredient_price_location",
        ),
    )

    id: int | None = Field(
        default=None,
        primary_key=True,
    )

    ingredient_id: int = Field(
        foreign_key="ingredients.id",
    )

    supplier_id: str
    unit_price: float = Field(gt=0)
    currency: str

    location_id: int = Field(
        ge=1,
        le=14,
    )

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
    )