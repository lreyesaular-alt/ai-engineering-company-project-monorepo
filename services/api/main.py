from fastapi.exceptions import RequestValidationError
from fastapi.exception_handlers import request_validation_exception_handler
from starlette.responses import JSONResponse
from services.api.auth.guard import AuthGuard, RegistrationGuard
from fastapi import Depends
from services.api.auth.dependencies import get_current_user

import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from services.api.telemetry_guard import TelemetryGuard
from sqlmodel import Session, select

from services.api.auth.profiles_routes import router as profiles_router
from services.api.auth.routes import router as auth_router
from services.api.auth.users_routes import router as users_router
from services.api.database import engine
from services.api.models import Incident
from services.api.routers.inventory import router as inventory_router
from services.api.routers.incidents import router as incidents_router
from services.api.routers.incident_analysis import router as analysis_router
from services.api.routers.tasks import router as tasks_router
from services.api.routers.telemetry import router as telemetry_router
from services.reporting.router import router as reporting_router


app = FastAPI(
    title="Brasaland Incident API",
    description="API para analizar incidentes de Brasaland",
    version="1.0.0",
)


# ============================================================
# CORS
# ============================================================

app.add_middleware(TelemetryGuard)
app.add_middleware(AuthGuard)
app.add_middleware(RegistrationGuard)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        origin.strip()
        for origin in os.getenv(
            "CORS_ALLOWED_ORIGINS",
            "http://localhost:3000,"
            "http://127.0.0.1:3000,"
            "http://localhost:3001,"
            "http://127.0.0.1:3001,"
            "http://192.168.0.185:3001",
        ).split(",")
        if origin.strip()
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================
# HEALTH CHECK
# ============================================================

@app.get("/api/health")
def health_check():
    return {
        "status": "ok",
        "service": "brasaland-incident-api",
    }


# ============================================================
# INCIDENTS SUMMARY
# ============================================================

@app.get(
    "/api/incidents/summary",
    dependencies=[Depends(get_current_user)],
)
def incidents_summary():
    """
    Devuelve el resumen de incidentes utilizado por el dashboard.
    """

    with Session(engine) as db:
        incidents = db.exec(
            select(Incident)
        ).all()

    total_records = len(incidents)

    by_category = {}

    for incident in incidents:
        category = incident.category

        if category not in by_category:
            by_category[category] = 0

        by_category[category] += 1

    by_status = {}

    for incident in incidents:
        status = incident.status

        if status not in by_status:
            by_status[status] = 0

        by_status[status] += 1

    closed_incidents = [
        incident
        for incident in incidents
        if incident.status == "CLOSED"
    ]

    closed_scores = [
        incident.satisfaction_score
        for incident in closed_incidents
        if incident.satisfaction_score is not None
    ]

    average_satisfaction = (
        round(
            sum(closed_scores) / len(closed_scores),
            2,
        )
        if closed_scores
        else None
    )

    return {
        "total_records": total_records,
        "by_category": by_category,
        "by_status": by_status,
        "closed_incidents": len(closed_incidents),
        "average_satisfaction": average_satisfaction,
    }


# ============================================================
# ROUTERS DE AUTENTICACIÓN
# ============================================================

app.include_router(auth_router)
app.include_router(users_router)
app.include_router(profiles_router)


# ============================================================
# ROUTER DE INVENTARIO
# ============================================================

app.include_router(inventory_router)


# ============================================================
# ROUTERS DE TAREAS ASÍNCRONAS
# ============================================================

app.include_router(tasks_router)
app.include_router(analysis_router)


# ============================================================
# ROUTER DE INCIDENTES
# ============================================================

app.include_router(incidents_router)


# ============================================================
# ROUTER DE TELEMETRÍA
# ============================================================

app.include_router(telemetry_router)


# ============================================================
# ROUTER DE INFORMES DE NEGOCIO
# ============================================================

app.include_router(reporting_router)

@app.exception_handler(RequestValidationError)
async def safe_validation_handler(request, exc):
    if request.url.path.rstrip("/") in {"/auth/login", "/auth/register"}:
        return JSONResponse(
            status_code=422,
            content={"detail": "Email or password format is invalid"},
        )

    return await request_validation_exception_handler(request, exc)
