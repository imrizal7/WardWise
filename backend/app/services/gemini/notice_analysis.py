"""Notice analysis service using Gemini structured output."""

from __future__ import annotations

import asyncio
import io
from pathlib import Path
from typing import BinaryIO, Literal

from google import genai
from google.genai import types as genai_types
from pydantic import BaseModel, Field
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from .gemini_service import GeminiServiceError, generate_structured_content
from .prompts import NOTICE_ANALYSIS_SYSTEM_INSTRUCTION, build_notice_analysis_prompt


class PDFProcessingError(GeminiServiceError):
    """Raised when a PDF file cannot be read, is empty, or is corrupted."""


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


def _read_pdf_bytes(file_ref: str | Path | bytes | BinaryIO) -> bytes:
    """Resolve a file path, bytes, or binary stream into raw PDF bytes."""
    if isinstance(file_ref, (bytes, bytearray)):
        data = bytes(file_ref)
    elif isinstance(file_ref, Path):
        if not file_ref.exists():
            raise PDFProcessingError(f"PDF file not found: {file_ref}")
        if file_ref.suffix.lower() != ".pdf":
            raise PDFProcessingError(f"Unsupported file type: {file_ref.suffix}")
        data = file_ref.read_bytes()
    elif isinstance(file_ref, str):
        path = Path(file_ref)
        if not path.exists():
            raise PDFProcessingError(f"PDF file not found: {file_ref}")
        if path.suffix.lower() != ".pdf":
            raise PDFProcessingError(f"Unsupported file type: {path.suffix}")
        data = path.read_bytes()
    elif hasattr(file_ref, "read"):
        data = file_ref.read()
        if isinstance(data, str):
            data = data.encode("utf-8")
    else:
        raise PDFProcessingError("Unsupported fileRef type for PDF processing.")

    if not data:
        raise PDFProcessingError("PDF file is empty.")
    return data


def extract_text_from_pdf(pdf_bytes: bytes) -> tuple[str, int]:
    """Extract page-marked text from PDF bytes using pypdf.

    Returns:
        Tuple of (page_marked_text, page_count).
    """
    try:
        reader = PdfReader(io.BytesIO(pdf_bytes))
    except PdfReadError as exc:
        raise PDFProcessingError(f"Corrupted or invalid PDF: {exc}") from exc
    except Exception as exc:
        raise PDFProcessingError(f"Failed to read PDF: {exc}") from exc

    page_count = len(reader.pages)
    if page_count == 0:
        raise PDFProcessingError("PDF contains zero pages.")

    pages_text: list[str] = []
    for idx, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        if text:
            pages_text.append(f"[Page {idx}]\n{text}")

    return "\n\n".join(pages_text), page_count


async def analyzeNotice(
    documentText: str | Path | bytes | BinaryIO,
    language: Literal["en", "ne", "both"] = "both",
    *,
    client: genai.Client | None = None,
    model: str | None = None,
) -> dict:
    """Async wrapper to analyze a government notice PDF or document text using Gemini."""
    return await asyncio.to_thread(
        _analyze_notice_sync,
        documentText,
        language,
        client=client,
        model=model,
    )


def _analyze_notice_sync(
    fileRef: str | Path | bytes | BinaryIO,
    languagePreference: Literal["en", "ne", "both"] = "both",
    *,
    client: genai.Client | None = None,
    model: str | None = None,
) -> dict:
    """Analyze a government notice PDF or document text using Gemini.

    Supports:
    - Raw extracted document text (str that is not an existing file path)
    - PDF file path (str or Path)
    - PDF bytes or binary file-like object
    - Scanned PDFs (falls back to Gemini multimodal PDF input when text extraction is empty)
    """
    if isinstance(fileRef, str):
        stripped = fileRef.strip()
        if not stripped:
            raise ValueError("fileRef must not be empty.")
        path = Path(stripped)
        if not path.exists() and not stripped.lower().endswith(".pdf"):
            return analyze_notice(
                document_text=stripped,
                language=languagePreference,
                client=client,
                model=model,
            )

    pdf_bytes = _read_pdf_bytes(fileRef)
    extracted_text, page_count = extract_text_from_pdf(pdf_bytes)

    if extracted_text:
        return analyze_notice(
            document_text=extracted_text,
            language=languagePreference,
            client=client,
            model=model,
        )

    # Scanned PDF fallback: send raw PDF bytes directly to Gemini
    pdf_part = genai_types.Part.from_bytes(
        data=pdf_bytes,
        mime_type="application/pdf",
    )
    prompt = build_notice_analysis_prompt(
        document_text=f"[Scanned PDF with {page_count} page(s). Extract text and page numbers from the attached PDF.]",
        language=languagePreference,
    )
    result = generate_structured_content(
        contents=[prompt, pdf_part],
        schema=NoticeAnalysisResult,
        system_instruction=NOTICE_ANALYSIS_SYSTEM_INSTRUCTION,
        client=client,
        model=model,
    )
    return result.model_dump()
