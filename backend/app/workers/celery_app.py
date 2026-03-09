"""
Celery application configuration for background task processing.
"""

import os

from celery import Celery

# Read broker URL from environment, falling back to the default Redis URL.
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

celery_app = Celery(
    "vibra360",
    broker=REDIS_URL,
    backend=REDIS_URL,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
)

# Auto-discover task modules inside the workers package.
celery_app.autodiscover_tasks(["app.workers"])
