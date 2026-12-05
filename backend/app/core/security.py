"""Security, demo-admin authorization, and upload validation helpers."""

import hmac
import re
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

from fastapi import Depends, Header, HTTPException, status

from app.core.config import Settings, get_settings

ALLOWED_PDF_CONTENT_TYPES = {
    "application/pdf",
    "application/x-pdf",
    "application/octet-stream",
}

ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_IMAGE_CONTENT_TYPES = {
    "image/jpeg",
    "image/jpg",
    "image/png",
    "image/webp",
}

_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


def sanitize_filename(filename: Optional[str], default_name: str = "upload") -> str:
    """Return a safe single-segment filename with no path traversal."""
    if not filename:
        return default_name
    base = Path(filename).name
    cleaned = _SAFE_FILENAME_RE.sub("_", base).strip("._")
    return cleaned or default_name


def validate_optional_source_url(source_url: Optional[str]) -> Optional[str]:
    """Validate an optional HTTP(S) source URL as metadata without fetching it."""
    if source_url is None:
        return None
    trimmed = source_url.strip()
    if not trimmed:
        return None
    parsed = urlparse(trimmed)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="sourceUrl must be a valid http:// or https:// URL.",
        )
    return trimmed


def validate_pdf_upload(
    filename: Optional[str],
    content_type: Optional[str],
    data: bytes,
    max_bytes: int,
) -> str:
    """Validate uploaded PDF extension, MIME type, size, and magic header."""
    safe_name = sanitize_filename(filename, default_name="notice.pdf")
    if not safe_name.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF files (.pdf) are supported for notice uploads.",
        )

    if content_type and content_type.lower() not in ALLOWED_PDF_CONTENT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported content type '{content_type}'. Expected application/pdf.",
        )

    if not data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded PDF file is empty.",
        )

    if len(data) > max_bytes:
        max_mb = max_bytes // (1024 * 1024)
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"PDF exceeds the maximum allowed size of {max_mb} MB.",
        )

    if not data.lstrip()[:5].startswith(b"%PDF-"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid PDF file signature. Please upload a valid PDF document.",
        )

    return safe_name


def _has_valid_image_signature(data: bytes) -> bool:
    """Check JPEG, PNG, or WebP magic bytes."""
    if data.startswith(b"\xff\xd8\xff"):
        return True
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return True
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return True
    return False


def validate_image_upload(
    filename: Optional[str],
    content_type: Optional[str],
    data: bytes,
    max_bytes: int,
) -> str:
    """Validate optional citizen issue image upload."""
    safe_name = sanitize_filename(filename, default_name="issue.jpg")
    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported image format. Allowed formats: JPG, JPEG, PNG, WEBP.",
        )

    if content_type and content_type.lower() not in ALLOWED_IMAGE_CONTENT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported image content type '{content_type}'.",
        )

    if not data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded image file is empty.",
        )

    if len(data) > max_bytes:
        max_mb = max_bytes // (1024 * 1024)
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"Image exceeds the maximum allowed size of {max_mb} MB.",
        )

    if not _has_valid_image_signature(data):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid image file content. Please upload a valid JPG, PNG, or WEBP image.",
        )

    return safe_name


def require_demo_admin(
    x_demo_admin_token: Optional[str] = Header(default=None, alias="X-Demo-Admin-Token"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
    x_admin_role: Optional[str] = Header(default=None, alias="X-Admin-Role"),
    settings: Settings = Depends(get_settings),
) -> dict:
    """
    Demo-only admin authorization guard.

    Accepts either:
    - X-Demo-Admin-Token / Authorization: Bearer <token> matching DEMO_ADMIN_TOKEN
    - X-Admin-Role: demo-admin (prototype frontend header)

    NOTE: This is a prototype demo-admin check and NOT a verified government account.
    """
    expected = settings.DEMO_ADMIN_TOKEN
    provided = x_demo_admin_token
    if not provided and authorization and authorization.lower().startswith("bearer "):
        provided = authorization[7:].strip()

    if provided:
        if not expected:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Demo admin authorization is not configured on the server.",
            )
        if not hmac.compare_digest(provided, expected):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Invalid demo admin credentials.",
            )
    elif x_admin_role and x_admin_role.strip().lower() == "demo-admin":
        pass
    elif x_admin_role:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Unsupported X-Admin-Role. Expected 'demo-admin'.",
        )
    else:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Demo admin authorization required. Provide X-Admin-Role: demo-admin or X-Demo-Admin-Token.",
        )

    return {
        "role": "demo_admin",
        "isVerifiedGovernment": False,
        "label": "Demo Admin (unverified prototype account)",
    }
