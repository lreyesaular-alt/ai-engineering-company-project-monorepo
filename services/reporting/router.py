
from datetime import date
from uuid import uuid4
import logging

from fastapi import APIRouter, Depends, HTTPException

from services.api.auth.dependencies import get_current_user, require_admin
from sqlmodel import Session
from services.api.database import get_db
from services.api.async_task_registry import register_task
from services.tasks import weekly_performance_task



logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/reporting",
    tags=["reporting"],
)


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


@router.post("/pipeline-runs", status_code=202)
def trigger_pipeline_run(
    week_start: date,
    current_user=Depends(require_admin),
    db: Session = Depends(get_db),
):
    validate_week_start(week_start)
    task_id = uuid4()

    try:
        register_task(
            db=db,
            task_id=task_id,
            owner_id=str(current_user["id"]),
            task_name="brasaland.weekly_performance",
        )
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=503,
            detail="No se pudo registrar la tarea del pipeline.",
        ) from None

    try:
        weekly_performance_task.apply_async(
            args=[week_start.isoformat()],
            task_id=str(task_id),
        )
    except Exception:
        raise HTTPException(
            status_code=503,
            detail="No se pudo confirmar el envio del pipeline.",
        ) from None

    return {
        "task_id": str(task_id),
        "pipeline_name": "brasaland-weekly-performance",
        "week_start": week_start.isoformat(),
        "status": "pending",
    }
