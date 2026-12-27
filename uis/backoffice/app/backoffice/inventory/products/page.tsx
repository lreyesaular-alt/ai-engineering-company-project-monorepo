
"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  getIngredients,
  getInventoryThresholds,
  saveInventoryThreshold,
  getIngredientPrices,
  getInventoryLocation,
  formatInventoryMoney,
  INVENTORY_LOCATIONS,
  Ingredient,
  InventoryThreshold,
  IngredientPriceRecord,
} from "../../../../lib/inventory";
import { getToken } from "../../../../lib/auth";

const fieldClass =
  "w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-zinc-900 outline-none focus:border-zinc-500 disabled:opacity-50";

function getCategoryLabel(category: string) {
  const labels: Record<string, string> = {
    meat: "Carne",
    produce: "Producto fresco",
    fruits: "Frutas",
    vegetables: "Verduras",
    sauce: "Salsas",
    beverage: "Bebidas",
    packaging: "Envases",
    cleaning: "Limpieza",
    dairy: "Lácteos",
    charcoal: "Carbón",
    fuel: "Combustible",
  };

  return labels[category.toLowerCase()] ?? category;
}

function formatDate(value: string) {
  const date = new Date(value);

  return Number.isNaN(date.getTime())
    ? value
    : date.toLocaleString("es-ES");
}

function getStockStatus(
  stock: number,
  threshold?: number
) {
  if (stock < 0) {
    return {
      label: "Stock negativo",
      style: "bg-red-100 text-red-700",
    };
  }

  if (stock === 0) {
    return {
      label: "Sin existencias",
      style: "bg-red-100 text-red-700",
    };
  }

  if (threshold === undefined) {
    return {
      label: "Sin umbral configurado",
      style: "bg-zinc-100 text-zinc-700",
    };
  }

  if (stock <= threshold) {
    return {
      label: "Stock bajo",
      style: "bg-amber-100 text-amber-800",
    };
  }

  return {
    label: "Stock saludable",
    style: "bg-green-100 text-green-700",
  };
}

