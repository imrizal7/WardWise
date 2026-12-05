"""Integration bridge to Member 2's Gemini AI service layer.

Member 2 owns `backend/app/services/gemini/` and implements:
- analyzeNotice(documentText, language) / analyze_notice(document_text, language)
- answerNoticeQuestion(documentText, question) / answer_notice_question(document_text, question)
- classifyIssue(description, image) / classify_issue(description, image)
"""

import importlib
import inspect
from typing import Any, Callable, Optional

from app.schemas.issue import IssueAnalysisResponse
from app.schemas.notice import NoticeExtraction
from app.schemas.question import NoticeEvidence


class AIServiceUnavailableError(Exception):
    """Raised when Member 2's Gemini service module/function is not yet available."""


class AIServiceExecutionError(Exception):
    """Raised when Member 2's Gemini service call fails at runtime."""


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


async def _invoke_maybe_async(fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
    """Invoke a sync or async service function and wrap runtime failures."""
    try:
        result = fn(*args, **kwargs)
        if inspect.isawaitable(result):
            return await result
        return result
    except AIServiceUnavailableError:
        raise
    except Exception as exc:
        raise AIServiceExecutionError(f"AI processing failed: {exc}") from exc


def _to_dict(result: Any) -> dict:
    """Convert a Pydantic model or dict into a plain dict."""
    if hasattr(result, "model_dump"):
        return result.model_dump()
    if isinstance(result, dict):
        return result
    raise AIServiceExecutionError("AI service returned an unexpected response format.")


class GeminiServiceBridge:
    """Thin adapter delegating AI work to Member 2's Gemini functions."""

    async def analyze_notice(self, document_text: str, language: str = "en") -> NoticeExtraction:
        fn = _resolve_callable(
            [
                "app.services.gemini.gemini_service",
                "app.services.gemini.notice_analysis",
                "app.services.gemini",
            ],
            ["analyzeNotice", "analyze_notice"],
        )
        raw = await _invoke_maybe_async(fn, document_text, language)
        return NoticeExtraction.model_validate(_to_dict(raw))

    async def answer_notice_question(
        self, document_text: str, question: str
    ) -> tuple[str, bool, list[NoticeEvidence]]:
        fn = _resolve_callable(
            [
                "app.services.gemini.gemini_service",
                "app.services.gemini.notice_qa",
                "app.services.gemini",
            ],
            ["answerNoticeQuestion", "answer_notice_question"],
        )
        raw = _invoke_maybe_async(fn, document_text, question)
        data = _to_dict(raw)
        answer = str(data.get("answer") or "The source document does not specify this.")
        cannot_answer = bool(data.get("cannotAnswer", False))
        raw_evidence = data.get("evidence") or []
        evidence = [NoticeEvidence.model_validate(item) for item in raw_evidence]
        return answer, cannot_answer, evidence

    async def classify_issue(
        self, description: str, image: Optional[bytes] = None
    ) -> IssueAnalysisResponse:
        fn = _resolve_callable(
            [
                "app.services.gemini.gemini_service",
                "app.services.gemini.issue_classification",
                "app.services.gemini",
            ],
            ["classifyIssue", "classify_issue"],
        )
        raw = await _invoke_maybe_async(fn, description, image)
        return IssueAnalysisResponse.model_validate(_to_dict(raw))


def get_ai_bridge() -> GeminiServiceBridge:
    """Dependency provider for GeminiServiceBridge."""
    return GeminiServiceBridge()
