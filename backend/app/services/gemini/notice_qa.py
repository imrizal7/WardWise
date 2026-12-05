"""Notice-grounded Q&A service using Gemini structured output."""

from __future__ import annotations

import asyncio
from typing import Literal

from google import genai
from pydantic import BaseModel, Field

from .gemini_service import generate_structured_content
from .prompts import NOTICE_QA_SYSTEM_INSTRUCTION, build_notice_qa_prompt

MAX_QA_DOCUMENT_CHARS = 200_000


class NoticeEvidence(BaseModel):
    """Source page reference and supporting quote from the notice."""

    page: int | None = None
    quote: str


class NoticeQAResult(BaseModel):
    """Structured Q&A result matching the WardWise README data contract."""

    answer: str
    cannotAnswer: bool
    evidence: list[NoticeEvidence] = Field(default_factory=list)


def answer_notice_question(
    document_text: str,
    question: str,
    *,
    client: genai.Client | None = None,
    model: str | None = None,
) -> dict:
    """Answer a citizen's question using ONLY the supplied notice document.

    Args:
        document_text: Extracted text of the selected public notice.
        question: Citizen's question about the notice.
        client: Optional pre-configured Gemini client (useful for testing).
        model: Optional Gemini model ID override.

    Returns:
        Dictionary conforming to NoticeQAResult.
    """
    if not document_text or not document_text.strip():
        raise ValueError("document_text must not be empty.")
    if not question or not question.strip():
        raise ValueError("question must not be empty.")

    prompt = build_notice_qa_prompt(document_text=document_text, question=question)
    result = generate_structured_content(
        contents=prompt,
        schema=NoticeQAResult,
        system_instruction=NOTICE_QA_SYSTEM_INSTRUCTION,
        client=client,
        model=model,
    )
    return result.model_dump()


class NoticeQADetailedResult(BaseModel):
    """Detailed bilingual, source-linked Q&A response."""

    answer: str
    language: Literal["en", "ne"] = "en"
    cannot_answer: bool
    source_pages: list[int] = Field(default_factory=list)
    source_sections: list[str] = Field(default_factory=list)
    supporting_excerpt: str = ""
    confidence: Literal["low", "medium", "high"] = "medium"
    caveats: list[str] = Field(default_factory=list)


def _answer_notice_question_detailed_sync(
    document_text: str,
    question: str,
    *,
    client: genai.Client | None = None,
    model: str | None = None,
) -> dict:
    """Synchronous implementation for answerNoticeQuestion."""
    if not document_text or not document_text.strip():
        raise ValueError("documentText must not be empty.")
    if not question or not question.strip():
        raise ValueError("question must not be empty.")

    truncated = False
    processed_text = document_text
    if len(processed_text) > MAX_QA_DOCUMENT_CHARS:
        processed_text = processed_text[:MAX_QA_DOCUMENT_CHARS]
        truncated = True

    prompt = build_notice_qa_prompt(document_text=processed_text, question=question)
    result = generate_structured_content(
        contents=prompt,
        schema=NoticeQADetailedResult,
        system_instruction=NOTICE_QA_SYSTEM_INSTRUCTION,
        client=client,
        model=model,
    )
    output = result.model_dump()
    if truncated:
        output["caveats"].append(
            f"Document exceeded {MAX_QA_DOCUMENT_CHARS} characters and was truncated."
        )
    return output


async def answerNoticeQuestion(
    documentText: str,
    question: str,
    *,
    client: genai.Client | None = None,
    model: str | None = None,
) -> dict:
    """Answer a citizen's question using ONLY the supplied notice document."""
    return await asyncio.to_thread(
        _answer_notice_question_detailed_sync,
        documentText,
        question,
        client=client,
        model=model,
    )
