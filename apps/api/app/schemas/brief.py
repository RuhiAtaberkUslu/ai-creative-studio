"""Kampanya brief'i yapılandırılmış çıktı şeması.

AI yalnızca bu şemaya uygun JSON üretmek zorundadır. Tur gerçekleri asla
tahmin edilmez/değiştirilmez; yalnızca verilen veriler kullanılır.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class BriefAudience(BaseModel):
    segments: list[str] = Field(default_factory=list)
    insights: list[str] = Field(default_factory=list)


class BriefConcept(BaseModel):
    title: str
    description: str
    visual_direction: str


class BriefAdCopy(BaseModel):
    short: str
    medium: str
    long: str


class CampaignBrief(BaseModel):
    campaign_summary: str
    key_message: str
    target_audience: BriefAudience
    concepts: list[BriefConcept]
    slogans: list[str]
    ad_copy: BriefAdCopy
    hashtags: list[str]
    visual_ideas: list[str]
    cta: str
