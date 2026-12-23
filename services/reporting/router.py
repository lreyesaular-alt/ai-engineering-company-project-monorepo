
from datetime import date
import logging

from fastapi import APIRouter, Depends, HTTPException

from services.api.auth.dependencies import get_current_user


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/reporting",
    tags=["reporting"],
)


def require_admin(current_user=Depends(get_current_user)):
    """Restringe la ejecucion del pipeline a administradores."""
    if current_user.get("role") != "admin":
        raise HTTPException(
            status_code=403,
            detail="Se requieren permisos de administrador.",
        )

    return current_user


def validate_week_start(week_start: date) -> None:
    """Comprueba que la fecha corresponda a un lunes."""
    if week_start.weekday() != 0:
        raise HTTPException(
            status_code=422,
            detail="week_start debe corresponder a un lunes.",
        )


@router.get("/weekly-location-performance")
def weekly_location_performance(
    week_start: date,
    current_user=Depends(get_current_user),
):
    validate_week_start(week_start)

    from data.pipelines.reporting_queries import (
        get_weekly_location_performance,
    )

    try:
        locations = get_weekly_location_performance(week_start)
    except Exception:
        logger.error("No se pudieron consultar los indicadores semanales.")
        raise HTTPException(
            status_code=503,
            detail="Servicio de informes no disponible.",
        ) from None

    return {
        "week_start": week_start.isoformat(),
        "locations": locations,
    }


@router.get("/pipeline-runs/latest")
def latest_pipeline_run(
    current_user=Depends(get_current_user),
):
    from data.pipelines.run_registry import get_latest_pipeline_run

    try:
        run = get_latest_pipeline_run()
    except Exception:
        logger.error("No se pudo consultar el historial del pipeline.")
        raise HTTPException(
            status_code=503,
            detail="Historial de ejecuciones no disponible.",
        ) from None

    if run is None:
        raise HTTPException(
            status_code=404,
            detail="No existen ejecuciones registradas.",
        )

    result = dict(run)

    # No exponer detalles internos de errores a los usuarios.
    result["error_message"] = (
        "La ejecucion del pipeline ha fallado."
        if result.get("status") == "failed"
        else None
    )

    return result


@router.post("/pipeline-runs")
def trigger_pipeline_run(
    week_start: date,
    current_user=Depends(require_admin),
):
    validate_week_start(week_start)

    from data.pipelines.orchestration import (
        trigger_weekly_location_performance_flow,
    )

    try:
        return trigger_weekly_location_performance_flow(week_start)
    except Exception:
        logger.error(
            "Fallo del pipeline semanal para %s.",
            week_start.isoformat(),
        )
        raise HTTPException(
            status_code=500,
            detail=(
                "El pipeline ha fallado. "
                "Consulte el historial de ejecuciones."
            ),
        ) from None
