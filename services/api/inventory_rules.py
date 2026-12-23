from dataclasses import dataclass


@dataclass(frozen=True)
class InventoryLocation:
    id: int
    code: str
    country: str
    supplier_country: str
    currency: str


# Integration convention:
# Inventory IDs 1-10 correspond to Colombia.
# Inventory IDs 11-14 correspond to Florida.

LOCATIONS: dict[int, InventoryLocation] = {
    location_id: InventoryLocation(
        id=location_id,
        code=f"COL-{location_id:02d}",
        country="CO",
        supplier_country="Colombia",
        currency="COP",
    )
    for location_id in range(1, 11)
}

LOCATIONS.update(
    {
        location_id: InventoryLocation(
            id=location_id,
            code=f"FLA-{location_id - 10:02d}",
            country="US",
            supplier_country="USA",
            currency="USD",
        )
        for location_id in range(11, 15)
    }
)


CATEGORY_MAPPING: dict[str, str] = {
    "meat": "carne",
    "produce": "verduras_y_hortalizas",
    "fruits": "verduras_y_hortalizas",
    "vegetables": "verduras_y_hortalizas",
    "sauce": "salsas_y_condimentos",
    "beverage": "bebidas",
    "packaging": "packaging",
    "cleaning": "productos_limpieza",
    "dairy": "lacteos",
    "charcoal": "carbon_y_combustible",
    "fuel": "carbon_y_combustible",
    "carne": "carne",
    "verduras_y_hortalizas": "verduras_y_hortalizas",
    "salsas_y_condimentos": "salsas_y_condimentos",
    "bebidas": "bebidas",
    "productos_limpieza": "productos_limpieza",
    "lacteos": "lacteos",
    "carbon_y_combustible": "carbon_y_combustible",
}


def get_location(location_id: int) -> InventoryLocation:
    location = LOCATIONS.get(location_id)

    if location is None:
        raise ValueError(
            f"Invalid inventory location: {location_id}"
        )

    return location


def get_supplier_category(category: str) -> str:
    normalized = category.strip().casefold()

    supplier_category = CATEGORY_MAPPING.get(normalized)

    if supplier_category is None:
        raise ValueError(
            f"Unsupported ingredient category: {category}"
        )

    return supplier_category