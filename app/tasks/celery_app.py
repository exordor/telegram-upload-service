"""Celery application configuration for Telegram Upload Service."""

from celery import Celery

from app.config import get_settings


def create_celery_app() -> Celery:
    """Create and configure Celery application."""
    settings = get_settings()

    app = Celery(
        "telegram_upload_service",
        broker=settings.CELERY_BROKER_URL,
        backend=settings.CELERY_RESULT_BACKEND,
    )

    app.conf.update(
        # Task settings
        task_serializer="json",
        accept_content=["json"],
        result_serializer="json",
        timezone="UTC",
        enable_utc=True,

        # Task execution
        task_acks_late=True,  # Acknowledge after task completes
        task_reject_on_worker_lost=True,
        task_time_limit=3600,  # 1 hour hard limit
        task_soft_time_limit=3300,  # 55 minutes soft limit

        # Worker settings
        worker_prefetch_multiplier=1,  # One task per worker at a time for large files
        worker_concurrency=4,  # Number of concurrent workers

        # Result settings
        result_expires=86400,  # Results expire after 24 hours

        # Beat scheduler (if periodic tasks needed)
        # beat_schedule={},
    )

    # Auto-discover tasks
    app.autodiscover_tasks(["app.tasks"])

    return app


# Global Celery app instance
celery_app = create_celery_app()
