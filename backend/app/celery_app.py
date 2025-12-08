from celery import Celery
import os
from dotenv import load_dotenv

load_dotenv()

# Create Celery app
celery_app = Celery(
    "workflow_engine",
    broker=os.getenv("CELERY_BROKER_URL", "redis://localhost:6379/0"),
    backend=os.getenv("CELERY_RESULT_BACKEND", "redis://localhost:6379/0"),
    include=["app.celery_tasks"]
)

# Configure Celery
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=30 * 60,  # 30 minutes
    task_soft_time_limit=25 * 60,  # 25 minutes
    worker_prefetch_multiplier=1,
    worker_max_tasks_per_child=1000,
    result_expires=3600,  # Results expire after 1 hour
)

# Optional: Configure routes for different task types
celery_app.conf.task_routes = {
    "app.celery_tasks.execute_workflow_task": {"queue": "workflows"},
    "app.celery_tasks.enrich_lead_task": {"queue": "enrichment"},
    "app.celery_tasks.find_email_task": {"queue": "enrichment"},
}

# Optional: Configure queues
celery_app.conf.task_queues = {
    "workflows": {
        "exchange": "workflows",
        "routing_key": "workflows",
    },
    "enrichment": {
        "exchange": "enrichment", 
        "routing_key": "enrichment",
    },
}
