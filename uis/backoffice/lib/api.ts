
import { clearToken, getToken } from "./auth";
import { track } from "./telemetry";

const API_URL = (
  process.env.NEXT_PUBLIC_API_URL ||
  "http://127.0.0.1:8000"
).replace(/\/+$/, "");


function endpointId(path: string): string {
  const route = path.split(/[?#]/, 1)[0];

  const groups: [RegExp, string][] = [
    [/^\/auth(?:\/|$)/, "auth"],
    [/^\/profiles(?:\/|$)/, "profiles"],
    [/^\/users(?:\/|$)/, "users"],
    [/^\/api\/incidents(?:\/|$)/, "incidents"],
    [/^\/inventory(?:\/|$)/, "inventory"],
    [/^\/reporting(?:\/|$)/, "reporting"],
    [/^\/tasks(?:\/|$)/, "tasks"],
    [/^\/telemetry(?:\/|$)/, "telemetry"],
  ];

  return groups.find(([pattern]) => pattern.test(route))?.[1] ?? "other";
}

export async function api(
  path: string,
  init: RequestInit = {}
): Promise<Response> {
  const token = getToken();
  const headers = new Headers(init.headers);

  if (!headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const endpoint = endpointId(path);
  const method = (init.method ?? "GET").toUpperCase();
  const started = performance.now();

  let response: Response;

  try {
    response = await fetch(`${API_URL}${path}`, {
      ...init,
      headers,
    });
  } catch {
    if (endpoint !== "telemetry" && !init.signal?.aborted) {
      track("api_request_failed", {
        status_code: 0,
        endpoint_id: endpoint,
        error_category: "network_error",
      });
    }

    throw new Error(
      "No se pudo conectar con el servidor. Comprueba que la API esté ejecutándose."
    );
  }

  if (endpoint !== "telemetry") {
    if (["GET", "POST", "PUT", "PATCH", "DELETE"].includes(method)) {
      track("api_latency_recorded", {
        duration_ms: Math.max(0, performance.now() - started),
        status_code: response.status,
        endpoint_id: endpoint,
        http_method: method,
      });
    }

    if (!response.ok) {
      track("api_request_failed", {
        status_code: response.status,
        endpoint_id: endpoint,
        error_category: response.status >= 500 ? "server_error" : "http_error",
      });
    }
  }

  if (response.status === 401 && path !== "/auth/login") {
    clearToken();

    if (typeof window !== "undefined") {
      window.location.assign("/login");
    }

    throw new Error("Sesión no válida. Inicia sesión de nuevo.");
  }

  if (!response.ok) {
    let message = `Error del servidor (${response.status}).`;

    try {
      const data = await response.clone().json();

      if (typeof data?.detail === "string") {
        message = data.detail;
      } else if (typeof data?.message === "string") {
        message = data.message;
      }
    } catch {
      // La respuesta puede no contener JSON.
    }

    throw new Error(message);
  }

  return response;
}
