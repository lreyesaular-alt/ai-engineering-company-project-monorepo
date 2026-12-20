import { getToken } from "./auth";

const TELEMETRY_ENDPOINT = (
  process.env.NEXT_PUBLIC_TELEMETRY_ENDPOINT ||
  "http://127.0.0.1:8000/telemetry/events"
).replace(/\/$/, "");

const SCHEMA_VERSION = "1.0.0";

const MAX_BATCH_SIZE = 20;
const FLUSH_INTERVAL = 10_000;
const MAX_QUEUE_SIZE = 100;
const MAX_RETRIES = 3;
const RETRY_BASE_DELAY = 1_000;
const MAX_RETRY_DELAY = 8_000;
const REQUEST_TIMEOUT = 5_000;

type TelemetryProperties = Record<string, unknown>;

type TelemetryEvent = {
  eventId: string;
  timestamp: string;
  sessionId: string | null;
  userId: string | null;
  event_type: string;
  schemaVersion: string;
  requestId: string | null;
  properties: TelemetryProperties;
};

let queue: TelemetryEvent[] = [];
let sessionId: string | null = null;
let flushTimer: ReturnType<typeof setInterval> | null = null;
let retryTimer: ReturnType<typeof setTimeout> | null = null;
let initialized = false;
let isFlushing = false;
let retryCount = 0;

function createId(): string {
  const bytes = new Uint8Array(16);

  crypto.getRandomValues(bytes);

  bytes[6] = (bytes[6] & 0x0f) | 0x40;
  bytes[8] = (bytes[8] & 0x3f) | 0x80;

  const hex = Array.from(
    bytes,
    (byte) => byte.toString(16).padStart(2, "0"),
  ).join("");

  return [
    hex.slice(0, 8),
    hex.slice(8, 12),
    hex.slice(12, 16),
    hex.slice(16, 20),
    hex.slice(20),
  ].join("-");
}

function getSessionId(): string {
  if (sessionId) return sessionId;

  const storageKey = "telemetry_session_id";

  try {
    sessionId = sessionStorage.getItem(storageKey);

    if (!sessionId) {
      sessionId = createId();
      sessionStorage.setItem(storageKey, sessionId);
    }
  } catch {
    sessionId = createId();
  }

  return sessionId;
}

function getCurrentUserId(): string | null {
  try {
    const token = getToken();

    if (!token) return null;

    const payload = token.split(".")[1];

    if (!payload) return null;

    const normalized = payload
      .replace(/-/g, "+")
      .replace(/_/g, "/");

    const padded = normalized.padEnd(
      normalized.length +
        (4 - normalized.length % 4) % 4,
      "=",
    );

    const decoded = JSON.parse(atob(padded));

    if (
      typeof decoded.exp === "number" &&
      decoded.exp <= Date.now() / 1000
    ) {
      return null;
    }

    if (
      typeof decoded.sub !== "string" &&
      typeof decoded.sub !== "number"
    ) {
      return null;
    }

    return String(decoded.sub) || null;
  } catch {
    return null;
  }
}

function createEvent(
  eventType: string,
  properties: TelemetryProperties,
): TelemetryEvent {
  return {
    eventId: createId(),
    timestamp: new Date().toISOString(),
    sessionId: getSessionId(),
    userId: getCurrentUserId(),
    event_type: eventType,
    schemaVersion: SCHEMA_VERSION,
    requestId: null,
    properties,
  };
}

function scheduleRetry(): void {
  if (retryTimer) return;

  const delay = Math.min(
    RETRY_BASE_DELAY * 2 ** (retryCount - 1),
    MAX_RETRY_DELAY,
  );

  retryTimer = setTimeout(() => {
    retryTimer = null;
    void flushTelemetry();
  }, delay);
}

export function track(
  eventType: string,
  properties: TelemetryProperties = {},
): void {
  if (typeof window === "undefined") return;

  try {
    const event = createEvent(eventType, properties);

    if (queue.length >= MAX_QUEUE_SIZE) {
      queue.shift();
    }

    queue.push(event);

    if (queue.length >= MAX_BATCH_SIZE) {
      void flushTelemetry();
    }
  } catch {
    console.warn("Telemetry event could not be created.");
  }
}

export async function flushTelemetry(): Promise<void> {
  if (
    typeof window === "undefined" ||
    isFlushing ||
    queue.length === 0 ||
    retryTimer
  ) {
    return;
  }

  isFlushing = true;

  const batch = queue.splice(0, MAX_BATCH_SIZE);
  const controller = new AbortController();

  const timeout = setTimeout(() => {
    controller.abort();
  }, REQUEST_TIMEOUT);

  try {
    const response = await fetch(TELEMETRY_ENDPOINT, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ events: batch }),
      signal: controller.signal,
      credentials: "omit",
    });

    if (response.ok) {
      retryCount = 0;
      return;
    }

    if (
      response.status >= 400 &&
      response.status < 500 &&
      response.status !== 408 &&
      response.status !== 429
    ) {
      console.warn(
        `Telemetry batch rejected: ${response.status}`,
      );

      retryCount = 0;
      return;
    }

    throw new Error(
      `Telemetry request failed: ${response.status}`,
    );
  } catch {
    retryCount += 1;

    if (retryCount <= MAX_RETRIES) {
      queue = [...batch, ...queue].slice(
        0,
        MAX_QUEUE_SIZE,
      );

      scheduleRetry();

      console.warn(
        "Telemetry delivery failed. Retry scheduled.",
      );
    } else {
      console.warn(
        "Telemetry retry limit reached. Batch discarded.",
      );

      retryCount = 0;
    }
  } finally {
    clearTimeout(timeout);
    isFlushing = false;
  }
}

function flushOnUnload(): void {
  if (
    queue.length === 0 ||
    typeof navigator === "undefined" ||
    typeof navigator.sendBeacon !== "function"
  ) {
    return;
  }

  while (queue.length > 0) {
    const batch = queue.splice(0, MAX_BATCH_SIZE);

    try {
      const blob = new Blob(
        [JSON.stringify({ events: batch })],
        { type: "application/json" },
      );

      if (!navigator.sendBeacon(TELEMETRY_ENDPOINT, blob)) {
        queue = [...batch, ...queue].slice(
          0,
          MAX_QUEUE_SIZE,
        );

        break;
      }
    } catch {
      queue = [...batch, ...queue].slice(
        0,
        MAX_QUEUE_SIZE,
      );

      break;
    }
  }
}

export function initializeTelemetry(): () => void {
  if (typeof window === "undefined" || initialized) {
    return () => {};
  }

  initialized = true;

  flushTimer = setInterval(() => {
    void flushTelemetry();
  }, FLUSH_INTERVAL);

  const handleVisibilityChange = () => {
    if (document.visibilityState === "hidden") {
      flushOnUnload();
    }
  };

  document.addEventListener(
    "visibilitychange",
    handleVisibilityChange,
  );

  window.addEventListener(
    "pagehide",
    flushOnUnload,
  );

  return () => {
    if (flushTimer) {
      clearInterval(flushTimer);
      flushTimer = null;
    }

    if (retryTimer) {
      clearTimeout(retryTimer);
      retryTimer = null;
    }

    document.removeEventListener(
      "visibilitychange",
      handleVisibilityChange,
    );

    window.removeEventListener(
      "pagehide",
      flushOnUnload,
    );

    initialized = false;
  };
}