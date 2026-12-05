"""Notice file extraction service for PDF and image uploads."""

from __future__ import annotations

import asyncio
import io
import re
from typing import Literal

from google import genai
from google.genai import types as genai_types
from pydantic import BaseModel, Field
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from .gemini_service import generate_structured_content
from .notice_analysis import PDFProcessingError

SUPPORTED_NOTICE_MIME_TYPES = {
    "application/pdf": "application/pdf",
    "image/jpeg": "image/jpeg",
    "image/jpg": "image/jpeg",
    "image/png": "image/png",
    "image/webp": "image/webp",
}

_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
_LATIN_RE = re.compile(r"[A-Za-z]")

NOTICE_FILE_EXTRACTION_SYSTEM_INSTRUCTION = """You are WardWise's document OCR and text extraction assistant.
Extract ALL readable text from the uploaded public notice file (PDF or image) accurately.

Rules:
- Preserve page numbers (1-based). For a single image, use page = 1.
- Preserve headings, dates, reference numbers, amounts, deadlines, and Nepali/Devanagari or English text verbatim.
- Do NOT invent or summarize text; transcribe what is visible in the document.
- Report detected language codes (e.g., "en", "ne") in detected_languages.
- Add concise warnings if any part is blurry, cropped, partially illegible, or low-contrast.
"""


class ExtractedNoticePage(BaseModel):
    """Page-level extracted text from a notice document."""

    page: int = Field(..., ge=1)
    text: str = ""


class _GeminiExtractionPayload(BaseModel):
    """Structured schema expected from Gemini multimodal extraction."""

    pages: list[ExtractedNoticePage] = Field(default_factory=list)
    detected_languages: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class NoticeFileExtractionResult(BaseModel):
    """Structured extraction output returned by extractNoticeFromFile."""

    extractedText: str
    pageCount: int = Field(..., ge=1)
    pages: list[ExtractedNoticePage] = Field(default_factory=list)
    extractionMethod: Literal["pypdf", "gemini_multimodal", "gemini_vision"]
    detectedLanguages: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


def _normalize_mime_type(mime_type: str) -> str:
    cleaned = (mime_type or "").split(";")[0].strip().lower()
    if cleaned not in SUPPORTED_NOTICE_MIME_TYPES:
        raise ValueError(
            f"Unsupported notice MIME type '{mime_type}'. "
            "Supported types: application/pdf, image/jpeg, image/png, image/webp."
        )
    return SUPPORTED_NOTICE_MIME_TYPES[cleaned]


def _detect_languages(text: str) -> list[str]:
    langs: list[str] = []
    if _LATIN_RE.search(text):
        langs.append("en")
    if _DEVANAGARI_RE.search(text):
        langs.append("ne")
    return langs


def _format_pages_text(pages: list[ExtractedNoticePage]) -> str:
    sections = [
        f"[Page {page.page}]\n{page.text.strip()}"
        for page in pages
        if page.text and page.text.strip()
    ]
    return "\n\n".join(sections)


def _extract_pdf_with_pypdf(pdf_bytes: bytes) -> tuple[list[ExtractedNoticePage], int, list[str]]:
    """Extract per-page text from PDF bytes using pypdf."""
    try:
        reader = PdfReader(io.BytesIO(pdf_bytes))
    except PdfReadError as exc:
        raise PDFProcessingError(f"Corrupted or invalid PDF: {exc}") from exc
    except Exception as exc:
        raise PDFProcessingError(f"Failed to read PDF: {exc}") from exc

    if reader.is_encrypted:
        try:
            decrypt_result = reader.decrypt("")
            if not decrypt_result:
                raise PDFProcessingError(
                    "This PDF is password-protected and cannot be processed."
                )
        except PDFProcessingError:
            raise
        except Exception as exc:
            raise PDFProcessingError(
                "This PDF is encrypted and cannot be processed."
            ) from exc

    page_count = len(reader.pages)
    if page_count == 0:
        raise PDFProcessingError("PDF contains zero pages.")

    pages: list[ExtractedNoticePage] = []
    warnings: list[str] = []
    empty_pages: list[int] = []

    for idx, page in enumerate(reader.pages, start=1):
        try:
            raw_text = page.extract_text() or ""
        except Exception:
            raw_text = ""
        cleaned = "\n".join(line.rstrip() for line in raw_text.splitlines()).strip()
        pages.append(ExtractedNoticePage(page=idx, text=cleaned))
        if not cleaned:
            empty_pages.append(idx)

    if empty_pages and len(empty_pages) < page_count:
        warnings.append(
            f"No selectable text found on page(s): {', '.join(map(str, empty_pages))}."
        )

    return pages, page_count, warnings


