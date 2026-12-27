from services.api.telemetry_guard import TelemetryGuard


class AuthGuard(TelemetryGuard):
    MAX_BODY = 8 * 1024
    MAX_REQUESTS = 10
    PATH = "/auth/login"
    LABEL = "Authentication"


class RegistrationGuard(AuthGuard):
    PATH = "/auth/register"
