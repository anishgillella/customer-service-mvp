"""
Health check routes.
"""

from fastapi import APIRouter

from app.core.config import settings
from app.schemas import BaseSchema

router = APIRouter(tags=["Health"])


class HealthResponse(BaseSchema):
    """Health check response."""

    status: str
    version: str
    environment: str


@router.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """
    Health check endpoint.

    Returns the current status, version, and environment.
    """
    return HealthResponse(
        status="healthy",
        version=settings.app_version,
        environment=settings.environment,
    )


@router.get("/")
async def root() -> dict:
    """
    Root endpoint.
    """
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "docs": "/docs",
    }
