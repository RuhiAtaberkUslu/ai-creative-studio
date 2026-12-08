"""v1 API router'larını toplar."""

from fastapi import APIRouter

from app.api.v1 import (
    agent,
    analytics,
    approvals,
    brand_memory,
    brands,
    calendar as calendar_api,
    chat,
    community,
    dashboard,
    designs,
    health,
    jobs,
    media,
    projects,
    providers,
    requests as requests_api,
    setup,
    strategy,
    templates,
    tenants,
    videos,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(media.router)
api_router.include_router(brands.router)
api_router.include_router(brand_memory.router)
api_router.include_router(projects.router)
api_router.include_router(templates.router)
api_router.include_router(designs.router)
api_router.include_router(approvals.router)
api_router.include_router(videos.router)
api_router.include_router(dashboard.router)
api_router.include_router(providers.router)
api_router.include_router(jobs.router)
api_router.include_router(tenants.router)
api_router.include_router(setup.router)
api_router.include_router(agent.router)
api_router.include_router(calendar_api.router)
api_router.include_router(analytics.router)
api_router.include_router(strategy.router)
api_router.include_router(chat.router)
api_router.include_router(community.router)
api_router.include_router(requests_api.router)
