"""Notice analysis, review/publish, and detail endpoints."""

from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status

from app.core.config import Settings, get_settings
from app.core.security import (
    require_demo_admin,
    validate_optional_source_url,
    validate_pdf_upload,
)
from app.repositories.database import WardWiseRepository, get_repository
from app.schemas.notice import (
    NoticeAnalyzeResponse,
    NoticePublishRequest,
    NoticePublishResponse,
    NoticeRecord,
)
from app.services.ai_client import (
    AIServiceExecutionError,
    AIServiceUnavailableError,
    GeminiServiceBridge,
    get_ai_bridge,
)
from app.services.documents.pdf_parser import DocumentProcessingError, extract_pdf_text

router = APIRouter(prefix="/notices", tags=["notices"])


@router.post(
    "/analyze",
    response_model=NoticeAnalyzeResponse,
    summary="Upload a notice PDF and extract structured draft fields for admin review",
)
async def analyze_notice_endpoint(
    file: UploadFile = File(...),
    language: str = Form(default="en"),
    sourceUrl: Optional[str] = Form(default=None),
    settings: Settings = Depends(get_settings),
    repo: WardWiseRepository = Depends(get_repository),
    ai: GeminiServiceBridge = Depends(get_ai_bridge),
) -> NoticeAnalyzeResponse:
    """Extract text from a PDF and run Member 2's analyzeNotice() without publishing."""
    cleaned_source_url = validate_optional_source_url(sourceUrl)
    pdf_bytes = await file.read()
    safe_name = validate_pdf_upload(
        filename=file.filename,
        content_type=file.content_type,
        data=pdf_bytes,
        max_bytes=settings.max_pdf_bytes,
    )

    try:
        extracted = extract_pdf_text(pdf_bytes)
    except DocumentProcessingError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    try:
        extraction = await ai.analyze_notice(extracted.formatted_text, language)
    except AIServiceUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except AIServiceExecutionError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

    if not extraction.sourcePages:
        extraction.sourcePages = [p.page for p in extracted.pages if p.text]

    document_id = repo.save_pdf_document(
        file_name=safe_name,
        pdf_bytes=pdf_bytes,
        page_count=extracted.page_count,
        pages=extracted.pages,
        full_text=extracted.formatted_text,
        source_url=cleaned_source_url,
    )

    return NoticeAnalyzeResponse(
        draftId=document_id,
        documentId=document_id,
        fileName=safe_name,
        pageCount=extracted.page_count,
        sourceUrl=cleaned_source_url,
        language=language,
        status="draft_for_review",
        extraction=extraction,
    )


@router.post(
    "/publish",
    response_model=NoticePublishResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Publish an admin-reviewed notice and create a linked community feed post (demo-admin)",
)
def publish_notice_endpoint(
    payload: NoticePublishRequest,
    admin_context: dict = Depends(require_demo_admin),
    repo: WardWiseRepository = Depends(get_repository),
) -> NoticePublishResponse:
    """Save a reviewed notice and create its linked official_source_notice feed record."""
    if payload.sourceUrl is not None:
        payload.sourceUrl = validate_optional_source_url(payload.sourceUrl)

    document = repo.get_document(payload.documentId)
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document '{payload.documentId}' was not found. Please analyze the PDF first.",
        )

    notice, feed_post_id = repo.publish_notice(
        payload=payload,
        document=document,
        admin_context=admin_context,
    )

    return NoticePublishResponse(
        item=notice,
        notice=notice,
        feedPostId=feed_post_id,
        status="published",
    )


@router.get(
    "/{notice_id}",
    response_model=NoticeRecord,
    summary="Retrieve a published notice by ID",
)
def get_notice_endpoint(
    notice_id: str,
    repo: WardWiseRepository = Depends(get_repository),
) -> NoticeRecord:
    """Return a published notice's metadata and reviewed summary."""
    notice = repo.get_notice(notice_id)
    if not notice:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Notice '{notice_id}' not found.",
        )
    return notice
