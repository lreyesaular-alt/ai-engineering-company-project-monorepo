"use client";

import { FormEvent, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { api } from "../../../../../lib/api";

const basePath = "/backoffice/inventory/products";

const categories = [
  ["MEAT", "Carne"],
  ["PRODUCE", "Producto fresco"],
  ["FRUITS", "Frutas"],
  ["VEGETABLES", "Verduras"],
  ["SAUCE", "Salsas"],
  ["BEVERAGE", "Bebidas"],
  ["PACKAGING", "Envases"],
  ["CLEANING", "Limpieza"],
  ["DAIRY", "Lácteos"],
  ["CHARCOAL", "Carbón"],
  ["FUEL", "Combustible"],
];

const fieldClass =
  "mt-2 w-full rounded-lg border border-zinc-300 bg-white p-3 text-zinc-900";

export default function NewProductPage() {
  const router = useRouter();

  const [name, setName] = useState("");
  const [sku, setSku] = useState("");
  const [unit, setUnit] = useState("kg");
  const [category, setCategory] = useState("FRUITS");
  const [country, setCountry] = useState("Colombia");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (saving) return;

    setError("");

    if (!name.trim() || !sku.trim() || !unit.trim() || !country.trim()) {
      setError("Completa todos los campos.");
      return;
    }

    setSaving(true);

    try {
      await api("/inventory/products", {
        method: "POST",
        body: JSON.stringify({
          name: name.trim(),
          sku: sku.trim().toUpperCase(),
          unit: unit.trim(),
          category,
          country: country.trim(),
        }),
      });

      router.push(basePath);
    } catch (err) {
      const message = err instanceof Error
        ? err.message
        : "No se pudo crear el producto.";

      setError(
        message === "Ingredient SKU already exists."
          ? "Ya existe un producto con ese SKU."
          : message
      );
    } finally {
      setSaving(false);
    }
  }

  return (
    <main className="min-h-screen bg-zinc-100 p-8 text-zinc-900">
      <div className="mx-auto max-w-2xl">
        <Link href={basePath} className="text-sm text-orange-700 hover:underline">
          Volver a productos
        </Link>

        <h1 className="my-6 text-3xl font-bold">
          Nuevo producto
        </h1>

        <form
          onSubmit={handleSubmit}
          className="space-y-5 rounded-xl border border-zinc-200 bg-white p-6 shadow-sm"
          style={{ colorScheme: "light" }}
        >
          <fieldset disabled={saving} className="space-y-5">
            <label className="block font-medium">
              Nombre del ingrediente
              <input
                className={fieldClass}
                value={name}
                onChange={(e) => setName(e.target.value)}
                required
              />
            </label>

            <label className="block font-medium">
              SKU
              <input
                className={fieldClass}
                value={sku}
                onChange={(e) => setSku(e.target.value)}
                required
              />
            </label>

            <label className="block font-medium">
              Unidad de medida
              <input
                className={fieldClass}
                value={unit}
                onChange={(e) => setUnit(e.target.value)}
                placeholder="kg, l, unidad..."
                required
              />
            </label>

            <label className="block font-medium">
              Categoría
              <select
                className={fieldClass}
                value={category}
                onChange={(e) => setCategory(e.target.value)}
              >
                {categories.map(([value, label]) => (
                  <option key={value} value={value}>{label}</option>
                ))}
              </select>
            </label>

            <label className="block font-medium">
              País del producto
              <input
                className={fieldClass}
                value={country}
                onChange={(e) => setCountry(e.target.value)}
                required
              />
            </label>
          </fieldset>

          <p className="text-sm text-zinc-600">
            El producto comienza sin existencias.
            Registra una entrada para incorporar stock.
          </p>

          {error && (
            <p role="alert" className="rounded-lg bg-red-50 p-3 text-red-800">
              {error}
            </p>
          )}

          <button
            type="submit"
            disabled={saving}
            className="w-full rounded-lg bg-orange-700 p-3 font-semibold text-white hover:bg-orange-800 disabled:opacity-50"
          >
            {saving ? "Guardando..." : "Crear producto"}
          </button>
        </form>
      </div>
    </main>
  );
}
