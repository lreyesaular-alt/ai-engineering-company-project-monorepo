"use client";

import { useEffect, useState } from "react";
import { api } from "../../../lib/api";

type Report = {
  period: { from: string; to: string };
  metrics: {
    events_per_day: { date: string; count: number }[];
    error_rate_by_type: {
      date: string;
      event_type: string;
      total_events: number;
      error_events: number;
      error_rate: number;
    }[];
    api_latency_by_endpoint: {
      endpoint_id: string;
      request_count: number;
      average_latency_ms: number;
    }[];
  };
};

function MetricTable({
  title,
  headers,
  rows,
}: {
  title: string;
  headers: string[];
  rows: (string | number)[][];
}) {
  return (
    <section className="rounded-xl border border-zinc-200 bg-white p-5">
      <h2 className="mb-4 text-lg font-semibold">{title}</h2>
      {rows.length === 0 ? (
        <p className="text-sm text-zinc-500">Sin datos para este periodo.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-zinc-100">
              <tr>
                {headers.map((header) => (
                  <th key={header} scope="col" className="p-3">{header}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row, i) => (
                <tr key={i} className="border-b border-zinc-100">
                  {row.map((cell, j) => (
                    <td key={j} className="p-3">{cell}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

export default function TelemetryReportPage() {
  const [days, setDays] = useState(7);
  const [revision, setRevision] = useState(0);
  const [report, setReport] = useState<Report | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    const end = new Date();
    const start = new Date(end.getTime() - days * 86400000);
    const params = new URLSearchParams({
      start_date: start.toISOString(),
      end_date: end.toISOString(),
    });

    setLoading(true);
    setError("");
    setReport(null);

    async function load() {
      try {
        const response = await api(`/telemetry/report?${params}`, {
          signal: controller.signal,
        });
        const data: Report = await response.json();
        if (!controller.signal.aborted) setReport(data);
      } catch (err) {
        if (!controller.signal.aborted) {
          setError(err instanceof Error ? err.message : "Error al cargar el informe.");
        }
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }

    void load();
    return () => controller.abort();
  }, [days, revision]);

  const metrics = report?.metrics;
  const total = metrics?.events_per_day.reduce((n, r) => n + r.count, 0) ?? 0;
  const errors = metrics?.error_rate_by_type.reduce((n, r) => n + r.error_events, 0) ?? 0;
  const requests = metrics?.api_latency_by_endpoint.reduce((n, r) => n + r.request_count, 0) ?? 0;
  const weightedLatency = metrics?.api_latency_by_endpoint.reduce(
    (n, r) => n + r.average_latency_ms * r.request_count, 0
  ) ?? 0;

  const cards = [
    ["Eventos registrados", total.toLocaleString("es-ES")],
    ["Eventos de error", errors.toLocaleString("es-ES")],
    ["Peticiones medidas", requests.toLocaleString("es-ES")],
    ["Latencia media", requests ? `${(weightedLatency / requests).toFixed(2)} ms` : "Sin datos"],
  ];

  return (
    <main className="space-y-6 p-6 text-zinc-900">
      <header>
        <h1 className="text-2xl font-bold">Telemetría técnica</h1>
        <p className="mt-2 text-sm text-zinc-600">
          Actividad, errores y rendimiento de la API.
        </p>
      </header>

      <div className="flex flex-wrap items-end gap-4 rounded-xl bg-white p-4">
        <label className="flex flex-col gap-2 text-sm font-medium">
          Periodo (UTC)
          <select
            value={days}
            onChange={(e) => setDays(Number(e.target.value))}
            className="rounded-lg border border-zinc-300 bg-white p-2"
          >
            {[7, 14, 30, 90].map((n) => (
              <option key={n} value={n}>{n} días</option>
            ))}
          </select>
        </label>
        <button
          type="button"
          disabled={loading}
          onClick={() => setRevision((n) => n + 1)}
          className="rounded-lg bg-orange-600 px-4 py-2 text-white disabled:opacity-50"
        >
          Actualizar
        </button>
      </div>

      {loading && <p role="status">Cargando informe...</p>}
      {error && <p role="alert" className="rounded-lg bg-red-50 p-4 text-red-800">{error}</p>}

      {report && metrics && (
        <>
          <p className="text-xs text-zinc-500">
            Desde {report.period.from} hasta {report.period.to} (fin exclusivo).
          </p>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {cards.map(([label, value]) => (
              <div key={label} className="rounded-xl border border-zinc-200 bg-white p-5">
                <p className="text-sm text-zinc-600">{label}</p>
                <p className="mt-2 text-2xl font-bold">{value}</p>
              </div>
            ))}
          </div>

          <MetricTable
            title="Eventos por día"
            headers={["Fecha UTC", "Eventos"]}
            rows={metrics.events_per_day.map((r) => [r.date, r.count])}
          />
          <MetricTable
            title="Latencia por endpoint"
            headers={["Modulo", "Peticiones", "Media (ms)"]}
            rows={metrics.api_latency_by_endpoint.map((r) => [
              r.endpoint_id, r.request_count, r.average_latency_ms.toFixed(2),
            ])}
          />
          <MetricTable
            title="Errores por tipo de evento"
            headers={["Fecha UTC", "Tipo", "Eventos", "Errores", "Tasa"]}
            rows={metrics.error_rate_by_type.map((r) => [
              r.date, r.event_type, r.total_events, r.error_events, `${r.error_rate.toFixed(2)}%`,
            ])}
          />
          <p className="text-xs text-zinc-500">
            Las metricas representan eventos capturados, no todas las operaciones del sistema.
          </p>
        </>
      )}
    </main>
  );
}
