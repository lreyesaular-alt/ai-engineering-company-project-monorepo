
"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  getInventoryOrders,
  getInventoryLocation,
  formatInventoryMoney,
  INVENTORY_LOCATIONS,
  InventoryOrder,
} from "../../../../lib/inventory";
import { getToken } from "../../../../lib/auth";

const WASTE_LABELS: Record<string, string> = {
  expired: "Producto caducado",
  kitchen_error: "Error de cocina",
  theft_suspected: "Sospecha de sustracción",
};

const fieldClass =
  "w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-zinc-900 outline-none focus:border-zinc-500";

type MovementFilter =
  | "all"
  | "inbound"
  | "consumption"
  | "waste";

function formatDate(value: string) {
  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return value;
  }

  return date.toLocaleString("es-ES");
}

function getMovementLabel(order: InventoryOrder) {
  if (order.type === "inbound") {
    return "Entrada";
  }

  if (order.reason === "waste") {
    return "Merma";
  }

  if (order.reason === "consumption") {
    return "Consumo";
  }

  return "Salida";
}

function getMovementStyle(order: InventoryOrder) {
  if (order.type === "inbound") {
    return "bg-green-100 text-green-700";
  }

  if (order.reason === "waste") {
    return "bg-red-100 text-red-700";
  }

  return "bg-blue-100 text-blue-700";
}

function getUnitCost(order: InventoryOrder) {
  if (order.type === "inbound") {
    return order.unit_price;
  }

  if (order.reason === "waste") {
    return order.unit_cost;
  }

  return null;
}

function formatOrderCost(
  order: InventoryOrder,
  total = false
) {
  if (
    order.type === "outbound" &&
    order.reason === "consumption"
  ) {
    return "No aplicable";
  }

  const unitCost = getUnitCost(order);

  if (
    unitCost == null ||
    !Number.isFinite(unitCost) ||
    unitCost <= 0 ||
    (order.currency !== "COP" &&
      order.currency !== "USD")
  ) {
    return "No registrado";
  }

  const amount = total
    ? unitCost * order.quantity
    : unitCost;

  if (!Number.isFinite(amount) || amount < 0) {
    return "No registrado";
  }

  return formatInventoryMoney(
    amount,
    order.currency
  );
}

