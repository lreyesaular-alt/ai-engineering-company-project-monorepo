from uuid import uuid4

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    UploadFile,
)
from sqlmodel import Session

from services.api.async_task_registry import register_task
from services.api.auth.dependencies import get_current_user
from services.api.database import get_db
from services.async_storage import (
    UPLOAD_DIR,
    MAX_FILE_SIZE,
    get_upload_path,
    validate_upload_path,
)
from services.tasks import analyze_incidents_csv_task


router = APIRouter(tags=["Async Tasks"])


@router.post(
    "/api/incidents/analyze",
    status_code=202,
)
def analyze_incidents(
    file: UploadFile = File(...),
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    task_id = uuid4()
    file_path = get_upload_path(task_id)

    publication_attempted = False
    file_created = False

    try:
        if (
            not file.filename
            or not file.filename.lower().endswith(".csv")
        ):
            raise HTTPException(
                status_code=400,
                detail="El archivo debe ser un CSV.",
            )

        UPLOAD_DIR.mkdir(
            parents=True,
            exist_ok=True,
        )

        validate_upload_path(str(file_path), task_id)

        total_size = 0

        with file_path.open("xb") as destination:
            file_created = True

            while chunk := file.file.read(1024 * 1024):
                total_size += len(chunk)

                if total_size > MAX_FILE_SIZE:
                    raise HTTPException(
                        status_code=413,
                        detail="El CSV supera el límite de 10 MB.",
                    )

                destination.write(chunk)

        if total_size == 0:
            raise HTTPException(
                status_code=400,
                detail="El archivo está vacío.",
            )

        register_task(
            db=db,
            task_id=task_id,
            owner_id=str(current_user["id"]),
            task_name="brasaland.analyze_incidents_csv",
        )

        publication_attempted = True

        analyze_incidents_csv_task.apply_async(
            args=[str(file_path)],
            task_id=str(task_id),
        )

        return {"task_id": str(task_id)}

    except HTTPException:
        raise

    except Exception as error:
        db.rollback()

        raise HTTPException(
            status_code=503,
            detail="No se pudo confirmar el envío del análisis.",
        ) from error

    finally:
        try:
            if file_created and not publication_attempted:
                file_path.unlink(missing_ok=True)
        finally:
            file.file.close()