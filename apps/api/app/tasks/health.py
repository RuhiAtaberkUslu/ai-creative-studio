"""Kuyruk altyapısını doğrulayan örnek görev."""

from app.tasks.celery_app import celery_app


@celery_app.task(name="app.tasks.health.ping")
def ping() -> str:
    """Worker'ın görev aldığını doğrular."""

    return "pong"
