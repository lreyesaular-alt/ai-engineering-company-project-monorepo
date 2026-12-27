from uuid import UUID, uuid4

from celery.result import AsyncResult
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlmodel import Session

from services.api.async_task_registry import (
    get_owned_task,
    register_task,
)
from services.api.auth.dependencies import get_current_user
from services.api.database import get_db
from services.celery_app import celery_app
from services.tasks import test_async_task


router = APIRouter(tags=["Async Tasks"])


class TaskRequest(BaseModel):
    seconds: int = Field(default=5, ge=1, le=30)


@router.post(
    "/tasks",
    status_code=status.HTTP_202_ACCEPTED,
)
def create_task(
    payload: TaskRequest,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    task_id = uuid4()

    try:
        register_task(
            db=db,
            task_id=task_id,
            owner_id=str(current_user["id"]),
            task_name="brasaland.test_async_task",
        )

    except Exception as error:
        db.rollback()

        raise HTTPException(
            status_code=503,
            detail="No se pudo registrar la tarea.",
        ) from error

    try:
        test_async_task.apply_async(
            args=[payload.seconds],
            task_id=str(task_id),
        )

    except Exception as error:
        raise HTTPException(
            status_code=503,
            detail="No se pudo confirmar el envío de la tarea.",
        ) from error

    return {"task_id": str(task_id)}


@router.get("/tasks/{task_id}")
def get_task_status(
    task_id: UUID,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        record = get_owned_task(
            db=db,
            task_id=task_id,
            owner_id=str(current_user["id"]),
        )

    except Exception as error:
        raise HTTPException(
            status_code=503,
            detail="No se pudo consultar la tarea.",
        ) from error

    if record is None:
        raise HTTPException(
            status_code=404,
            detail="Tarea no encontrada.",
        )

    try:
        task = AsyncResult(
            str(task_id),
            app=celery_app,
        )

        task_state = task.state

        states = {
            "PENDING": "pending",
            "STARTED": "started",
            "SUCCESS": "success",
            "FAILURE": "failure",
            "RETRY": "pending",
            "REVOKED": "revoked",
        }

        response = {
            "task_id": str(task_id),
            "status": states.get(
                task_state,
                task_state.lower(),
            ),
        }

        if task_state == "SUCCESS":
            response["result"] = task.result

        elif task_state == "FAILURE":
            response["error"] = (
                "La tarea no pudo completarse."
            )

        return response

    except Exception as error:
        raise HTTPException(
            status_code=503,
            detail="No se pudo consultar el estado en Redis.",
        ) from error