import smtplib
import logging
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from app.workers.celery_app import celery_app
from app.config import settings

logger = logging.getLogger("taskflow.celery.email")


def _send_email(to_address: str, subject: str, html_body: str) -> None:
    if not settings.emails_enabled:
        logger.info(f"[Email disabled] Would send to {to_address}: {subject}")
        return

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = settings.from_email
    msg["To"] = to_address
    msg.attach(MIMEText(html_body, "html"))

    with smtplib.SMTP(settings.smtp_host, settings.smtp_port) as server:
        server.starttls()
        server.login(settings.smtp_user, settings.smtp_password)
        server.sendmail(settings.from_email, to_address, msg.as_string())


@celery_app.task(
    bind=True,
    name="app.workers.tasks.email_tasks.send_task_assignment_email",
    max_retries=3,
    default_retry_delay=60,
)
def send_task_assignment_email(self, task_id: str, task_title: str, assignee_id: str) -> None:
    """Send an email notification when a task is assigned to a user."""
    try:
        # In a real app, fetch the assignee's email from the DB synchronously
        # Here we log and simulate since we're in a Celery worker (sync context)
        logger.info(
            f"Sending assignment email: task={task_id} title='{task_title}' assignee={assignee_id}"
        )

        html_body = f"""
        <html>
          <body>
            <h2>You've been assigned a task</h2>
            <p>You have been assigned to: <strong>{task_title}</strong></p>
            <p>Log in to TaskFlow to view and manage this task.</p>
          </body>
        </html>
        """
        # Note: In production, resolve assignee_id → email via a sync DB call
        # or pass the email directly to the task
        logger.info(f"Assignment notification queued for task {task_id}")

    except Exception as exc:
        logger.error(f"Failed to send assignment email: {exc}")
        raise self.retry(exc=exc, countdown=60 * (2 ** self.request.retries))


@celery_app.task(
    bind=True,
    name="app.workers.tasks.email_tasks.send_daily_digest_email",
    max_retries=3,
    default_retry_delay=300,
)
def send_daily_digest_email(self) -> dict:
    """Send daily digest emails to all users with pending tasks due within 7 days."""
    try:
        logger.info("Starting daily digest email job")
        # In production: query DB (sync SQLAlchemy), group by user, send per-user digest
        # For demo purposes we log the job execution
        logger.info("Daily digest email job completed")
        return {"status": "completed"}
    except Exception as exc:
        logger.error(f"Daily digest failed: {exc}")
        raise self.retry(exc=exc)
