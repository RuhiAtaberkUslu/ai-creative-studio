"""Celery uygulaması ve görev kayıt yeri.

Uzun süren medya/AI işleri burada tanımlanır. İlk modülde yalnızca altyapının
çalıştığını doğrulayan ``ping`` görevi bulunur.
"""

from celery import Celery

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "ai_creative_studio",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=[
        "app.tasks.health",
        "app.tasks.brief",
        "app.tasks.imagegen",
        "app.tasks.oneclick",
        "app.tasks.storyboard",
        "app.tasks.motion",
    ],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="Europe/Istanbul",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    result_expires=60 * 60 * 24,
)
