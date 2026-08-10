from fastapi import APIRouter
from app.api.v1.endpoints import (
    health,
    system,
    roots,
    scans,
    media,
    identification,
    metadata,
    intelligence,
    reviews,
    organization,
    library_browse,
)

api_router = APIRouter()

api_router.include_router(health.router)
api_router.include_router(system.router)
api_router.include_router(roots.router)
api_router.include_router(scans.router)
api_router.include_router(media.router)
api_router.include_router(identification.router)
api_router.include_router(metadata.router)
api_router.include_router(intelligence.router)
api_router.include_router(reviews.router)
api_router.include_router(organization.router)
api_router.include_router(library_browse.router)

