"use client";

import { FormEvent, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { api } from "../../../lib/api";

const locations = [
  ...Array.from({ length: 10 }, (_, i) =>
    `COL-${String(i + 1).padStart(2, "0")}`
  ),
  ...Array.from({ length: 4 }, (_, i) =>
    `FLA-${String(i + 1).padStart(2, "0")}`
  ),
];

const categories = [
  ["CUSTOMER_COMPLAINT", "Queja de cliente"],
  ["EQUIPMENT", "Equipamiento"],
  ["SUPPLY", "Suministros"],
  ["FOOD_QUALITY", "Calidad de alimentos"],
  ["STAFF", "Personal"],
];

const fieldClass =
  "mt-2 w-full rounded-lg border border-zinc-300 bg-white p-3 text-zinc-900";

export default function NewIncidentPage() {
  const router = useRouter();
  const [location, setLocation] = useState("COL-01");
  const [category, setCategory] = useState("EQUIPMENT");
  const [description, setDescription] = useState("");
  const [reporter, setReporter] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (saving) return;

    setError("");

    if (description.trim().length < 5 || !reporter.trim()) {
      setError("Completa todos los campos correctamente.");
      return;
    }

    setSaving(true);

    try {
      const params = new URLSearchParams({
        location_id: location,
        category,
        description: description.trim(),
        reporter_id: reporter.trim(),
        status: "OPEN",
      });

      await api(`/api/incidents?${params.toString()}`, {
        method: "POST",
      });

      router.push("/incidents");
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "No se pudo registrar la incidencia."
      );
    } finally {
      setSaving(false);
    }
  }

  return (
    <main className="min-h-screen bg-zinc-100 p-8 text-zinc-900">
      <div className="mx-auto max-w-2xl">
        <Link href="/incidents" className="text-sm text-orange-700 hover:underline">
          Volver a incidentes
        </Link>

        <h1 className="my-6 text-3xl font-bold">
          Nueva incidencia
        </h1>

        <form
          onSubmit={handleSubmit}
          className="space-y-5 rounded-xl border border-zinc-200 bg-white p-6 shadow-sm"
          style={{ colorScheme: "light" }}
        >
          <fieldset disabled={saving} className="space-y-5">
            <label className="block font-medium">
              Local
              <select
                className={fieldClass}
                value={location}
                onChange={(e) => setLocation(e.target.value)}
                required
              >
                {locations.map((item) => (
                  <option key={item} value={item}>{item}</option>
                ))}
              </select>
            </label>

            <label className="block font-medium">
              Categoría
              <select
                className={fieldClass}
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                required
              >
                {categories.map(([value, label]) => (
                  <option key={value} value={value}>{label}</option>
                ))}
              </select>
            </label>

            <label className="block font-medium">
              Descripción
              <textarea
                className={fieldClass}
                rows={5}
                minLength={5}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                required
              />
            </label>

            <label className="block font-medium">
              Identificador del informante
              <input
                className={fieldClass}
                value={reporter}
                onChange={(e) => setReporter(e.target.value)}
                required
              />
            </label>
          </fieldset>

          <p className="text-sm text-zinc-600">
            Estado inicial: Abierto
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
            {saving ? "Guardando..." : "Registrar incidencia"}
          </button>
        </form>
      </div>
    </main>
  );
}
