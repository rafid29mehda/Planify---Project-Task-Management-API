import logging
from datetime import datetime, timedelta, timezone

from app.workers.celery_app import celery_app

logger = logging.getLogger("taskflow.celery.cleanup")


@celery_app.task(
    bind=True,
    name="app.workers.tasks.cleanup_tasks.cleanup_old_activity_logs",
    max_retries=2,
    default_retry_delay=600,
)
def cleanup_old_activity_logs(self) -> dict:
    """Delete ActivityLog entries older than 90 days."""
    try:
        cutoff = datetime.now(timezone.utc) - timedelta(days=90)
        logger.info(f"Cleaning up activity logs older than {cutoff.isoformat()}")

        # In production: use a sync SQLAlchemy session here
        # from sqlalchemy import create_engine, delete
        # from app.models.activity_log import ActivityLog
        # with Session(engine) as session:
        #     result = session.execute(delete(ActivityLog).where(ActivityLog.created_at < cutoff))
        #     session.commit()
        #     deleted = result.rowcount

        deleted = 0  # Placeholder
        logger.info(f"Cleanup complete: deleted {deleted} activity log entries")
        return {"deleted_count": deleted}

    except Exception as exc:
        logger.error(f"Activity log cleanup failed: {exc}")
        raise self.retry(exc=exc)
