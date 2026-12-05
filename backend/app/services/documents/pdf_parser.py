"""PDF text extraction with page references using pypdf."""

import io
from dataclasses import dataclass
from typing import List

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from app.schemas.notice import SourcePage


class DocumentProcessingError(Exception):
    """Raised when a PDF cannot be parsed or contains no extractable text."""


@dataclass
class ExtractedPdfDocument:
    """Result of parsing an uploaded PDF."""

    page_count: int
    pages: List[SourcePage]
    formatted_text: str


def extract_pdf_text(pdf_bytes: bytes) -> ExtractedPdfDocument:
    """
    Extract text from a PDF byte payload while preserving 1-based page numbers.

    Raises DocumentProcessingError for corrupted, encrypted, or scanned/empty PDFs.
    """
    try:
        reader = PdfReader(io.BytesIO(pdf_bytes))
    except (PdfReadError, Exception) as exc:
        raise DocumentProcessingError(
            "Unable to read the uploaded PDF. The file may be corrupted or unsupported."
        ) from exc

    if reader.is_encrypted:
        try:
            decrypt_result = reader.decrypt("")
            if not decrypt_result:
                raise DocumentProcessingError(
                    "This PDF is password-protected and cannot be processed."
                )
        except DocumentProcessingError:
            raise
        except Exception as exc:
            raise DocumentProcessingError(
                "This PDF is encrypted and cannot be processed."
            ) from exc

    page_count = len(reader.pages)
    if page_count == 0:
        raise DocumentProcessingError("The uploaded PDF has no pages.")

    pages: List[SourcePage] = []
    formatted_sections: List[str] = []
    total_chars = 0

    for idx, page in enumerate(reader.pages, start=1):
        try:
            raw_text = page.extract_text() or ""
        except Exception:
            raw_text = ""

        cleaned = "\n".join(line.rstrip() for line in raw_text.splitlines()).strip()
        total_chars += len("".join(cleaned.split()))
        pages.append(SourcePage(page=idx, text=cleaned))
        if cleaned:
            formatted_sections.append(f"[Page {idx}]\n{cleaned}")

    if total_chars < 20:
        raise DocumentProcessingError(
            "Could not extract readable text from this PDF. "
            "Scanned image-only or blank PDFs are not supported in the MVP."
        )

    return ExtractedPdfDocument(
        page_count=page_count,
        pages=pages,
        formatted_text="\n\n".join(formatted_sections),
    )
