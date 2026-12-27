from pydantic import ConfigDict, Field
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class IngredientCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=200)
    sku: str = Field(min_length=1, max_length=128)
    unit: str = Field(min_length=1, max_length=32)
    category: str = Field(min_length=1, max_length=64)
    country: str = Field(min_length=1, max_length=64)


class IngredientResponse(BaseModel):
    id: int
    name: str
    sku: str
    unit: str
    category: str
    country: str
    current_stock: float


class IngredientEntryCreate(BaseModel):
    ingredient_id: int
    quantity: float = Field(gt=0, allow_inf_nan=False)
    supplier_name: str
    location_id: int = Field(ge=1, le=14)
    user_uuid: str

    supplier_id: str | None = None
    unit_price: float | None = Field(
        default=None,
        gt=0,
        allow_inf_nan=False,
    )
    currency: Literal["COP", "USD"] | None = None


class IngredientEntryResponse(BaseModel):
    id: int
    ingredient_id: int
    quantity: float
    supplier_name: str
    location_id: int
    created_at: datetime
    user_uuid: str

    supplier_id: str | None = None
    unit_price: float | None = None
    currency: str | None = None


class IngredientExitCreate(BaseModel):
    ingredient_id: int
    quantity: float = Field(gt=0, allow_inf_nan=False)
    reason: str
    location_id: int = Field(ge=1, le=14)
    user_uuid: str

    waste_reason: str | None = None

    unit_cost: float | None = Field(
        default=None,
        gt=0,
        allow_inf_nan=False,
    )

    currency: Literal["COP", "USD"] | None = None

    cost_reference: str | None = Field(
        default=None,
        max_length=255,
    )

    @model_validator(mode="after")
    def validate_valuation(self):
        if self.cost_reference is not None:
            self.cost_reference = self.cost_reference.strip()

            if not self.cost_reference:
                raise ValueError(
                    "Cost reference cannot be empty."
                )

        fields = (
            self.unit_cost,
            self.currency,
            self.cost_reference,
        )

        has_valuation = any(
            value is not None for value in fields
        )

        if has_valuation:
            if self.reason != "waste":
                raise ValueError(
                    "Valuation is only allowed for waste orders."
                )

            if any(value is None for value in fields):
                raise ValueError(
                    "Unit cost, currency and cost reference "
                    "must be provided together."
                )

        return self


class IngredientExitResponse(BaseModel):
    id: int
    ingredient_id: int
    quantity: float
    reason: str
    location_id: int
    created_at: datetime
    user_uuid: str

    waste_reason: str | None = None
    unit_cost: float | None = None
    currency: str | None = None
    cost_reference: str | None = None


class IngredientOrderResponse(BaseModel):
    id: int
    ingredient_id: int
    ingredient_name: str
    type: str
    quantity: float
    supplier_name: str | None = None
    reason: str | None = None
    location_id: int
    created_at: datetime
    user_uuid: str

    supplier_id: str | None = None
    unit_price: float | None = None
    currency: str | None = None
    waste_reason: str | None = None
    unit_cost: float | None = None
    cost_reference: str | None = None


class InventoryThresholdCreate(BaseModel):
    ingredient_id: int
    location_id: int = Field(ge=1, le=14)
    threshold_quantity: float = Field(
        ge=0,
        allow_inf_nan=False,
    )


class InventoryThresholdResponse(BaseModel):
    id: int
    ingredient_id: int
    location_id: int
    threshold_quantity: float


class IngredientPriceRecordResponse(BaseModel):
    id: int
    ingredient_id: int
    supplier_id: str
    unit_price: float
    currency: str
    location_id: int
    created_at: datetime