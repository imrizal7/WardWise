"""Integration bridge to Member 2's Gemini AI service layer.

Member 2 owns `backend/app/services/gemini/` and exports:
- extractNoticeFromFile(fileBytes, mimeType, filename)
- analyzeNotice(documentText, language)
- answerNoticeQuestion(documentText, question)
- classifyIssue(description, image, mime_type)
"""

import importlib
import inspect
import os
import re
from typing import Any, Callable, Optional

from app.schemas.issue import IssueAnalysisResponse, IssueCategory
from app.schemas.notice import NoticeExtraction, NoticeFileExtraction, SourcePage
from app.schemas.question import NoticeEvidence

_API_KEY_PATTERN = re.compile(r"AIza[0-9A-Za-z_\-]{10,}")


class AIServiceUnavailableError(Exception):
    """Raised when Member 2's Gemini service module/configuration is unavailable (HTTP 503)."""


class AIServiceRateLimitError(Exception):
    """Raised when the Gemini API rate limit or quota is exceeded (HTTP 429)."""


class AIServiceBadRequestError(Exception):
    """Raised when the uploaded document or input cannot be processed (HTTP 422)."""


class AIServiceExecutionError(Exception):
    """Raised when Member 2's Gemini service call fails at runtime (HTTP 502)."""


def _sanitize_error_message(message: str) -> str:
    """Redact any potential Gemini API credentials from error messages."""
    cleaned = _API_KEY_PATTERN.sub("[REDACTED_API_KEY]", message)
    configured_key = os.getenv("GEMINI_API_KEY", "").strip()
    if configured_key:
        cleaned = cleaned.replace(configured_key, "[REDACTED_API_KEY]")
    return cleaned


def _resolve_callable(module_names: list[str], attr_names: list[str]) -> Callable[..., Any]:
    """Locate Member 2's exported function across agreed module/function names."""
    for mod_name in module_names:
        try:
            module = importlib.import_module(mod_name)
        except ModuleNotFoundError:
            continue
        for attr in attr_names:
            fn = getattr(module, attr, None)
            if callable(fn):
                return fn

    raise AIServiceUnavailableError(
        f"Gemini service function ({' or '.join(attr_names)}) is not available yet. "
        f"Expected under one of: {', '.join(module_names)}."
    )


def _map_exception(exc: Exception) -> Exception:
    """Map Gemini/processing exceptions to typed bridge errors without leaking credentials."""
    if isinstance(
        exc,
        (
            AIServiceUnavailableError,
            AIServiceRateLimitError,
            AIServiceBadRequestError,
            AIServiceExecutionError,
        ),
    ):
        return exc

    exc_name = type(exc).__name__
    msg = _sanitize_error_message(str(exc))

    if exc_name == "GeminiConfigurationError":
        return AIServiceUnavailableError(
            "Gemini AI service is not configured on the server."
        )
    if exc_name == "GeminiRateLimitError":
        return AIServiceRateLimitError(
            "Gemini AI service rate limit exceeded. Please try again shortly."
        )
    if exc_name == "PDFProcessingError" or isinstance(exc, ValueError):
        return AIServiceBadRequestError(msg or "Invalid input for AI processing.")
    return AIServiceExecutionError(f"AI processing failed: {msg}")


