"""FastAPI application entrypoint for WardWise backend."""

import os

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware

from app.api.routes import feed, issues, notices, questions
from app.core.config import get_settings


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Attach baseline HTTP security headers to all API responses."""

    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Permissions-Policy", "camera=(), microphone=(), geolocation=()"
        )
        return response


def create_app() -> FastAPI:
    """Create and configure the WardWise FastAPI application."""
    settings = get_settings()
    if settings.GEMINI_API_KEY.strip() and not os.getenv("GEMINI_API_KEY", "").strip():
        os.environ["GEMINI_API_KEY"] = settings.GEMINI_API_KEY.strip()
    if settings.GEMINI_MODEL.strip() and not os.getenv("GEMINI_MODEL", "").strip():
        os.environ["GEMINI_MODEL"] = settings.GEMINI_MODEL.strip()

    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description=(
            "WardWise backend API for notice PDF intelligence, grounded Q&A, "
            "citizen issue reporting, and unified community feed."
        ),
    )

    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=[
            "Content-Type",
            "Authorization",
            "X-Demo-Admin-Token",
            "X-Admin-Role",
        ],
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
