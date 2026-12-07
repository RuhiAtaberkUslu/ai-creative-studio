"""Veri modeli numaralandırmaları.

Kolonlar veritabanında VARCHAR olarak tutulur; doğrulama uygulama katmanında
(Pydantic/servis) yapılır. Böylece yeni bir değer eklemek migration gerektirmez.
"""

from enum import Enum


class MediaOrigin(str, Enum):
    """Dosyanın kaynağı — orijinal ile AI çıktısını ayırır."""

    ORIGINAL = "original"
    UPLOADED = "uploaded"
    AI_GENERATED = "ai_generated"
    COMPOSED = "composed"
    EXPORT = "export"


class MediaCategory(str, Enum):
    IMAGE = "image"
    VIDEO = "video"
    AUDIO = "audio"
    DOCUMENT = "document"


class BrandAssetKind(str, Enum):
    LOGO = "logo"
    ALT_LOGO = "alt_logo"
    FONT = "font"
    REFERENCE = "reference"
    LIKED = "liked"
    REJECTED = "rejected"


class ProjectType(str, Enum):
    CAMPAIGN = "campaign"
    CATALOG = "catalog"
    VIDEO = "video"
    SINGLE = "single"


class ProjectStatus(str, Enum):
    DRAFT = "draft"
    ACTIVE = "active"
    ARCHIVED = "archived"


class CampaignStatus(str, Enum):
    DRAFT = "draft"
    GENERATING = "generating"
    REVIEW = "review"
    APPROVED = "approved"


class TemplateCategory(str, Enum):
    INSTAGRAM_POST = "instagram_post"
    STORY = "story"
    REEL_COVER = "reel_cover"
    AD = "ad"
    CATALOG_PAGE = "catalog_page"
    BROCHURE = "brochure"


class DesignKind(str, Enum):
    POST = "post"
    STORY = "story"
    REEL_COVER = "reel_cover"
    AD_META = "ad_meta"
    AD_GOOGLE = "ad_google"


class DesignStatus(str, Enum):
    DRAFT = "draft"
    REVIEW = "review"
    APPROVED = "approved"
    REJECTED = "rejected"


class VideoStatus(str, Enum):
    DRAFT = "draft"
    RENDERING = "rendering"
    READY = "ready"


class AIJobType(str, Enum):
    BRIEF = "brief"
    IMAGE_GEN = "image_gen"
    VIDEO_GEN = "video_gen"
    RENDER = "render"
    QC = "qc"
    CATALOG = "catalog"


class AIJobStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ApprovalStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class ReviewState(str, Enum):
    """İçerik yaşam döngüsü (onay akışı)."""

    DRAFT = "draft"
    IN_REVIEW = "in_review"
    CHANGES_REQUESTED = "changes_requested"
    APPROVED = "approved"
    SCHEDULED = "scheduled"
    PUBLISHED = "published"
    FAILED = "failed"


class ExportKind(str, Enum):
    PDF = "pdf"
    VIDEO = "video"
    ZIP = "zip"
    IMAGE = "image"


class ExportStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"