async def _invoke_maybe_async(fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
    """Invoke a sync or async service function and wrap runtime failures."""
    try:
        result = fn(*args, **kwargs)
        if inspect.isawaitable(result):
            return await result
        return result
    except Exception as exc:
        raise _map_exception(exc) from exc


def _to_dict(result: Any) -> dict[str, Any]:
    """Convert a Pydantic model or dict into a plain dict."""
    if hasattr(result, "model_dump"):
        return result.model_dump()
    if isinstance(result, dict):
        return dict(result)
    raise AIServiceExecutionError("AI service returned an unexpected response format.")


def _accepts_kwarg(fn: Callable[..., Any], param_name: str) -> bool:
    """Check whether a callable accepts a given keyword argument."""
    try:
        sig = inspect.signature(fn)
    except (TypeError, ValueError):
        return False
    for name, param in sig.parameters.items():
        if name == param_name or param.kind == inspect.Parameter.VAR_KEYWORD:
            return True
    return False


_CATEGORY_ALIASES: dict[str, IssueCategory] = {
    "pothole": IssueCategory.POTHOLE,
    "road": IssueCategory.POTHOLE,
    "drainage": IssueCategory.DRAINAGE,
    "waste": IssueCategory.WASTE,
    "streetlight": IssueCategory.STREETLIGHT,
    "footpath": IssueCategory.FOOTPATH,
    "water_supply": IssueCategory.WATER_SUPPLY,
    "water supply": IssueCategory.WATER_SUPPLY,
    "other": IssueCategory.OTHER,
}


class GeminiServiceBridge:
    """Thin adapter delegating AI work to Member 2's Gemini functions."""

    async def extract_notice_from_file(
        self,
        file_bytes: bytes,
        mime_type: str,
        filename: Optional[str] = None,
    ) -> NoticeFileExtraction:
        fn = _resolve_callable(
            [
                "app.services.gemini.notice_extraction",
                "app.services.gemini",
                "backend.app.services.gemini.notice_extraction",
                "backend.app.services.gemini",
            ],
            ["extractNoticeFromFile", "extract_notice_from_file"],
        )
        kwargs: dict[str, Any] = {}
        if filename is not None and _accepts_kwarg(fn, "filename"):
            kwargs["filename"] = filename
        raw = await _invoke_maybe_async(fn, file_bytes, mime_type, **kwargs)
        data = _to_dict(raw)

        raw_pages = data.get("pages") or []
        pages = [
            SourcePage.model_validate(
                p.model_dump() if hasattr(p, "model_dump") else p
            )
            for p in raw_pages
        ]
        extracted_text = str(data.get("extractedText") or data.get("extracted_text") or "").strip()
        if not extracted_text and pages:
            extracted_text = "\n\n".join(
                f"[Page {p.page}]\n{p.text}" for p in pages if p.text.strip()
            )
        if not extracted_text:
            raise AIServiceBadRequestError(
                "Could not extract readable text from the uploaded file."
            )

        page_count = int(data.get("pageCount") or data.get("page_count") or len(pages) or 1)
        extraction_method = str(
            data.get("extractionMethod") or data.get("extraction_method") or "pypdf"
        )
        detected_languages = list(
            data.get("detectedLanguages") or data.get("detected_languages") or []
        )
        warnings = list(data.get("warnings") or data.get("extractionWarnings") or [])

        return NoticeFileExtraction(
            extractedText=extracted_text,
            pageCount=page_count,
            pages=pages,
            extractionMethod=extraction_method,
            detectedLanguages=detected_languages,
            warnings=warnings,
        )

    async def analyze_notice(self, document_text: str, language: str = "en") -> NoticeExtraction:
        fn = _resolve_callable(
            [
                "app.services.gemini.gemini_service",
                "app.services.gemini.notice_analysis",
                "app.services.gemini",
                "backend.app.services.gemini.notice_analysis",
                "backend.app.services.gemini",
            ],
            ["analyzeNotice", "analyze_notice"],
        )
        raw = await _invoke_maybe_async(fn, document_text, language)
        data = _to_dict(raw)
        normalized = {
            **data,
            "noticeType": data.get("noticeType") or "other",
            "summaryEn": data.get("summaryEn") or "",
            "summaryNe": data.get("summaryNe") or "",
            "keyPoints": data.get("keyPoints") or [],
            "missingFields": data.get("missingFields") or [],
            "uncertainties": data.get("uncertainties") or [],
            "sourcePages": data.get("sourcePages") or [],
        }
        return NoticeExtraction.model_validate(normalized)

    async def answer_notice_question(
        self, document_text: str, question: str
    ) -> tuple[str, bool, list[NoticeEvidence]]:
        fn = _resolve_callable(
            [
                "app.services.gemini.gemini_service",
                "app.services.gemini.notice_qa",
                "app.services.gemini",
                "backend.app.services.gemini.notice_qa",
                "backend.app.services.gemini",
            ],
            ["answerNoticeQuestion", "answer_notice_question"],
        )
        raw = await _invoke_maybe_async(fn, document_text, question)
        data = _to_dict(raw)
        answer = str(data.get("answer") or "The source document does not specify this.")
        cannot_answer = bool(
            data.get("cannotAnswer")
            if "cannotAnswer" in data
            else data.get("cannot_answer", False)
        )

        evidence: list[NoticeEvidence] = []
        raw_evidence = data.get("evidence")
        if raw_evidence:
            evidence = [
                NoticeEvidence.model_validate(
                    item.model_dump() if hasattr(item, "model_dump") else item
                )
                for item in raw_evidence
            ]
        else:
            source_pages = data.get("source_pages") or data.get("sourcePages") or []
            source_sections = data.get("source_sections") or data.get("sourceSections") or []
            excerpt = str(
                data.get("supporting_excerpt") or data.get("supportingExcerpt") or ""
            ).strip()

            if source_pages:
                for idx, page in enumerate(source_pages):
                    section = (
                        source_sections[idx]
                        if idx < len(source_sections)
                        else (source_sections[0] if source_sections else None)
                    )
                    quote = excerpt or (f"Referenced on page {page}" if page else "")
                    if quote:
                        evidence.append(
                            NoticeEvidence(page=page, section=section, quote=quote)
                        )
            elif excerpt:
                section = source_sections[0] if source_sections else None
                evidence.append(NoticeEvidence(page=None, section=section, quote=excerpt))

        return answer, cannot_answer, evidence

    async def classify_issue(
        self,
        description: str,
        image: Optional[bytes] = None,
        mime_type: Optional[str] = None,
    ) -> IssueAnalysisResponse:
        fn = _resolve_callable(
            [
                "app.services.gemini.gemini_service",
                "app.services.gemini.issue_classification",
                "app.services.gemini",
                "backend.app.services.gemini.issue_classification",
                "backend.app.services.gemini",
            ],
            ["classifyIssue", "classify_issue"],
        )
        kwargs: dict[str, Any] = {}
        if mime_type is not None and _accepts_kwarg(fn, "mime_type"):
            kwargs["mime_type"] = mime_type
        raw = await _invoke_maybe_async(fn, description, image, **kwargs)
        data = _to_dict(raw)

        raw_category = str(data.get("category") or "other").strip().lower()
        category = _CATEGORY_ALIASES.get(raw_category, IssueCategory.OTHER)

        missing_details = (
            data.get("missingDetails")
            if "missingDetails" in data
            else data.get("missing_information")
        ) or []

        normalized = {
            "category": category,
            "summary": data.get("summary") or description[:160],
            "missingDetails": list(missing_details),
            "confidence": data.get("confidence") or "medium",
            "caveats": list(data.get("caveats") or []),
            "observations": list(data.get("observations") or []),
            "possibleImpact": data.get("possibleImpact") or data.get("possible_impact"),
            "complaintDraftEn": data.get("complaintDraftEn") or data.get("complaint_draft_en"),
            "complaintDraftNe": data.get("complaintDraftNe") or data.get("complaint_draft_ne"),
        }
        return IssueAnalysisResponse.model_validate(normalized)


def get_ai_bridge() -> GeminiServiceBridge:
    """Dependency provider for GeminiServiceBridge."""
    return GeminiServiceBridge()


def raise_ai_http_exception(exc: Exception) -> None:
    """Translate AI bridge exceptions into appropriate FastAPI HTTP responses."""
    from fastapi import HTTPException, status

    if isinstance(exc, AIServiceUnavailableError):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=_sanitize_error_message(str(exc)),
        ) from exc
    if isinstance(exc, AIServiceRateLimitError):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=_sanitize_error_message(str(exc)),
        ) from exc
    if isinstance(exc, AIServiceBadRequestError):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=_sanitize_error_message(str(exc)),
        ) from exc
    if isinstance(exc, AIServiceExecutionError):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=_sanitize_error_message(str(exc)),
        ) from exc
    raise HTTPException(
        status_code=status.HTTP_502_BAD_GATEWAY,
        detail="AI service encountered an unexpected error.",
    ) from exc
