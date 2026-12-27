
"use client";

import {
  FormEvent,
  Suspense,
  useEffect,
  useState,
} from "react";
import {
  useRouter,
  useSearchParams,
} from "next/navigation";
import {
  createInboundOrder,
  getIngredients,
  getEligibleSuppliers,
  getInventoryLocation,
  getUserUuid,
  formatInventoryMoney,
  INVENTORY_LOCATIONS,
  Ingredient,
  Supplier,
} from "../../../../../lib/inventory";
import { getToken } from "../../../../../lib/auth";

const fieldClass =
  "w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-zinc-900 placeholder:text-zinc-500 outline-none focus:border-zinc-500 disabled:bg-zinc-100 disabled:opacity-60";

const labelClass =
  "mb-2 block text-sm font-medium text-zinc-700";

function InboundPageContent() {
  const router = useRouter();
  const searchParams = useSearchParams();

  const [ingredients, setIngredients] = useState<Ingredient[]>([]);
  const [suppliers, setSuppliers] = useState<Supplier[]>([]);

  const [ingredientId, setIngredientId] = useState(
    searchParams.get("ingredient") ?? ""
  );

  const [locationId, setLocationId] = useState(() => {
    const requested = searchParams.get("location");

    return INVENTORY_LOCATIONS.some(
      (item) => String(item.id) === requested
    )
      ? requested!
      : "1";
  });
  const [supplierId, setSupplierId] = useState("");
  const [quantity, setQuantity] = useState("");
  const [unitPrice, setUnitPrice] = useState("");

  const [loading, setLoading] = useState(true);
  const [loadingSuppliers, setLoadingSuppliers] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  const [error, setError] = useState("");
  const [supplierError, setSupplierError] = useState("");
  const [message, setMessage] = useState("");
  const [refresh, setRefresh] = useState(0);

  const location = getInventoryLocation(Number(locationId));

  const ingredient = ingredients.find(
    (item) => String(item.id) === ingredientId
  );

  const supplier = suppliers.find(
    (item) => String(item.id) === supplierId
  );

  const amount = Number(quantity);
  const price = Number(unitPrice);
  const totalCost = amount * price;

  const validCost =
    Number.isFinite(amount) &&
    Number.isFinite(price) &&
    Number.isFinite(totalCost) &&
    amount > 0 &&
    price > 0 &&
    totalCost > 0;

  const canSubmit =
    !loading &&
    !loadingSuppliers &&
    !submitting &&
    !!ingredient &&
    !!supplier &&
    !!location &&
    supplier.currency === location.currency &&
    validCost;

  useEffect(() => {
    if (!getToken()) {
      router.replace("/login");
      return;
    }

    let active = true;

    async function load() {
      setLoading(true);
      setIngredients([]);
      setError("");

      try {
        const data = await getIngredients(Number(locationId));

        if (!active) return;

        setIngredients(data);

        setIngredientId((current) =>
          data.some(
            (item) => String(item.id) === current
          )
            ? current
            : ""
        );
      } catch (err) {
        if (!active) return;

        setError(
          err instanceof Error
            ? err.message
            : "No se pudieron cargar los ingredientes."
        );
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    }

    load();

    return () => {
      active = false;
    };
  }, [router, locationId, refresh]);

  useEffect(() => {
    let active = true;

    setSuppliers([]);
    setSupplierId("");
    setUnitPrice("");
    setSupplierError("");

    if (!ingredientId || loading) {
      setLoadingSuppliers(false);
      return;
    }

    async function loadSuppliers() {
      setLoadingSuppliers(true);

      try {
        const data = await getEligibleSuppliers(
          Number(ingredientId),
          Number(locationId)
        );

        if (!active) return;

        if (
          data.ingredient_id !== Number(ingredientId) ||
          data.location_id !== Number(locationId)
        ) {
          throw new Error(
            "Los proveedores no corresponden a la selección."
          );
        }

        setSuppliers(data.suppliers);
      } catch (err) {
        if (!active) return;

        setSupplierError(
          err instanceof Error
            ? err.message
            : "No se pudieron cargar los proveedores."
        );
      } finally {
        if (active) {
          setLoadingSuppliers(false);
        }
      }
    }

    loadSuppliers();

    return () => {
      active = false;
    };
  }, [ingredientId, locationId, loading]);

  function clearFeedback() {
    setError("");
    setMessage("");
  }

  async function handleSubmit(
    event: FormEvent<HTMLFormElement>
  ) {
    event.preventDefault();

    clearFeedback();

    if (
      !canSubmit ||
      !ingredient ||
      !supplier ||
      !location
    ) {
      setError(
        "Comprueba el ingrediente, proveedor, cantidad y precio."
      );
      return;
    }

    const userUuid = getUserUuid();

    if (!userUuid) {
      router.replace("/login");
      return;
    }

    try {
      setSubmitting(true);

      await createInboundOrder({
        ingredient_id: ingredient.id,
        quantity: amount,
        supplier_id: String(supplier.id),
        supplier_name: supplier.name,
        unit_price: price,
        currency: location.currency,
        location_id: location.id,
        user_uuid: userUuid,
      });

      setQuantity("");
      setUnitPrice("");
      setSupplierId("");

      setMessage(
        `Entrada registrada correctamente. Coste total: ${formatInventoryMoney(
          totalCost,
          location.currency
        )}.`
      );

      setRefresh((current) => current + 1);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "No se pudo registrar la entrada."
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="min-h-screen bg-zinc-100 p-8 text-zinc-900">
      <div className="mx-auto max-w-3xl">
        <header className="mb-6">
          <p className="text-sm text-zinc-500">
            BRASALAND
          </p>

          <h1 className="text-3xl font-bold text-zinc-900">
            Registrar orden de entrada
          </h1>

          <p className="mt-1 text-zinc-600">
            Registra una compra recibida de un proveedor
            autorizado para el establecimiento.
          </p>
        </header>

        <section className="rounded-xl border border-zinc-200 bg-white p-6 shadow-sm">
          <form
            onSubmit={handleSubmit}
            className="space-y-5"
          >
            <fieldset
              disabled={submitting}
              className="space-y-5"
            >
              <div>
                <label
                  htmlFor="location"
                  className={labelClass}
                >
                  Establecimiento receptor
                </label>

                <select
                  id="location"
                  value={locationId}
                  onChange={(event) => {
                    clearFeedback();
                    setLoading(true);
                    setSuppliers([]);
                    setSupplierId("");
                    setQuantity("");
                    setUnitPrice("");
                    setLocationId(event.target.value);
                  }}
                  className={fieldClass}
                >
                  {INVENTORY_LOCATIONS.map((item) => (
                    <option
                      key={item.id}
                      value={item.id}
                    >
                      {item.label}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label
                  htmlFor="ingredient"
                  className={labelClass}
                >
                  Ingrediente
                </label>

                <select
                  id="ingredient"
                  required
                  disabled={loading}
                  value={ingredientId}
                  onChange={(event) => {
                    clearFeedback();
                    setSuppliers([]);
                    setSupplierId("");
                    setQuantity("");
                    setUnitPrice("");
                    setIngredientId(event.target.value);
                  }}
                  className={fieldClass}
                >
                  <option value="">
                    {loading
                      ? "Cargando ingredientes..."
                      : "Selecciona un ingrediente"}
                  </option>

                  {ingredients.map((item) => (
                    <option
                      key={item.id}
                      value={item.id}
                    >
                      {item.name} · {item.sku}
                    </option>
                  ))}
                </select>

                {!loading && ingredient && (
                  <div className="mt-3 rounded-lg border border-zinc-200 bg-zinc-50 p-4">
                    <p className="text-sm text-zinc-600">
                      Existencias actuales en {location?.code}
                    </p>

                    <p className="mt-1 text-2xl font-bold">
                      {ingredient.current_stock}{" "}
                      {ingredient.unit}
                    </p>
                  </div>
                )}
              </div>

              <div>
                <label
                  htmlFor="supplier"
                  className={labelClass}
                >
                  Proveedor autorizado
                </label>

                <select
                  id="supplier"
                  required
                  disabled={
                    loading ||
                    loadingSuppliers ||
                    !ingredientId ||
                    suppliers.length === 0
                  }
                  value={supplierId}
                  onChange={(event) => {
                    clearFeedback();
                    setUnitPrice("");
                    setSupplierId(event.target.value);
                  }}
                  className={fieldClass}
                >
                  <option value="">
                    {loadingSuppliers
                      ? "Cargando proveedores..."
                      : "Selecciona un proveedor"}
                  </option>

                  {suppliers.map((item) => (
                    <option
                      key={item.id}
                      value={item.id}
                    >
                      {item.name}
                    </option>
                  ))}
                </select>

                {!loading &&
                  !loadingSuppliers &&
                  ingredientId &&
                  suppliers.length === 0 &&
                  !supplierError && (
                    <p className="mt-2 text-sm text-amber-700">
                      No hay proveedores autorizados para
                      este ingrediente y establecimiento.
                    </p>
                  )}

                {supplier && (
                  <div className="mt-3 rounded-lg border border-zinc-200 bg-zinc-50 p-4 text-sm">
                    <p className="font-medium">
                      Tarifa de referencia
                    </p>

                    <p className="mt-1 text-lg font-semibold">
                      {formatInventoryMoney(
                        supplier.rate_per_unit,
                        supplier.currency
                      )}
                    </p>

                    <p className="mt-1 text-zinc-600">
                      Introduce el precio real de la compra.
                      La tarifa de referencia no se aplicará
                      automáticamente.
                    </p>
                  </div>
                )}
              </div>

              <div className="grid gap-5 sm:grid-cols-2">
                <div>
                  <label
                    htmlFor="quantity"
                    className={labelClass}
                  >
                    Cantidad recibida
                    {ingredient
                      ? ` (${ingredient.unit})`
                      : ""}
                  </label>

                  <input
                    id="quantity"
                    type="number"
                    min="0.01"
                    step="any"
                    required
                    value={quantity}
                    onChange={(event) => {
                      clearFeedback();
                      setQuantity(event.target.value);
                    }}
                    className={fieldClass}
                    placeholder="Ej. 50"
                  />
                </div>

                <div>
                  <label
                    htmlFor="unit-price"
                    className={labelClass}
                  >
                    Precio unitario real
                  </label>

                  <input
                    id="unit-price"
                    type="number"
                    min="0.000001"
                    step="any"
                    required
                    value={unitPrice}
                    onChange={(event) => {
                      clearFeedback();
                      setUnitPrice(event.target.value);
                    }}
                    className={fieldClass}
                    placeholder="Introduce el precio"
                  />
                </div>
              </div>

              <div>
                <label
                  htmlFor="currency"
                  className={labelClass}
                >
                  Moneda de la operación
                </label>

                <input
                  id="currency"
                  readOnly
                  value={location?.currency ?? ""}
                  className={`${fieldClass} bg-zinc-100`}
                />

                <p className="mt-2 text-sm text-zinc-500">
                  La moneda viene determinada por el
                  establecimiento seleccionado.
                </p>
              </div>

              <div className="rounded-xl border border-orange-200 bg-orange-50 p-5">
                <p className="text-sm font-medium text-orange-800">
                  Coste total de la compra
                </p>

                <p className="mt-2 text-3xl font-bold text-zinc-900">
                  {validCost && location
                    ? formatInventoryMoney(
                        totalCost,
                        location.currency
                      )
                    : "Pendiente"}
                </p>

                <p className="mt-2 text-sm text-zinc-600">
                  Cantidad recibida × precio unitario real.
                </p>
              </div>
            </fieldset>

            {(error || supplierError) && (
              <div
                role="alert"
                className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700"
              >
                {error || supplierError}
              </div>
            )}

            {message && (
              <div
                role="status"
                className="rounded-lg border border-green-200 bg-green-50 p-4 text-sm text-green-700"
              >
                {message}
              </div>
            )}

            <button
              type="submit"
              disabled={!canSubmit}
              className="w-full rounded-lg bg-black px-4 py-3 font-medium text-white hover:bg-zinc-800 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {submitting
                ? "Registrando..."
                : "Registrar entrada"}
            </button>
          </form>
        </section>
      </div>
    </main>
  );
}

export default function InboundPage() {
  return (
    <Suspense
      fallback={
        <main className="min-h-screen bg-zinc-100 p-8 text-zinc-900">
          <div className="mx-auto max-w-3xl rounded-xl border border-zinc-200 bg-white p-8 text-center shadow-sm">
            <p className="text-zinc-600">
              Cargando...
            </p>
          </div>
        </main>
      }
    >
      <InboundPageContent />
    </Suspense>
  );
}
