import logging
import time

from services.celery_app import celery_app
from services.dlq import DLQTask
from services.api.incident_analysis import analyze_csv
from services.async_storage import (
    MAX_FILE_SIZE,
    validate_upload_path,
)

logger = logging.getLogger(__name__)


# ============================================================
# LIMPIEZA SEGURA DE ARCHIVOS CSV TEMPORALES
# ============================================================

class CSVTask(DLQTask):
    """
    Elimina exclusivamente el CSV autorizado de la tarea.

    SUCCESS: elimina el archivo.
    FAILURE: elimina el archivo.
    RETRY: conserva el archivo.
    """

    abstract = True

    def after_return(
        self,
        status,
        retval,
        task_id,
        args,
        kwargs,
        einfo,
    ):
        try:
            if status in ("SUCCESS", "FAILURE"):
                raw_path = (
                    args[0]
                    if args
                    else (kwargs or {}).get("file_path")
                )

                if raw_path:
                    file_path = validate_upload_path(
                        raw_path,
                        task_id,
                    )

                    file_path.unlink(missing_ok=True)

                    logger.info(
                        "task_id=%s state=%s CSV temporal eliminado",
                        task_id,
                        status,
                    )

        except ValueError:
            logger.warning(
                "task_id=%s limpieza bloqueada por ruta no autorizada",
                task_id,
            )

        except Exception:
            logger.error(
                "No se pudo limpiar el CSV de task_id=%s",
                task_id,
            )

        finally:
            super().after_return(
                status,
                retval,
                task_id,
                args,
                kwargs,
                einfo,
            )


# ============================================================
# TAREA DE PRUEBA ASINCRONA
# ============================================================

@celery_app.task(
    bind=True,
    base=DLQTask,
    name="brasaland.test_async_task",
    max_retries=3,
    autoretry_for=(ValueError,),
    retry_backoff=2,
    retry_backoff_max=60,
    retry_jitter=False,
)
def test_async_task(self, seconds: int = 5):
    start = time.monotonic()
    task_id = self.request.id
    attempt = self.request.retries + 1

    logger.info(
        "task_id=%s attempt=%s state=STARTED",
        task_id,
        attempt,
    )

    try:
        if not 1 <= seconds <= 30:
            raise ValueError(
                "La duracion debe estar entre 1 y 30 segundos."
            )

        time.sleep(seconds)

        result = {
            "message": "Tarea completada correctamente",
            "seconds": seconds,
        }

        logger.info(
            "task_id=%s attempt=%s state=SUCCESS duration=%.2fs",
            task_id,
            attempt,
            time.monotonic() - start,
        )

        return result

    except Exception:
        logger.error(
            "task_id=%s attempt=%s state=ERROR duration=%.2fs",
            task_id,
            attempt,
            time.monotonic() - start,
        )
        raise


# ============================================================
# ANALISIS ASINCRONO SEGURO DE INCIDENTES CSV
# ============================================================

@celery_app.task(
    bind=True,
    base=CSVTask,
    name="brasaland.analyze_incidents_csv",
    max_retries=3,
    autoretry_for=(OSError,),
    retry_backoff=2,
    retry_backoff_max=60,
    retry_jitter=False,
)
def analyze_incidents_csv_task(self, file_path: str):
    start = time.monotonic()
    task_id = self.request.id
    attempt = self.request.retries + 1

    logger.info(
        "task_id=%s attempt=%s state=STARTED",
        task_id,
        attempt,
    )

    try:
        safe_path = validate_upload_path(
            file_path,
            task_id,
        )

        if not safe_path.is_file():
            raise ValueError(
                "El CSV autorizado no existe o no es un archivo."
            )

        with safe_path.open("rb") as source:
            contents = source.read(MAX_FILE_SIZE + 1)

        if len(contents) > MAX_FILE_SIZE:
            raise ValueError(
                "El CSV supera el limite de 10 MB."
            )

        result = analyze_csv(contents)

        logger.info(
            "task_id=%s attempt=%s state=SUCCESS duration=%.2fs",
            task_id,
            attempt,
            time.monotonic() - start,
        )

        return result

    except Exception:
        logger.error(
            "task_id=%s attempt=%s state=ERROR duration=%.2fs",
            task_id,
            attempt,
            time.monotonic() - start,
        )
        raise

# ============================================================
# PIPELINE SEMANAL ASINCRONO
# ============================================================

@celery_app.task(
    base=DLQTask,
    name="brasaland.weekly_performance",
    soft_time_limit=840,
    time_limit=900,
)
def weekly_performance_task(week_start: str | None = None):
    from datetime import date, datetime, timedelta, timezone
    from data.pipelines.orchestration import (
        trigger_weekly_location_performance_flow,
    )

    if week_start is None:
        today = datetime.now(timezone.utc).date()
        week = today - timedelta(days=today.weekday() + 7)
    else:
        week = date.fromisoformat(week_start)

    return trigger_weekly_location_performance_flow(week)
