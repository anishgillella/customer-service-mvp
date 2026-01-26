"""
FastAPI application entry point.
"""

from contextlib import asynccontextmanager
from collections.abc import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.database import close_db, init_db
from app.api.routes import auth, health, tenants, users, conversations, vapi, chat_widget, email, communications, customers, dashboard, knowledge, analytics


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """
    Application lifespan manager.

    Handles startup and shutdown events.
    """
    import os

    # Startup
    await init_db()

    # Start email poller if configured (disabled by default)
    # To enable: set EMAIL_POLLER_ENABLED=true in environment
    if os.getenv("EMAIL_POLLER_ENABLED", "false").lower() == "true":
        from app.tasks.email_poller import start_email_poller
        await start_email_poller()

    yield

    # Shutdown
    # Stop email poller if running
    try:
        from app.tasks.email_poller import stop_email_poller
        await stop_email_poller()
    except Exception:
        pass

    await close_db()


def create_app() -> FastAPI:
    """
    Create and configure the FastAPI application.
    """
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="AI-powered contact center for the travel industry",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    # Configure CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Include routers
    app.include_router(health.router)
    app.include_router(auth.router, prefix=settings.api_v1_prefix)
    app.include_router(tenants.router, prefix=settings.api_v1_prefix)
    app.include_router(users.router, prefix=settings.api_v1_prefix)
    app.include_router(conversations.router, prefix=settings.api_v1_prefix)

    # Channel routes
    app.include_router(vapi.router, prefix=settings.api_v1_prefix)
    app.include_router(chat_widget.router, prefix=settings.api_v1_prefix)
    app.include_router(email.router, prefix=settings.api_v1_prefix)

    # Communication Center
    app.include_router(communications.router, prefix=settings.api_v1_prefix)

    # Customer management
    app.include_router(customers.router, prefix=settings.api_v1_prefix)

    # Dashboard
    app.include_router(dashboard.router, prefix=settings.api_v1_prefix)

    # Knowledge Base
    app.include_router(knowledge.router, prefix=settings.api_v1_prefix)

    # Analytics
    app.include_router(analytics.router, prefix=settings.api_v1_prefix)

    return app


# Create app instance
app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.debug,
    )
