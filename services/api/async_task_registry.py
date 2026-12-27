from uuid import UUID

from sqlmodel import Session

from services.api.async_task_models import AsyncTaskRecord


def register_task(
    db: Session,
    task_id: UUID,
    owner_id: str,
    task_name: str,
) -> AsyncTaskRecord:
    record = AsyncTaskRecord(
        task_id=task_id,
        owner_id=owner_id,
        task_name=task_name,
    )

    db.add(record)
    db.commit()

    return record


def get_owned_task(
    db: Session,
    task_id: UUID,
    owner_id: str,
) -> AsyncTaskRecord | None:
    record = db.get(AsyncTaskRecord, task_id)

    if record is None:
        return None

    if record.owner_id != owner_id:
        return None

    return record