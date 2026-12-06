"""Notice analysis, review/publish, and detail endpoints."""

from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status

from app.core.config import Settings, get_settings
from app.core.security import (
    read_upload_bounded,
    require_demo_admin,
    validate_notice_upload,
    validate_optional_source_url,
)
from app.repositories.database import WardWiseRepository, get_repository
from app.schemas.notice import (
    NoticeAnalyzeResponse,
    NoticePublishRequest,
    NoticePublishResponse,
    NoticeRecord,
)
from app.services.ai_client import (
    AIServiceBadRequestError,
    AIServiceExecutionError,
    AIServiceRateLimitError,
    AIServiceUnavailableError,
    GeminiServiceBridge,
    get_ai_bridge,
    raise_ai_http_exception,
)

router = APIRouter(prefix="/notices", tags=["notices"])


@router.post(
    "/analyze",
    response_model=NoticeAnalyzeResponse,
    summary="Upload a notice PDF or image, extract text, and analyze structured draft fields",
)
async def analyze_notice_endpoint(
    file: UploadFile = File(...),
    language: str = Form(default="both"),
    sourceUrl: Optional[str] = Form(default=None),
    settings: Settings = Depends(get_settings),
    repo: WardWiseRepository = Depends(get_repository),
    ai: GeminiServiceBridge = Depends(get_ai_bridge),
) -> NoticeAnalyzeResponse:
    """Extract text via extractNoticeFromFile() and analyze via analyzeNotice() without publishing."""
    cleaned_source_url = validate_optional_source_url(sourceUrl)
    file_bytes = await read_upload_bounded(file, settings.max_pdf_bytes, label="Notice file")
    safe_name, resolved_mime = validate_notice_upload(
        filename=file.filename,
        content_type=file.content_type,
        data=file_bytes,
        max_bytes=settings.max_pdf_bytes,
    )

    try:
        extracted = await ai.extract_notice_from_file(
            file_bytes,
            resolved_mime,
            filename=safe_name,
        )
        extraction = await ai.analyze_notice(extracted.extractedText, language)
    except (
        AIServiceUnavailableError,
        AIServiceRateLimitError,
        AIServiceBadRequestError,
        AIServiceExecutionError,
    ) as exc:
        raise_ai_http_exception(exc)

    if not extraction.sourcePages:
        extraction.sourcePages = [p.page for p in extracted.pages if p.text.strip()]

    document_id = repo.save_notice_document(
        file_name=safe_name,
        file_bytes=file_bytes,
        page_count=extracted.pageCount,
        pages=extracted.pages,
        full_text=extracted.extractedText,
        source_url=cleaned_source_url,
        mime_type=resolved_mime,
        extraction_method=extracted.extractionMethod,
        detected_languages=extracted.detectedLanguages,
        extraction_warnings=extracted.warnings,
    )

    return NoticeAnalyzeResponse(
        draftId=document_id,
        documentId=document_id,
        fileName=safe_name,
        mimeType=resolved_mime,
        pageCount=extracted.pageCount,
        sourceUrl=cleaned_source_url,
        language=language,
        status="draft_for_review",
        extractionMethod=extracted.extractionMethod,
        detectedLanguages=extracted.detectedLanguages,
        extractionWarnings=extracted.warnings,
        pages=extracted.pages,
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
