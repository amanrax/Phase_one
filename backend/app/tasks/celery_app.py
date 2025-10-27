from celery import Celery
from app.config import settings

celery_app = Celery(
    "zambian_farmer_tasks",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=[
        # Add task modules here as we create them
        # "app.tasks.id_card_task",
    ]
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    task_acks_late=True,
    worker_prefetch_multiplier=1, # Ensures one task at a time
    timezone="UTC",
    enable_utc=True,
)

if __name__ == "__main__":
    celery_app.start()