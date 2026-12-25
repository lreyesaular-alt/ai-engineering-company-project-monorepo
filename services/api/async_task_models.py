from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import Column, DateTime
from sqlmodel import Field, SQLModel


class AsyncTaskRecord(SQLModel, table=True):
    __tablename__ = "async_task_registry"

    task_id: UUID = Field(primary_key=True)

    owner_id: str = Field(
        max_length=128,
        index=True,
    )

    task_name: str = Field(
        max_length=150,
    )

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(
            DateTime(timezone=True),
            nullable=False,
        ),
    )