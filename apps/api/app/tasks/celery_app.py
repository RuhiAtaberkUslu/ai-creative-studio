"""Celery uygulaması ve görev kayıt yeri.

Uzun süren medya/AI işleri burada tanımlanır. İlk modülde yalnızca altyapının
çalıştığını doğrulayan ``ping`` görevi bulunur.
"""

from celery import Celery
from celery.schedules import crontab

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "ai_creative_studio",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=[
        "app.tasks.health",
        "app.tasks.agent",
        "app.tasks.analytics",
        "app.tasks.brand_extract",
        "app.tasks.brief",
        "app.tasks.community",
        "app.tasks.imagegen",
        "app.tasks.oneclick",
        "app.tasks.publishing",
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
    beat_schedule={
        # Haftalık dry-run planlama (Pazartesi 09:00). Yalnızca
        # AGENT_WEEKLY_ENABLED=true ise iş yapar (görev başında kontrol eder).
        "agent-weekly-planning": {
            "task": "app.tasks.agent.weekly_planning",
            "schedule": crontab(hour=9, minute=0, day_of_week=1),  # Pazartesi 09:00
        },
        # Günlük İçerik Direktörü döngüsü (08:00; AGENT_DIRECTOR_ENABLED ise).
        "agent-director-daily": {
            "task": "app.tasks.agent.director_daily",
            "schedule": crontab(hour=8, minute=0),
        },
        # Zamanı gelen onaylı içerikleri yayınla (her 5 dakika; META_ENABLED ise).
        "publish-due": {
            "task": "app.tasks.publishing.publish_due",
            "schedule": crontab(minute="*/5"),
        },
        # Yayınlanmış içeriklerin metriklerini topla (her 6 saat; ANALYTICS_ENABLED ise).
        "analytics-collect": {
            "task": "app.tasks.analytics.collect_due",
            "schedule": crontab(minute=0, hour="*/6"),
        },
        # Yorum/DM çek + otomatik cevap (her 5 dk; COMMUNITY_AUTO_REPLY_ENABLED ise).
        "community-sync": {
            "task": "app.tasks.community.sync_auto_reply",
            "schedule": crontab(minute="*/5"),
        },
    },
)