export default function InventoryOrdersPage() {
  const router = useRouter();

  const [orders, setOrders] = useState<InventoryOrder[]>([]);
  const [locationId, setLocationId] = useState("all");

  const [movementFilter, setMovementFilter] =
    useState<MovementFilter>("all");

  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [refresh, setRefresh] = useState(0);

  useEffect(() => {
    if (!getToken()) {
      router.replace("/login");
      return;
    }

    let active = true;

    async function loadOrders() {
      setLoading(true);
      setError("");
      setOrders([]);

      try {
        const data = await getInventoryOrders(
          locationId === "all"
            ? undefined
            : Number(locationId)
        );

        if (!active) return;

        setOrders(data);
      } catch (err) {
        if (!active) return;

        setError(
          err instanceof Error
            ? err.message
            : "No se pudo cargar el historial."
        );
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    }

    loadOrders();

    return () => {
      active = false;
    };
  }, [router, locationId, refresh]);

  const normalizedSearch =
    search.trim().toLocaleLowerCase("es");

  const filteredOrders = orders.filter((order) => {
    if (
      movementFilter === "inbound" &&
      order.type !== "inbound"
    ) {
      return false;
    }

    if (
      movementFilter === "consumption" &&
      (
        order.type !== "outbound" ||
        order.reason !== "consumption"
      )
    ) {
      return false;
    }

    if (
      movementFilter === "waste" &&
      (
        order.type !== "outbound" ||
        order.reason !== "waste"
      )
    ) {
      return false;
    }

    if (!normalizedSearch) {
      return true;
    }

    const location = getInventoryLocation(
      order.location_id
    );

    const searchable = [
      order.ingredient_name,
      order.supplier_name,
      order.cost_reference,
      location?.code,
      getMovementLabel(order),
      order.waste_reason
        ? WASTE_LABELS[order.waste_reason]
        : "",
    ]
      .filter(Boolean)
      .join(" ")
      .toLocaleLowerCase("es");

    return searchable.includes(normalizedSearch);
  });

  const inboundCount = filteredOrders.filter(
    (order) => order.type === "inbound"
  ).length;

  const consumptionCount = filteredOrders.filter(
    (order) =>
      order.type === "outbound" &&
      order.reason === "consumption"
  ).length;

  const wasteCount = filteredOrders.filter(
    (order) =>
      order.type === "outbound" &&
      order.reason === "waste"
  ).length;

  function reload() {
    setLoading(true);
    setOrders([]);
    setRefresh((current) => current + 1);
  }

  return (
    <main className="min-h-screen bg-zinc-100 p-8 text-zinc-900">
      <div className="mx-auto max-w-7xl">
        <header className="mb-6">
          <p className="text-sm text-zinc-500">
            BRASALAND
          </p>

          <h1 className="text-3xl font-bold text-zinc-900">
            Historial de órdenes
          </h1>

          <p className="mt-1 text-zinc-600">
            Consulta entradas, consumos y mermas con
            trazabilidad económica por establecimiento.
          </p>
        </header>

        <section className="mb-6 rounded-xl border border-zinc-200 bg-white p-5 shadow-sm">
          <div className="grid gap-4 md:grid-cols-3">
            <div>
              <label
                htmlFor="location-filter"
                className="mb-2 block text-sm font-medium"
              >
                Establecimiento
              </label>

              <select
                id="location-filter"
                value={locationId}
                onChange={(event) => {
                  setLoading(true);
                  setOrders([]);
                  setLocationId(event.target.value);
                }}
                className={fieldClass}
              >
                <option value="all">
                  Todos los establecimientos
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
                htmlFor="movement-filter"
                className="mb-2 block text-sm font-medium"
              >
                Tipo de movimiento
              </label>

              <select
                id="movement-filter"
                value={movementFilter}
                onChange={(event) =>
                  setMovementFilter(
                    event.target.value as MovementFilter
                  )
                }
                className={fieldClass}
              >
                <option value="all">
                  Todos los movimientos
                </option>

                <option value="inbound">
                  Entradas
                </option>

                <option value="consumption">
                  Consumos
                </option>

                <option value="waste">
                  Mermas
                </option>
              </select>
            </div>

            <div>
              <label
                htmlFor="search"
                className="mb-2 block text-sm font-medium"
              >
                Buscar movimiento
              </label>

              <input
                id="search"
                type="search"
                value={search}
                onChange={(event) =>
                  setSearch(event.target.value)
                }
                className={fieldClass}
                placeholder="Producto, proveedor..."
              />
            </div>
          </div>

          <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
            <p className="text-sm text-zinc-500">
              Filtra los movimientos registrados.
            </p>

            <button
              type="button"
              disabled={loading}
              onClick={reload}
              className="rounded-lg bg-black px-4 py-2 text-sm font-medium text-white hover:bg-zinc-800 disabled:opacity-50"
            >
              Actualizar historial
            </button>
          </div>
        </section>

        {!loading && !error && (
          <section className="mb-6 grid grid-cols-2 gap-4 lg:grid-cols-4">
            <div className="rounded-xl border border-zinc-200 bg-white p-5 shadow-sm">
              <p className="text-sm text-zinc-500">
                Movimientos
              </p>

              <p className="mt-2 text-3xl font-bold">
                {filteredOrders.length}
              </p>
            </div>

            <div className="rounded-xl border border-zinc-200 bg-white p-5 shadow-sm">
              <p className="text-sm text-zinc-500">
                Entradas
              </p>

              <p className="mt-2 text-3xl font-bold text-green-700">
                {inboundCount}
              </p>
            </div>

            <div className="rounded-xl border border-zinc-200 bg-white p-5 shadow-sm">
              <p className="text-sm text-zinc-500">
                Consumos
              </p>

              <p className="mt-2 text-3xl font-bold text-blue-700">
                {consumptionCount}
              </p>
            </div>

            <div className="rounded-xl border border-zinc-200 bg-white p-5 shadow-sm">
              <p className="text-sm text-zinc-500">
                Mermas
              </p>

              <p className="mt-2 text-3xl font-bold text-red-700">
                {wasteCount}
              </p>
            </div>
          </section>
        )}

        {loading && (
          <section
            role="status"
            className="rounded-xl border border-zinc-200 bg-white p-8 text-center shadow-sm"
          >
            Cargando historial...
          </section>
        )}

        {!loading && error && (
          <section
            role="alert"
            className="rounded-xl border border-red-200 bg-red-50 p-6"
          >
            <h2 className="font-semibold text-red-800">
              No se pudo cargar el historial
            </h2>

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
            {filteredOrders.length === 0 ? (
              <div className="p-8 text-center text-zinc-500">
                No hay movimientos que coincidan
                con los filtros seleccionados.
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[1100px] text-left text-sm">
                  <thead className="border-b border-zinc-200 bg-zinc-50">
                    <tr>
                      <th className="px-4 py-4">
                        Producto
                      </th>

                      <th className="px-4 py-4">
                        Cantidad
                      </th>

                      <th className="px-4 py-4">
                        Tipo
                      </th>

                      <th className="px-4 py-4">
                        Proveedor / Motivo
                      </th>

                      <th className="px-4 py-4">
                        Establecimiento
                      </th>

                      <th className="px-4 py-4">
                        Coste unitario
                      </th>

                      <th className="px-4 py-4">
                        Coste total
                      </th>

                      <th className="px-4 py-4">
                        Referencia
                      </th>

                      <th className="px-4 py-4">
                        Fecha
                      </th>

                      <th className="px-4 py-4">
                        Usuario
                      </th>
                    </tr>
                  </thead>

                  <tbody>
                    {filteredOrders.map((order) => {
                      const location =
                        getInventoryLocation(
                          order.location_id
                        );

                      return (
                        <tr
                          key={`${order.type}-${order.id}`}
                          className="border-b border-zinc-200 last:border-0 hover:bg-zinc-50"
                        >
                          <td className="px-4 py-4 font-medium">
                            {order.ingredient_name}

                            <p className="mt-1 text-xs text-zinc-500">
                              Orden #{order.id}
                            </p>
                          </td>

                          <td className="px-4 py-4 text-zinc-700">
                            {order.quantity}
                          </td>

                          <td className="px-4 py-4">
                            <span
                              className={`whitespace-nowrap rounded-full px-3 py-1 text-xs font-semibold ${getMovementStyle(
                                order
                              )}`}
                            >
                              {getMovementLabel(order)}
                            </span>
                          </td>

                          <td className="px-4 py-4 text-zinc-600">
                            {order.type === "inbound"
                              ? order.supplier_name ||
                                "No registrado"
                              : order.reason === "waste"
                                ? WASTE_LABELS[
                                    order.waste_reason ?? ""
                                  ] || "Motivo no registrado"
                                : order.reason === "consumption"
                                  ? "Consumo habitual"
                                  : "Motivo no registrado"}

                            {order.type === "inbound" &&
                              order.supplier_id && (
                                <p className="mt-1 text-xs text-zinc-500">
                                  ID: {order.supplier_id}
                                </p>
                              )}
                          </td>

                          <td className="px-4 py-4 text-zinc-600">
                            <p className="font-medium">
                              {location?.code ??
                                `Local ${order.location_id}`}
                            </p>

                            {location && (
                              <p className="mt-1 text-xs">
                                {location.country === "CO"
                                  ? "Colombia"
                                  : "Florida"}
                              </p>
                            )}
                          </td>

                          <td className="whitespace-nowrap px-4 py-4 text-zinc-600">
                            {formatOrderCost(order)}
                          </td>

                          <td className="whitespace-nowrap px-4 py-4 font-semibold">
                            {formatOrderCost(order, true)}
                          </td>

                          <td className="max-w-[200px] break-words px-4 py-4 text-zinc-600">
                            {order.reason === "waste"
                              ? order.cost_reference ||
                                "No registrado"
                              : "No aplicable"}
                          </td>

                          <td className="whitespace-nowrap px-4 py-4 text-zinc-600">
                            {formatDate(order.created_at)}
                          </td>

                          <td className="px-4 py-4 text-xs text-zinc-500">
                            {order.user_uuid}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}

            <footer className="border-t border-zinc-200 bg-zinc-50 p-4 text-xs leading-relaxed text-zinc-600">
              Los movimientos históricos pueden no disponer
              de valoración económica. En esos casos se
              muestra «No registrado». Las salidas por
              consumo no se contabilizan como mermas.
              Los importes se muestran en su moneda original,
              sin conversiones ni sumas entre COP y USD.
            </footer>
          </section>
        )}
      </div>
    </main>
  );
}
