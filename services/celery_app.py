
import os

from celery import Celery
from celery.schedules import crontab


REDIS_URL = os.getenv(
    "REDIS_URL",
    "redis://127.0.0.1:6379/2",
)

celery_app = Celery(
    "brasaland",
    broker=REDIS_URL,
    backend=REDIS_URL,
)

celery_app.conf.update(
    task_track_started=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,

    task_time_limit=300,
    task_soft_time_limit=270,

    worker_prefetch_multiplier=1,

    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    result_accept_content=["json"],

    result_expires=86400,
    result_extended=False,

    task_remote_tracebacks=False,

    broker_connection_retry_on_startup=True,
)

if os.getenv("ENABLE_WEEKLY_SCHEDULE") != "1":
    celery_app.conf.imports = ("services.tasks",)


if os.getenv("ENABLE_WEEKLY_SCHEDULE") == "1":
    celery_app.conf.update(
        timezone="UTC",
        enable_utc=True,
        beat_schedule={
            "weekly-performance-monday": {
                "task": "brasaland.weekly_performance",
                "schedule": crontab(
                    minute=0,
                    hour=6,
                    day_of_week="monday",
                ),
                "options": {"expires": 3600},
            },
        },
    )
