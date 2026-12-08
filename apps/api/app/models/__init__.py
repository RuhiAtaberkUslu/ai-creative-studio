"""Tüm modelleri tek yerden kaydeder.

Alembic autogenerate ve ``Base.metadata`` için tüm modellerin import edilmesi
gerekir.
"""

from app.db.base import Base
from app.models.agent import AgentRun
from app.models.analytics import PerformanceSnapshot
from app.models.approval import Approval, AuditLog, Version
from app.models.brand import Brand, BrandAsset, BrandGuideline
from app.models.brand_memory import BrandMemoryItem, BrandVoiceProfile
from app.models.calendar import CalendarItem
from app.models.chat import ChatMessage, ChatSession
from app.models.community import CommunityItem
from app.models.decision import AgentDecision
from app.models.design import Design
from app.models.export_job import ExportJob
from app.models.job import AIJob, AIUsage
from app.models.media import MediaFile
from app.models.project import Campaign, Project, Tour
from app.models.request import ContentRequest
from app.models.strategy import AccountStrategy
from app.models.template import Template
from app.models.tenant import Tenant
from app.models.video import Video

__all__ = [
    "Base",
    "AccountStrategy",
    "AgentDecision",
    "AgentRun",
    "AIJob",
    "AIUsage",
    "Approval",
    "AuditLog",
    "Brand",
    "BrandAsset",
    "BrandGuideline",
    "BrandMemoryItem",
    "BrandVoiceProfile",
    "CalendarItem",
    "Campaign",
    "ChatMessage",
    "ChatSession",
    "CommunityItem",
    "ContentRequest",
    "Design",
    "ExportJob",
    "MediaFile",
    "PerformanceSnapshot",
    "Project",
    "Template",
    "Tenant",
    "Tour",
    "Version",
    "Video",
]