def _extract_with_gemini_multimodal(
    file_bytes: bytes,
    mime_type: str,
    *,
    filename: str | None = None,
    expected_pages: int | None = None,
    client: genai.Client | None = None,
    model: str | None = None,
) -> NoticeFileExtractionResult:
    """Use Gemini multimodal input to extract text from scanned PDFs or notice images."""
    file_part = genai_types.Part.from_bytes(
        data=file_bytes,
        mime_type=mime_type,
    )
    hint = f"Filename: {filename}\n" if filename else ""
    if expected_pages:
        hint += f"Expected page count: {expected_pages}\n"
    prompt = (
        f"{hint}Extract all visible text from this uploaded notice ({mime_type}) "
        "page by page with 1-based page numbers, detected languages, and any extraction warnings."
    )

    payload = generate_structured_content(
        contents=[prompt, file_part],
        schema=_GeminiExtractionPayload,
        system_instruction=NOTICE_FILE_EXTRACTION_SYSTEM_INSTRUCTION,
        client=client,
        model=model,
    )

    pages = [
        ExtractedNoticePage(page=p.page, text=p.text.strip())
        for p in payload.pages
        if p.text and p.text.strip()
    ]
    if not pages:
        pages = [ExtractedNoticePage(page=1, text="")]

    formatted_text = _format_pages_text(pages)
    if not formatted_text:
        raise PDFProcessingError(
            "Could not extract readable text from the uploaded notice file."
        )

    detected_languages = list(dict.fromkeys(
        lang.strip().lower() for lang in payload.detected_languages if lang.strip()
    )) or _detect_languages(formatted_text)

    warnings = [w.strip() for w in payload.warnings if w and w.strip()]
    method: Literal["gemini_multimodal", "gemini_vision"] = (
        "gemini_multimodal" if mime_type == "application/pdf" else "gemini_vision"
    )

    return NoticeFileExtractionResult(
        extractedText=formatted_text,
        pageCount=expected_pages or max(len(pages), 1),
        pages=pages,
        extractionMethod=method,
        detectedLanguages=detected_languages,
        warnings=warnings,
    )


def _has_garbled_or_incomplete_pdf_text(
    pages: list[ExtractedNoticePage],
    page_count: int,
    warnings: list[str],
) -> bool:
    """Detect scanned, mixed-scanned, or garbled legacy-font PDFs that need Gemini OCR."""
    formatted_text = _format_pages_text(pages)
    total_non_ws = sum(len("".join(p.text.split())) for p in pages)
    if total_non_ws < 20 or not formatted_text:
        return True
    # Mixed digital/scanned PDF: some pages have no selectable text
    empty_pages = sum(1 for p in pages if not p.text or not p.text.strip())
    if page_count > 1 and empty_pages > 0:
        return True
    # Replacement characters (\ufffd) or excessive non-printable chars indicate broken font encoding
    if "\ufffd" in formatted_text:
        return True
    return False


def extract_notice_from_file(
    file_bytes: bytes,
    mime_type: str,
    filename: str | None = None,
    *,
    client: genai.Client | None = None,
    model: str | None = None,
) -> dict:
    """Synchronously extract text, page results, languages, and warnings from PDF or image bytes."""
    if not isinstance(file_bytes, (bytes, bytearray)) or not file_bytes:
        raise ValueError("Uploaded file bytes must not be empty.")

    raw_bytes = bytes(file_bytes)
    normalized_mime = _normalize_mime_type(mime_type)

    if normalized_mime == "application/pdf":
        pages, page_count, warnings = _extract_pdf_with_pypdf(raw_bytes)
        formatted_text = _format_pages_text(pages)
        if not _has_garbled_or_incomplete_pdf_text(pages, page_count, warnings):
            result = NoticeFileExtractionResult(
                extractedText=formatted_text,
                pageCount=page_count,
                pages=pages,
                extractionMethod="pypdf",
                detectedLanguages=_detect_languages(formatted_text),
                warnings=warnings,
            )
            return result.model_dump()

        # Scanned, mixed, or legacy-font PDF fallback using Gemini multimodal
        multimodal_result = _extract_with_gemini_multimodal(
            raw_bytes,
            "application/pdf",
            filename=filename,
            expected_pages=page_count,
            client=client,
            model=model,
        )
        if warnings:
            multimodal_result.warnings = warnings + multimodal_result.warnings
        return multimodal_result.model_dump()

    image_result = _extract_with_gemini_multimodal(
        raw_bytes,
        normalized_mime,
        filename=filename,
        expected_pages=1,
        client=client,
        model=model,
    )
    return image_result.model_dump()


async def extractNoticeFromFile(
    fileBytes: bytes,
    mimeType: str,
    filename: str | None = None,
    *,
    client: genai.Client | None = None,
    model: str | None = None,
) -> dict:
    """Extract text, page-level results, languages, and warnings from PDF or image bytes."""
    return await asyncio.to_thread(
        extract_notice_from_file,
        fileBytes,
        mimeType,
        filename,
        client=client,
        model=model,
    )
