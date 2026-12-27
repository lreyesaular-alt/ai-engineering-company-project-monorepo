from collections import deque
from threading import Lock
from time import monotonic

from starlette.responses import JSONResponse


class TelemetryGuard:
    PATH = "/telemetry/events"
    LABEL = "Telemetry"
    MAX_BODY = 64 * 1024
    MAX_REQUESTS = 60
    WINDOW = 60
    MAX_CLIENTS = 4096

    def __init__(self, app):
        self.app = app
        self.clients = {}
        self.lock = Lock()

    def allow_request(self, ip):
        now = monotonic()

        with self.lock:
            for key, history in list(self.clients.items()):
                while history and history[0] <= now - self.WINDOW:
                    history.popleft()
                if not history:
                    del self.clients[key]

            if ip not in self.clients:
                if len(self.clients) >= self.MAX_CLIENTS:
                    return False
                self.clients[ip] = deque()

            history = self.clients[ip]

            if len(history) >= self.MAX_REQUESTS:
                return False

            history.append(now)
            return True

    async def __call__(self, scope, receive, send):
        if (
            scope["type"] != "http"
            or scope["method"] != "POST"
            or scope["path"].rstrip("/") != self.PATH
        ):
            await self.app(scope, receive, send)
            return

        client = scope.get("client")
        ip = client[0] if client else "unknown"

        if not self.allow_request(ip):
            response = JSONResponse(
                {"detail": f"{self.LABEL} rate limit exceeded"},
                status_code=429,
                headers={"Retry-After": "60"},
            )
            await response(scope, receive, send)
            return

        body = bytearray()

        while True:
            message = await receive()

            if message["type"] == "http.disconnect":
                return

            chunk = message.get("body", b"")

            if len(body) + len(chunk) > self.MAX_BODY:
                response = JSONResponse(
                    {"detail": f"{self.LABEL} payload too large"},
                    status_code=413,
                )
                await response(scope, receive, send)
                return

            body.extend(chunk)

            if not message.get("more_body", False):
                break

        delivered = False

        async def replay():
            nonlocal delivered

            if delivered:
                return await receive()

            delivered = True
            return {
                "type": "http.request",
                "body": bytes(body),
                "more_body": False,
            }

        await self.app(scope, replay, send)
