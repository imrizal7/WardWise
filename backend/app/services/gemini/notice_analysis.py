"""Notice analysis service using Gemini structured output."""

from __future__ import annotations

from typing import Literal

from google import genai
from pydantic import BaseModel, Field

from .gemini_service import generate_structured_content
from .prompts import NOTICE_ANALYSIS_SYSTEM_INSTRUCTION, build_notice_analysis_prompt


class NoticeAnalysisResult(BaseModel):
    """Structured extraction result matching the WardWise README data contract."""

    noticeType: str | None = None
    title: str | None = None
    issuingAuthority: str | None = None
    publishedDate: str | None = None
    deadline: str | None = None
    projectName: str | None = None
    location: str | None = None
    budgetText: str | None = None
    tenderReference: str | None = None
    summaryEn: str | None = None
    summaryNe: str | None = None
    keyPoints: list[str] = Field(default_factory=list)
    missingFields: list[str] = Field(default_factory=list)
    uncertainties: list[str] = Field(default_factory=list)
    sourcePages: list[int] = Field(default_factory=list)


def analyze_notice(
    document_text: str,
    language: Literal["en", "ne", "both"] = "both",
    *,
    client: genai.Client | None = None,
    model: str | None = None,
) -> dict:
    """Analyze a public notice document and return structured JSON matching the README contract.

    Args:
        document_text: Extracted text of the public notice (optionally with page markers).
        language: Summary language preference ('en', 'ne', or 'both').
        client: Optional pre-configured Gemini client (useful for testing).
        model: Optional Gemini model ID override.

    Returns:
        Dictionary conforming to NoticeAnalysisResult.
    """
    if not document_text or not document_text.strip():
        raise ValueError("document_text must not be empty.")

    prompt = build_notice_analysis_prompt(document_text=document_text, language=language)
    result = generate_structured_content(
        contents=prompt,
        schema=NoticeAnalysisResult,
        system_instruction=NOTICE_ANALYSIS_SYSTEM_INSTRUCTION,
        client=client,
        model=model,
    )
    return result.model_dump()
