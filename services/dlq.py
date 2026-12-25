import logging
import traceback
from pathlib import Path

from celery import Task
from sqlalchemy.dialects.postgresql import insert
from sqlmodel import Session

from services.api.database import engine
from services.api.dlq_models import DeadLetterTask

logger = logging.getLogger(__name__)


def build_safe_error(exc: Exception) -> str:
    lines = [
        f"Exception: {type(exc).__name__}"
    ]

    for frame in traceback.extract_tb(exc.__traceback__):
        filename = Path(frame.filename).name

        lines.append(
            f"{filename}:{frame.lineno} in {frame.name}"
        )

    return "\n".join(lines)


class DLQTask(Task):
    """Registra los fallos definitivos sin duplicar tareas."""

    abstract = True

    def on_failure(self, exc, task_id, args, kwargs, einfo):
        retry_count = self.request.retries

        try:
            record = DeadLetterTask(
                task_id=task_id,
                task_name=self.name,
                retry_count=retry_count,
                error=build_safe_error(exc),
            )

            statement = (
                insert(DeadLetterTask)
                .values(
                    task_id=record.task_id,
                    task_name=record.task_name,
                    retry_count=record.retry_count,
                    error=record.error,
                    failed_at=record.failed_at,
                )
                .on_conflict_do_nothing(
                    index_elements=["task_id"]
                )
                .returning(DeadLetterTask.id)
            )

            with Session(engine) as session:
                inserted_id = session.execute(
                    statement
                ).scalar_one_or_none()

                session.commit()

            if inserted_id is not None:
                logger.error(
                    "DLQ task_id=%s retries=%s state=FAILURE",
                    task_id,
                    retry_count,
                )
            else:
                logger.info(
                    "DLQ task_id=%s fallo ya registrado",
                    task_id,
                )

        except Exception:
            logger.error(
                "No se pudo guardar en DLQ task_id=%s",
                task_id,
            )

        finally:
            super().on_failure(
                exc,
                task_id,
                args,
                kwargs,
                einfo,
            )