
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
  createOutboundOrder,
  getIngredients,
  getInventoryLocation,
  getUserUuid,
  formatInventoryMoney,
  INVENTORY_LOCATIONS,
  Ingredient,
  WasteReason,
} from "../../../../../lib/inventory";
import { getToken } from "../../../../../lib/auth";

const fieldClass =
  "w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-zinc-900 placeholder:text-zinc-500 outline-none focus:border-zinc-500 disabled:bg-zinc-100 disabled:opacity-60";

const labelClass =
  "mb-2 block text-sm font-medium text-zinc-700";

const WASTE_REASONS: {
  value: WasteReason;
  label: string;
}[] = [
  {
    value: "expired",
    label: "Producto caducado",
  },
  {
    value: "kitchen_error",
    label: "Error de cocina",
  },
  {
    value: "theft_suspected",
    label: "Sospecha de sustracción",
  },
];

function OutboundPageContent() {
  const router = useRouter();
  const searchParams = useSearchParams();

  const [ingredients, setIngredients] = useState<Ingredient[]>([]);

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
  const [quantity, setQuantity] = useState("");

  const [reason, setReason] = useState<
    "consumption" | "waste"
  >("consumption");

  const [wasteReason, setWasteReason] = useState<
    WasteReason | ""
  >("");

  const [unitCost, setUnitCost] = useState("");
  const [costReference, setCostReference] = useState("");

  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [refresh, setRefresh] = useState(0);

  const location = getInventoryLocation(
    Number(locationId)
  );

  const ingredient = ingredients.find(
    (item) => String(item.id) === ingredientId
  );

  const availableStock =
    ingredient?.current_stock ?? 0;

  const amount = Number(quantity);
  const cost = Number(unitCost);
  const totalWasteCost = amount * cost;

  const isWaste = reason === "waste";

  const validQuantity =
    Number.isFinite(amount) && amount > 0;

  const exceedsStock =
    !loading &&
    !!ingredient &&
    validQuantity &&
    amount > availableStock;

  const validWasteCost =
    Number.isFinite(cost) &&
    Number.isFinite(totalWasteCost) &&
    cost > 0 &&
    totalWasteCost > 0;

  const validWaste =
    wasteReason !== "" &&
    validWasteCost &&
    costReference.trim().length > 0 &&
    costReference.trim().length <= 255;

  const canSubmit =
    !loading &&
    !submitting &&
    !!ingredient &&
    !!location &&
    validQuantity &&
    !exceedsStock &&
    (!isWaste || validWaste);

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
        const data = await getIngredients(
          Number(locationId)
        );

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
            : "No se pudieron consultar las existencias."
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

  function clearFeedback() {
    setError("");
    setMessage("");
  }

  function clearWasteFields() {
    setWasteReason("");
    setUnitCost("");
    setCostReference("");
  }

  async function handleSubmit(
    event: FormEvent<HTMLFormElement>
  ) {
    event.preventDefault();

    clearFeedback();

    if (!canSubmit || !ingredient || !location) {
      setError(
        "Comprueba el ingrediente, las existencias y los datos de la salida."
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

      await createOutboundOrder({
        ingredient_id: ingredient.id,
        quantity: amount,
        reason,
        location_id: location.id,
        user_uuid: userUuid,

        ...(isWaste && wasteReason
          ? {
              waste_reason: wasteReason,
              unit_cost: cost,
              currency: location.currency,
              cost_reference: costReference.trim(),
            }
          : {}),
      });

      setQuantity("");
      clearWasteFields();

      setMessage(
        isWaste
          ? `Merma registrada correctamente. Pérdida económica: ${formatInventoryMoney(
              totalWasteCost,
              location.currency
            )}.`
          : "Salida por consumo registrada correctamente."
      );

      setLoading(true);
      setRefresh((current) => current + 1);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "No se pudo registrar la salida."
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
            Registrar orden de salida
          </h1>

          <p className="mt-1 text-zinc-600">
            Registra el consumo o desperdicio de
            ingredientes por establecimiento.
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
                  Establecimiento
                </label>

                <select
                  id="location"
                  value={locationId}
                  onChange={(event) => {
                    clearFeedback();
                    clearWasteFields();
                    setQuantity("");
                    setLoading(true);
                    setIngredients([]);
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
                    clearWasteFields();
                    setQuantity("");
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
              </div>

              {!loading && ingredient && (
                <div className="rounded-lg border border-zinc-200 bg-zinc-50 p-4">
                  <p className="text-sm text-zinc-600">
                    Existencias disponibles en {location?.code}
                  </p>

                  <p className="mt-1 text-2xl font-bold">
                    {availableStock} {ingredient.unit}
                  </p>

                  {availableStock <= 0 && (
                    <p className="mt-2 text-sm text-red-700">
                      No hay existencias disponibles
                      para registrar una salida.
                    </p>
                  )}

                  {validQuantity && !exceedsStock && (
                    <p className="mt-2 text-sm text-zinc-600">
                      Existencias estimadas después de
                      la salida:{" "}
                      {Number(
                        (availableStock - amount).toFixed(6)
                      )}{" "}
                      {ingredient.unit}
                    </p>
                  )}
                </div>
              )}

              <div>
                <label
                  htmlFor="quantity"
                  className={labelClass}
                >
                  Cantidad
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
                  disabled={loading || !ingredient}
                  value={quantity}
                  onChange={(event) => {
                    clearFeedback();
                    setQuantity(event.target.value);
                  }}
                  className={`${fieldClass} ${
                    exceedsStock
                      ? "border-red-400 bg-red-50"
                      : ""
                  }`}
                  placeholder="Ej. 5"
                />

                {exceedsStock && (
                  <p
                    role="alert"
                    className="mt-2 text-sm font-medium text-red-700"
                  >
                    La cantidad supera las existencias
                    disponibles: {availableStock}{" "}
                    {ingredient?.unit}.
                  </p>
                )}
              </div>

              <div>
                <label
                  htmlFor="reason"
                  className={labelClass}
                >
                  Tipo de salida
                </label>

                <select
                  id="reason"
                  value={reason}
                  onChange={(event) => {
                    clearFeedback();
                    clearWasteFields();

                    setReason(
                      event.target.value as
                        | "consumption"
                        | "waste"
                    );
                  }}
                  className={fieldClass}
                >
                  <option value="consumption">
                    Consumo
                  </option>

                  <option value="waste">
                    Merma / desperdicio
                  </option>
                </select>
              </div>

              {isWaste && (
                <section className="space-y-5 rounded-xl border border-orange-200 bg-orange-50 p-5">
                  <div>
                    <h2 className="text-lg font-bold text-zinc-900">
                      Valoración económica de la merma
                    </h2>

                    <p className="mt-1 text-sm text-zinc-600">
                      Documenta el motivo y el coste real
                      del ingrediente perdido.
                    </p>
                  </div>

                  <div>
                    <label
                      htmlFor="waste-reason"
                      className={labelClass}
                    >
                      Motivo del desperdicio
                    </label>

                    <select
                      id="waste-reason"
                      required
                      value={wasteReason}
                      onChange={(event) => {
                        clearFeedback();

                        setWasteReason(
                          event.target.value as
                            | WasteReason
                            | ""
                        );
                      }}
                      className={fieldClass}
                    >
                      <option value="">
                        Selecciona un motivo
                      </option>

                      {WASTE_REASONS.map((item) => (
                        <option
                          key={item.value}
                          value={item.value}
                        >
                          {item.label}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div className="grid gap-5 sm:grid-cols-2">
                    <div>
                      <label
                        htmlFor="unit-cost"
                        className={labelClass}
                      >
                        Coste unitario real
                      </label>

                      <input
                        id="unit-cost"
                        type="number"
                        min="0.000001"
                        step="any"
                        required
                        value={unitCost}
                        onChange={(event) => {
                          clearFeedback();
                          setUnitCost(event.target.value);
                        }}
                        className={fieldClass}
                        placeholder="Introduce el coste"
                      />
                    </div>

                    <div>
                      <label
                        htmlFor="currency"
                        className={labelClass}
                      >
                        Moneda
                      </label>

                      <input
                        id="currency"
                        readOnly
                        value={location?.currency ?? ""}
                        className={`${fieldClass} bg-zinc-100`}
                      />
                    </div>
                  </div>

                  <div>
                    <label
                      htmlFor="cost-reference"
                      className={labelClass}
                    >
                      Referencia del coste
                    </label>

                    <input
                      id="cost-reference"
                      type="text"
                      required
                      maxLength={255}
                      value={costReference}
                      onChange={(event) => {
                        clearFeedback();
                        setCostReference(
                          event.target.value
                        );
                      }}
                      className={fieldClass}
                      placeholder="Ej. Factura FAC-001"
                    />

                    <p className="mt-2 text-sm text-zinc-600">
                      Identifica la factura, orden de compra
                      o documento que justifica el coste.
                    </p>
                  </div>

                  <div className="rounded-lg border border-orange-200 bg-white p-4">
                    <p className="text-sm font-medium text-orange-800">
                      Pérdida económica total
                    </p>

                    <p className="mt-2 text-3xl font-bold text-zinc-900">
                      {validQuantity &&
                      validWasteCost &&
                      location
                        ? formatInventoryMoney(
                            totalWasteCost,
                            location.currency
                          )
                        : "Pendiente"}
                    </p>

                    <p className="mt-2 text-sm text-zinc-600">
                      Cantidad desperdiciada × coste
                      unitario real.
                    </p>
                  </div>
                </section>
              )}

              {!isWaste && (
                <div className="rounded-lg border border-zinc-200 bg-zinc-50 p-4 text-sm text-zinc-600">
                  Las salidas por consumo reducen las
                  existencias, pero no se registran como
                  pérdidas por desperdicio.
                </div>
              )}
            </fieldset>

            {error && (
              <div
                role="alert"
                className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700"
              >
                {error}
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
                : isWaste
                  ? "Registrar merma"
                  : "Registrar salida"}
            </button>
          </form>
        </section>
      </div>
    </main>
  );
}

export default function OutboundPage() {
  return (
    <Suspense
      fallback={
        <main className="min-h-screen bg-zinc-100 p-8 text-zinc-900">
          <div className="mx-auto max-w-3xl rounded-xl border border-zinc-200 bg-white p-8 text-center shadow-sm">
            <p className="text-zinc-600">
              Cargando formulario...
            </p>
          </div>
        </main>
      }
    >
      <OutboundPageContent />
    </Suspense>
  );
}