export default function InventoryProductsPage() {
  const router = useRouter();

  const [ingredients, setIngredients] =
    useState<Ingredient[]>([]);

  const [thresholds, setThresholds] =
    useState<InventoryThreshold[]>([]);

  const [prices, setPrices] =
    useState<IngredientPriceRecord[]>([]);

  const [locationId, setLocationId] =
    useState("all");

  const [search, setSearch] = useState("");
  const [selectedId, setSelectedId] =
    useState<number | null>(null);

  const [thresholdValue, setThresholdValue] =
    useState("");

  const [loading, setLoading] = useState(true);
  const [loadingPrices, setLoadingPrices] =
    useState(false);

  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [detailError, setDetailError] = useState("");
  const [priceError, setPriceError] = useState("");
  const [message, setMessage] = useState("");
  const [refresh, setRefresh] = useState(0);

  const location =
    locationId === "all"
      ? undefined
      : getInventoryLocation(Number(locationId));

  const selectedIngredient = ingredients.find(
    (item) => item.id === selectedId
  );

  const normalizedSearch =
    search.trim().toLocaleLowerCase("es");

  const filteredIngredients = ingredients.filter(
    (item) =>
      [
        item.name,
        item.sku,
        getCategoryLabel(item.category),
        item.country,
      ]
        .join(" ")
        .toLocaleLowerCase("es")
        .includes(normalizedSearch)
  );

  function findThreshold(ingredientId: number) {
    if (!location) return undefined;

    return thresholds.find(
      (item) =>
        item.ingredient_id === ingredientId &&
        item.location_id === location.id
    );
  }

  const lowStockCount = filteredIngredients.filter(
    (item) => {
      const threshold = findThreshold(item.id);

      return (
        item.current_stock > 0 &&
        threshold !== undefined &&
        item.current_stock <=
          threshold.threshold_quantity
      );
    }
  ).length;

  const emptyStockCount = filteredIngredients.filter(
    (item) => item.current_stock <= 0
  ).length;

  useEffect(() => {
    if (!getToken()) {
      router.replace("/login");
      return;
    }

    let active = true;

    async function load() {
      setLoading(true);
      setError("");
      setIngredients([]);
      setThresholds([]);

      const local =
        locationId === "all"
          ? undefined
          : Number(locationId);

      try {
        const [products, limits] = await Promise.all([
          getIngredients(local),
          local === undefined
            ? Promise.resolve([])
            : getInventoryThresholds(local),
        ]);

        if (!active) return;

        setIngredients(products);
        setThresholds(limits);
      } catch (err) {
        if (!active) return;

        setError(
          err instanceof Error
            ? err.message
            : "No se pudo cargar el inventario."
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

    setPrices([]);
    setPriceError("");

    if (selectedId === null) {
      setLoadingPrices(false);
      return;
    }

    async function loadPrices() {
      setLoadingPrices(true);

      try {
        const data = await getIngredientPrices(
          selectedId!,
          locationId === "all"
            ? undefined
            : Number(locationId)
        );

        if (!active) return;

        setPrices(data);
      } catch (err) {
        if (!active) return;

        setPriceError(
          err instanceof Error
            ? err.message
            : "No se pudo cargar el historial de precios."
        );
      } finally {
        if (active) {
          setLoadingPrices(false);
        }
      }
    }

    loadPrices();

    return () => {
      active = false;
    };
  }, [selectedId, locationId, refresh]);

  function closeDetails() {
    setSelectedId(null);
    setThresholdValue("");
    setDetailError("");
    setPriceError("");
    setMessage("");
    setPrices([]);
  }

  function openDetails(ingredient: Ingredient) {
    if (selectedId === ingredient.id) return;
    const threshold = findThreshold(ingredient.id);

    setSelectedId(ingredient.id);
    setDetailError("");
    setPriceError("");
    setMessage("");
    setPrices([]);
    setLoadingPrices(true);

    setThresholdValue(
      threshold
        ? String(threshold.threshold_quantity)
        : ""
    );
  }

  function reload() {
    closeDetails();
    setLoading(true);
    setRefresh((current) => current + 1);
  }

  const thresholdNumber = Number(thresholdValue);

  const validThreshold =
    thresholdValue.trim() !== "" &&
    Number.isFinite(thresholdNumber) &&
    thresholdNumber >= 0;

  async function handleSaveThreshold() {
    setDetailError("");
    setMessage("");

    if (
      !location ||
      !selectedIngredient ||
      !validThreshold ||
      saving
    ) {
      setDetailError(
        "Selecciona un establecimiento e introduce un umbral válido."
      );
      return;
    }

    try {
      setSaving(true);

      const saved = await saveInventoryThreshold({
        ingredient_id: selectedIngredient.id,
        location_id: location.id,
        threshold_quantity: thresholdNumber,
      });

      setThresholds((current) => [
        ...current.filter(
          (item) =>
            !(
              item.ingredient_id ===
                saved.ingredient_id &&
              item.location_id === saved.location_id
            )
        ),
        saved,
      ]);

      setThresholdValue(
        String(saved.threshold_quantity)
      );

      setMessage(
        "Umbral de existencias guardado correctamente."
      );
    } catch (err) {
      setDetailError(
        err instanceof Error
          ? err.message
          : "No se pudo guardar el umbral."
      );
    } finally {
      setSaving(false);
    }
  }

  function movementHref(
    type: "inbound" | "outbound",
    ingredientId: number
  ) {
    const params = new URLSearchParams({
      ingredient: String(ingredientId),
    });

    if (location) {
      params.set("location", String(location.id));
    }

    return `/backoffice/inventory/orders/${type}?${params.toString()}`;
  }

  return (
    <main className="min-h-screen bg-zinc-100 p-8 text-zinc-900">
      <div className="mx-auto max-w-7xl">
        <header className="mb-6">
          <p className="text-sm text-zinc-500">
            BRASALAND
          </p>

          <h1 className="text-3xl font-bold">
            Gestión de inventario
          </h1>

          <p className="mt-1 text-zinc-600">
            Consulta existencias, umbrales y precios
            de compra por establecimiento.
          </p>
          <Link
            href="/backoffice/inventory/products/new"
            className="mt-4 inline-flex rounded-lg bg-orange-700 px-4 py-2 font-semibold text-white hover:bg-orange-800"
          >
            + Nuevo producto
          </Link>

        </header>

        <section className="mb-6 rounded-xl border border-zinc-200 bg-white p-5 shadow-sm">
          <div className="grid gap-4 md:grid-cols-2">
            <div>
              <label
                htmlFor="location"
                className="mb-2 block text-sm font-medium"
              >
                Establecimiento
              </label>

              <select
                id="location"
                value={locationId}
                disabled={saving}
                onChange={(event) => {
                  closeDetails();
                  setLoading(true);
                  setIngredients([]);
                  setThresholds([]);
                  setLocationId(event.target.value);
                }}
                className={fieldClass}
              >
                <option value="all">
                  Existencias globales
                </option>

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
                htmlFor="search"
                className="mb-2 block text-sm font-medium"
              >
                Buscar ingrediente
              </label>

              <input
                id="search"
                type="search"
                value={search}
                onChange={(event) =>
                  setSearch(event.target.value)
                }
                className={fieldClass}
                placeholder="Nombre, SKU, categoría..."
              />
            </div>
          </div>

          <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
            <p className="text-sm text-zinc-600">
              {location
                ? `${location.label} · Moneda ${location.currency}`
                : "Vista global. Selecciona un local para configurar sus umbrales."}
            </p>

            <button
              type="button"
              disabled={loading || saving}
              onClick={reload}
              className="rounded-lg bg-black px-4 py-2 text-sm font-medium text-white hover:bg-zinc-800 disabled:opacity-50"
            >
              Actualizar inventario
            </button>
          </div>
        </section>

        {!loading && !error && (
          <section className="mb-6 grid gap-4 sm:grid-cols-3">
            <div className="rounded-xl border border-zinc-200 bg-white p-5 shadow-sm">
              <p className="text-sm text-zinc-500">
                Ingredientes
              </p>

              <p className="mt-2 text-3xl font-bold">
                {filteredIngredients.length}
              </p>
            </div>

            <div className="rounded-xl border border-zinc-200 bg-white p-5 shadow-sm">
              <p className="text-sm text-zinc-500">
                Stock bajo
              </p>

              <p className="mt-2 text-3xl font-bold text-amber-700">
                {location ? lowStockCount : "—"}
              </p>

              {!location && (
                <p className="mt-1 text-xs text-zinc-500">
                  Selecciona un establecimiento
                </p>
              )}
            </div>

            <div className="rounded-xl border border-zinc-200 bg-white p-5 shadow-sm">
              <p className="text-sm text-zinc-500">
                Sin stock disponible
              </p>

              <p className="mt-2 text-3xl font-bold text-red-700">
                {emptyStockCount}
              </p>
            </div>
          </section>
        )}

        {loading && (
          <section
            role="status"
            className="rounded-xl border border-zinc-200 bg-white p-8 text-center shadow-sm"
          >
            Cargando inventario...
          </section>
        )}

        {!loading && error && (
          <section
            role="alert"
            className="rounded-xl border border-red-200 bg-red-50 p-6"
          >
            <p className="font-semibold text-red-800">
              No se pudo cargar el inventario
            </p>

            <p className="mt-2 text-sm text-red-700">
              {error}
            </p>

            <button
              type="button"
              onClick={reload}
              className="mt-4 rounded-lg bg-red-700 px-4 py-2 text-sm font-medium text-white"
            >
              Reintentar
            </button>
          </section>
        )}

        {!loading && !error && (
          <section className="overflow-hidden rounded-xl border border-zinc-200 bg-white shadow-sm">
            <div className="overflow-x-auto">
              <table className="w-full min-w-[950px] text-left text-sm">
                <thead className="border-b border-zinc-200 bg-zinc-50">
                  <tr>
                    <th className="px-4 py-4">
                      Ingrediente
                    </th>
                    <th className="px-4 py-4">SKU</th>
                    <th className="px-4 py-4">
                      Categoría
                    </th>
                    <th className="px-4 py-4">
                      País del producto
                    </th>
                    <th className="px-4 py-4">
                      Existencias
                    </th>
                    <th className="px-4 py-4">
                      Umbral
                    </th>
                    <th className="px-4 py-4">
                      Acciones
                    </th>
                  </tr>
                </thead>

                <tbody>
                  {filteredIngredients.map((item) => {
                    const threshold =
                      findThreshold(item.id);

                    const stockStatus =
                      getStockStatus(
                        item.current_stock,
                        threshold?.threshold_quantity
                      );

                    return (
                      <tr
                        key={item.id}
                        className="border-b border-zinc-200 last:border-0 hover:bg-zinc-50"
                      >
                        <td className="px-4 py-4 font-medium">
                          {item.name}
                        </td>

                        <td className="px-4 py-4 text-zinc-600">
                          {item.sku}
                        </td>

                        <td className="px-4 py-4 text-zinc-600">
                          {getCategoryLabel(item.category)}
                        </td>

                        <td className="px-4 py-4 text-zinc-600">
                          {item.country}
                        </td>

                        <td className="px-4 py-4">
                          <p className="text-lg font-bold">
                            {item.current_stock} {item.unit}
                          </p>

                          <span
                            className={`mt-1 inline-block rounded-full px-3 py-1 text-xs font-medium ${stockStatus.style}`}
                          >
                            {!location &&
                            item.current_stock > 0
                              ? "Stock global"
                              : stockStatus.label}
                          </span>
                        </td>

                        <td className="px-4 py-4 text-zinc-600">
                          {!location
                            ? "Por establecimiento"
                            : threshold
                              ? `${threshold.threshold_quantity} ${item.unit}`
                              : "Sin configurar"}
                        </td>

                        <td className="px-4 py-4">
                          <div className="flex flex-wrap gap-2">
                            <Link
                              href={movementHref(
                                "inbound",
                                item.id
                              )}
                              className="rounded-lg bg-black px-3 py-2 text-xs font-medium text-white hover:bg-zinc-800"
                            >
                              Entrada
                            </Link>

                            <Link
                              href={movementHref(
                                "outbound",
                                item.id
                              )}
                              className="rounded-lg border border-zinc-300 bg-white px-3 py-2 text-xs font-medium hover:bg-zinc-100"
                            >
                              Salida
                            </Link>

                            <button
                              type="button"
                              disabled={saving}
                              onClick={() =>
                                openDetails(item)
                              }
                              className="rounded-lg border border-orange-300 bg-orange-50 px-3 py-2 text-xs font-medium text-orange-800 hover:bg-orange-100 disabled:opacity-50"
                            >
                              Umbral y precios
                            </button>
                          </div>
                        </td>
                      </tr>
                    );
                  })}

                  {filteredIngredients.length === 0 && (
                    <tr>
                      <td
                        colSpan={7}
                        className="px-5 py-10 text-center text-zinc-500"
                      >
                        No hay ingredientes que coincidan
                        con la búsqueda.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </section>
        )}

        {!loading &&
          !error &&
          selectedIngredient && (
            <section className="mt-6 space-y-6 rounded-xl border border-zinc-200 bg-white p-6 shadow-sm">
              <header className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <h2 className="text-xl font-bold">
                    {selectedIngredient.name}
                  </h2>

                  <p className="mt-1 text-sm text-zinc-600">
                    {selectedIngredient.sku} ·{" "}
                    {location?.label ?? "Todos los locales"}
                  </p>
                </div>

                <button
                  type="button"
                  disabled={saving}
                  onClick={closeDetails}
                  className="rounded-lg border border-zinc-300 px-4 py-2 text-sm font-medium disabled:opacity-50"
                >
                  Cerrar detalles
                </button>
              </header>

              <section className="rounded-xl border border-zinc-200 bg-zinc-50 p-5">
                <h3 className="font-semibold">
                  Umbral de existencias
                </h3>

                {location ? (
                  <>
                    <p className="mt-2 text-sm text-zinc-600">
                      Se genera una alerta cuando una salida
                      hace que las existencias pasen de
                      estar por encima del umbral a
                      alcanzarlo o quedar por debajo.
                    </p>

                    <div className="mt-4 flex flex-wrap items-end gap-3">
                      <div className="min-w-[180px] flex-1">
                        <label
                          htmlFor="threshold"
                          className="mb-2 block text-sm font-medium"
                        >
                          Umbral ({selectedIngredient.unit})
                        </label>

                        <input
                          id="threshold"
                          type="number"
                          min="0"
                          step="any"
                          disabled={saving}
                          value={thresholdValue}
                          onChange={(event) => {
                            setMessage("");
                            setDetailError("");
                            setThresholdValue(
                              event.target.value
                            );
                          }}
                          className={fieldClass}
                          placeholder="Introduce el umbral"
                        />
                      </div>

                      <button
                        type="button"
                        disabled={
                          saving || !validThreshold
                        }
                        onClick={handleSaveThreshold}
                        className="rounded-lg bg-black px-4 py-2 font-medium text-white disabled:cursor-not-allowed disabled:opacity-50"
                      >
                        {saving
                          ? "Guardando..."
                          : "Guardar umbral"}
                      </button>
                    </div>
                  </>
                ) : (
                  <p className="mt-2 text-sm text-zinc-600">
                    Selecciona un establecimiento concreto
                    para consultar y configurar su umbral.
                  </p>
                )}

                {detailError && (
                  <p
                    role="alert"
                    className="mt-3 text-sm text-red-700"
                  >
                    {detailError}
                  </p>
                )}

                {message && (
                  <p
                    role="status"
                    className="mt-3 text-sm text-green-700"
                  >
                    {message}
                  </p>
                )}
              </section>

              <section>
                <h3 className="text-lg font-semibold">
                  Historial de precios de compra
                </h3>

                <p className="mt-1 text-sm text-zinc-600">
                  Precios reales registrados en las
                  órdenes de entrada.
                </p>

                {loadingPrices && (
                  <p
                    role="status"
                    className="mt-4 text-sm text-zinc-600"
                  >
                    Cargando precios...
                  </p>
                )}

                {priceError && (
                  <p
                    role="alert"
                    className="mt-4 text-sm text-red-700"
                  >
                    {priceError}
                  </p>
                )}

                {!loadingPrices &&
                  !priceError &&
                  prices.length === 0 && (
                    <div className="mt-4 rounded-lg border border-zinc-200 bg-zinc-50 p-5 text-sm text-zinc-600">
                      Todavía no hay precios de compra
                      registrados para esta selección.
                    </div>
                  )}

                {!loadingPrices &&
                  !priceError &&
                  prices.length > 0 && (
                    <div className="mt-4 overflow-x-auto rounded-lg border border-zinc-200">
                      <table className="w-full text-left text-sm">
                        <thead className="border-b bg-zinc-50">
                          <tr>
                            <th className="px-4 py-3">
                              Fecha
                            </th>
                            <th className="px-4 py-3">
                              Establecimiento
                            </th>
                            <th className="px-4 py-3">
                              ID proveedor
                            </th>
                            <th className="px-4 py-3">
                              Precio unitario
                            </th>
                          </tr>
                        </thead>

                        <tbody>
                          {prices.map((record) => (
                            <tr
                              key={record.id}
                              className="border-b border-zinc-200 last:border-0"
                            >
                              <td className="whitespace-nowrap px-4 py-3">
                                {formatDate(record.created_at)}
                              </td>

                              <td className="px-4 py-3">
                                {getInventoryLocation(
                                  record.location_id
                                )?.code ??
                                  `Local ${record.location_id}`}
                              </td>

                              <td className="px-4 py-3">
                                {record.supplier_id}
                              </td>

                              <td className="whitespace-nowrap px-4 py-3 font-semibold">
                                {formatInventoryMoney(
                                  record.unit_price,
                                  record.currency
                                )}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
              </section>
            </section>
          )}
      </div>
    </main>
  );
}
