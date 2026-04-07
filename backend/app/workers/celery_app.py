from celery import Celery
from celery.schedules import crontab
from app.config import settings

celery_app = Celery(
    "taskflow",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=[
        "app.workers.tasks.email_tasks",
        "app.workers.tasks.cleanup_tasks",
    ],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    beat_schedule={
        "send-daily-digest": {
            "task": "app.workers.tasks.email_tasks.send_daily_digest_email",
            "schedule": crontab(hour=8, minute=0),
            "options": {"queue": "scheduled"},
        },
        "cleanup-old-activity-logs": {
            "task": "app.workers.tasks.cleanup_tasks.cleanup_old_activity_logs",
            "schedule": crontab(hour=2, minute=0, day_of_week=0),  # Sunday 02:00 UTC
            "options": {"queue": "maintenance"},
        },
    },
    task_routes={
        "app.workers.tasks.email_tasks.send_task_assignment_email": {"queue": "notifications"},
        "app.workers.tasks.email_tasks.send_daily_digest_email": {"queue": "scheduled"},
        "app.workers.tasks.cleanup_tasks.cleanup_old_activity_logs": {"queue": "maintenance"},
    },
)
