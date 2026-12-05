"""FastAPI application entrypoint for WardWise backend."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import feed, issues, notices, questions
from app.core.config import get_settings


def create_app() -> FastAPI:
    """Create and configure the WardWise FastAPI application."""
    settings = get_settings()

    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description=(
            "WardWise backend API for notice PDF intelligence, grounded Q&A, "
            "citizen issue reporting, and unified community feed."
        ),
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health", tags=["health"])
    def health_check() -> dict:
        return {
            "status": "ok",
            "service": "wardwise-backend",
            "storageBackend": settings.STORAGE_BACKEND,
        }

    app.include_router(notices.router, prefix="/api")
    app.include_router(questions.router, prefix="/api")
    app.include_router(issues.router, prefix="/api")
    app.include_router(feed.router, prefix="/api")

    return app


app = create_app()
