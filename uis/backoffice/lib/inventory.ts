import { api } from "./api";

export type Currency = "COP" | "USD";

export type WasteReason =
  | "expired"
  | "kitchen_error"
  | "theft_suspected";

export type InventoryLocation = {
  id: number;
  code: string;
  country: "CO" | "US";
  currency: Currency;
  label: string;
};

export const INVENTORY_LOCATIONS: InventoryLocation[] =
  Array.from({ length: 14 }, (_, index) => {
    const id = index + 1;
    const colombia = id <= 10;

    const code = colombia
      ? `COL-${String(id).padStart(2, "0")}`
      : `FLA-${String(id - 10).padStart(2, "0")}`;

    return {
      id,
      code,
      country: colombia ? "CO" : "US",
      currency: colombia ? "COP" : "USD",
      label: `${code} · ${colombia ? "Colombia" : "Florida"}`,
    };
  });

export function getInventoryLocation(id: number) {
  return INVENTORY_LOCATIONS.find(
    (location) => location.id === id
  );
}

export type Ingredient = {
  id: number;
  name: string;
  sku: string;
  unit: string;
  category: string;
  country: string;
  current_stock: number;
};

export type Supplier = {
  id: string;
  name: string;
  country: string;
  currency: Currency;
  rate_per_unit: number;
};

export type EligibleSuppliers = {
  ingredient_id: number;
  location_id: number;
  location_code: string;
  country: string;
  currency: Currency;
  suppliers: Supplier[];
};

export type InboundOrder = {
  id: number;
  ingredient_id: number;
  quantity: number;
  supplier_name: string;
  supplier_id: string | null;
  unit_price: number | null;
  currency: Currency | null;
  location_id: number;
  created_at: string;
  user_uuid: string;
};

export type OutboundOrder = {
  id: number;
  ingredient_id: number;
  quantity: number;
  reason: "consumption" | "waste";
  waste_reason: WasteReason | null;
  unit_cost: number | null;
  currency: Currency | null;
  cost_reference: string | null;
  location_id: number;
  created_at: string;
  user_uuid: string;
};

export type InventoryOrder = {
  id: number;
  ingredient_id: number;
  ingredient_name: string;
  type: "inbound" | "outbound";
  quantity: number;
  supplier_name: string | null;
  supplier_id: string | null;
  unit_price: number | null;
  currency: Currency | null;
  reason: string | null;
  waste_reason: WasteReason | null;
  unit_cost: number | null;
  cost_reference: string | null;
  location_id: number;
  created_at: string;
  user_uuid: string;
};

export type InventoryThreshold = {
  id: number;
  ingredient_id: number;
  location_id: number;
  threshold_quantity: number;
};

export type IngredientPriceRecord = {
  id: number;
  ingredient_id: number;
  supplier_id: string;
  location_id: number;
  unit_price: number;
  currency: Currency;
  created_at: string;
};

export type InboundOrderInput = {
  ingredient_id: number;
  quantity: number;
  supplier_name: string;
  supplier_id?: string;
  unit_price: number;
  currency: Currency;
  location_id: number;
  user_uuid: string;
};

export type OutboundOrderInput = {
  ingredient_id: number;
  quantity: number;
  reason: "consumption" | "waste";
  waste_reason?: WasteReason;
  unit_cost?: number;
  currency?: Currency;
  cost_reference?: string;
  location_id: number;
  user_uuid: string;
};

function withLocation(
  path: string,
  locationId?: number
): string {
  if (locationId === undefined) {
    return path;
  }

  return `${path}?location_id=${encodeURIComponent(
    String(locationId)
  )}`;
}

async function readList<T>(
  path: string
): Promise<T[]> {
  const response = await api(path);
  const data = await response.json();

  if (!Array.isArray(data)) {
    throw new Error(
      "La API no devolvió una lista válida."
    );
  }

  return data;
}

export async function getIngredients(
  locationId?: number
): Promise<Ingredient[]> {
  return readList<Ingredient>(
    withLocation("/inventory/products", locationId)
  );
}

export async function getIngredient(
  id: number,
  locationId?: number
): Promise<Ingredient> {
  const response = await api(
    withLocation(
      `/inventory/products/${id}`,
      locationId
    )
  );

  const data = await response.json();

  if (
    !data ||
    typeof data !== "object" ||
    Array.isArray(data)
  ) {
    throw new Error(
      "La API devolvió datos inválidos."
    );
  }

  return data;
}

export async function getEligibleSuppliers(
  ingredientId: number,
  locationId: number
): Promise<EligibleSuppliers> {
  const response = await api(
    withLocation(
      `/inventory/products/${ingredientId}/suppliers`,
      locationId
    )
  );

  const data = await response.json();

  if (!data || !Array.isArray(data.suppliers)) {
    throw new Error(
      "La API no devolvió proveedores válidos."
    );
  }

  return data;
}

export async function createInboundOrder(
  data: InboundOrderInput
): Promise<InboundOrder> {
  const response = await api(
    "/inventory/orders/inbound",
    {
      method: "POST",
      body: JSON.stringify(data),
    }
  );

  return response.json();
}

export async function createOutboundOrder(
  data: OutboundOrderInput
): Promise<OutboundOrder> {
  const response = await api(
    "/inventory/orders/outbound",
    {
      method: "POST",
      body: JSON.stringify(data),
    }
  );

  return response.json();
}

export async function getInventoryOrders(
  locationId?: number
): Promise<InventoryOrder[]> {
  return readList<InventoryOrder>(
    withLocation("/inventory/orders", locationId)
  );
}

export async function getInventoryThresholds(
  locationId?: number
): Promise<InventoryThreshold[]> {
  return readList<InventoryThreshold>(
    withLocation("/inventory/thresholds", locationId)
  );
}

export async function saveInventoryThreshold(data: {
  ingredient_id: number;
  location_id: number;
  threshold_quantity: number;
}): Promise<InventoryThreshold> {
  const response = await api(
    "/inventory/thresholds",
    {
      method: "PUT",
      body: JSON.stringify(data),
    }
  );

  return response.json();
}

export async function getIngredientPrices(
  ingredientId: number,
  locationId?: number
): Promise<IngredientPriceRecord[]> {
  return readList<IngredientPriceRecord>(
    withLocation(
      `/inventory/products/${ingredientId}/prices`,
      locationId
    )
  );
}

export function formatInventoryMoney(
  amount: number,
  currency: Currency
): string {
  return new Intl.NumberFormat("es-CO", {
    style: "currency",
    currency,
    currencyDisplay: "code",
    maximumFractionDigits: 2,
  }).format(amount);
}

export function getUserUuid(): string {
  if (typeof window === "undefined") {
    return "";
  }

  const token = localStorage.getItem("access_token");

  if (!token) {
    return "";
  }

  try {
    const payload = token.split(".")[1];

    if (!payload) {
      return "";
    }

    const normalized = payload
      .replace(/-/g, "+")
      .replace(/_/g, "/");

    const padded = normalized.padEnd(
      normalized.length +
        ((4 - (normalized.length % 4)) % 4),
      "="
    );

    const decoded = JSON.parse(atob(padded));

    return String(decoded.sub ?? "");
  } catch {
    return "";
  }
}