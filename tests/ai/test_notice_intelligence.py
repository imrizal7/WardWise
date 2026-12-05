"""Tests for Government Notice Intelligence (analyzeNotice) and PDF processing."""

from __future__ import annotations

import asyncio
import io
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from google.genai import errors as genai_errors
from pypdf import PdfWriter

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app.services.gemini import (
    GeminiServiceError,
    PDFProcessingError,
    analyzeNotice,
    extract_text_from_pdf,
)


def _mock_client(payload: dict) -> MagicMock:
    client = MagicMock()
    client.models.generate_content.return_value = SimpleNamespace(
        text=json.dumps(payload, ensure_ascii=False)
    )
    return client


def _make_blank_pdf_bytes(num_pages: int = 1) -> bytes:
    """Create a valid PDF with blank pages (simulates a scanned/image-only PDF)."""
    writer = PdfWriter()
    for _ in range(num_pages):
        writer.add_blank_page(width=612, height=792)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def test_analyze_notice_normal_pdf_path(tmp_path: Path) -> None:
    pdf_path = tmp_path / "notice.pdf"
    pdf_path.write_bytes(_make_blank_pdf_bytes(1))

    payload = {
        "noticeType": "tender",
        "title": "Ward 2 Drainage Repair",
        "issuingAuthority": "Lalitpur Metropolitan City",
        "publishedDate": "2082-10-10",
        "deadline": "2082-10-25",
        "projectName": "Ward 2 Drainage",
        "location": "Ward 2",
        "budgetText": "NPR 15,00,000",
        "tenderReference": "LMC-082-04",
        "summaryEn": "Tender for drainage repair in Ward 2.",
        "summaryNe": "वडा २ मा ढल मर्मतका लागि बोलपत्र।",
        "keyPoints": ["Deadline is 2082-10-25"],
        "missingFields": [],
        "uncertainties": [],
        "sourcePages": [1],
    }
    client = _mock_client(payload)

    with patch(
        "backend.app.services.gemini.notice_analysis.extract_text_from_pdf",
        return_value=("[Page 1]\nLalitpur Metropolitan City Tender Notice", 1),
    ):
        result = asyncio.run(analyzeNotice(pdf_path, "both", client=client))

    assert result["title"] == "Ward 2 Drainage Repair"
    assert result["sourcePages"] == [1]


def test_analyze_notice_multipage_pdf_preserves_pages() -> None:
    payload = {
        "noticeType": "project",
        "title": "Community Park Upgrade",
        "issuingAuthority": "Pokhara Metropolitan City",
        "publishedDate": "2082-11-01",
        "deadline": None,
        "projectName": "Community Park",
        "location": "Ward 7",
        "budgetText": "Approved budget: NPR 40,00,000",
        "tenderReference": None,
        "summaryEn": "Project announcement for park upgrade.",
        "summaryNe": "पार्क स्तरोन्नति आयोजनाको सूचना।",
        "keyPoints": ["Approved budget NPR 40,00,000"],
        "missingFields": ["deadline", "tenderReference"],
        "uncertainties": [],
        "sourcePages": [1, 2],
    }
    client = _mock_client(payload)

    with patch(
        "backend.app.services.gemini.notice_analysis.extract_text_from_pdf",
        return_value=("[Page 1]\nPark Upgrade\n\n[Page 2]\nApproved budget: NPR 40,00,000", 2),
    ):
        result = asyncio.run(analyzeNotice(b"%PDF-1.4 fake", "both", client=client))

    assert result["sourcePages"] == [1, 2]
    assert result["deadline"] is None
    assert "deadline" in result["missingFields"]


def test_analyze_notice_missing_budget_and_ambiguous_dates() -> None:
    payload = {
        "noticeType": "public_notice",
        "title": "Road Closure Notice",
        "issuingAuthority": "Ward 4 Office",
        "publishedDate": "2082-11-05",
        "deadline": None,
        "projectName": None,
        "location": "Main Chowk",
        "budgetText": None,
        "tenderReference": None,
        "summaryEn": "Temporary road closure for maintenance.",
        "summaryNe": "मर्मतका लागि सडक बन्द सम्बन्धी सूचना।",
        "keyPoints": [],
        "missingFields": ["deadline", "budgetText"],
        "uncertainties": ["Notice mentions 'next week' without an exact end date."],
        "sourcePages": [1],
    }
    client = _mock_client(payload)

    result = asyncio.run(analyzeNotice("Road Closure Notice. Works start next week.", "both", client=client))
    assert result["budgetText"] is None
    assert len(result["uncertainties"]) == 1


def test_analyze_notice_nepali_notice() -> None:
    payload = {
        "noticeType": "public_notice",
        "title": "खानेपानी मर्मत सूचना",
        "issuingAuthority": "वडा नं. ३ कार्यालय",
        "publishedDate": "२०८२/११/१०",
        "deadline": None,
        "projectName": "खानेपानी पाइपलाइन मर्मत",
        "location": "वडा नं. ३",
        "budgetText": None,
        "tenderReference": None,
        "summaryEn": "Notice regarding drinking water pipeline repair in Ward 3.",
        "summaryNe": "वडा नं. ३ मा खानेपानी पाइपलाइन मर्मत सम्बन्धी सूचना।",
        "keyPoints": ["पाइपलाइन मर्मत कार्य"],
        "missingFields": ["deadline", "budgetText"],
        "uncertainties": [],
        "sourcePages": [1],
    }
    client = _mock_client(payload)

    result = asyncio.run(analyzeNotice("वडा नं. ३ कार्यालयको खानेपानी मर्मत सूचना", "both", client=client))
    assert result["title"] == "खानेपानी मर्मत सूचना"
    assert result["summaryNe"] != ""


def test_scanned_pdf_falls_back_to_multimodal_bytes() -> None:
    pdf_bytes = _make_blank_pdf_bytes(2)
    payload = {
        "noticeType": "tender",
        "title": "Scanned Tender",
        "issuingAuthority": "Municipality",
        "publishedDate": None,
        "deadline": None,
        "projectName": None,
        "location": None,
        "budgetText": None,
        "tenderReference": None,
        "summaryEn": "Extracted from scanned PDF.",
        "summaryNe": "स्क्यान गरिएको पीडीएफबाट निकालिएको।",
        "keyPoints": [],
        "missingFields": [],
        "uncertainties": [],
        "sourcePages": [1, 2],
    }
    client = _mock_client(payload)

    result = asyncio.run(analyzeNotice(pdf_bytes, "both", client=client))
    assert result["title"] == "Scanned Tender"
    call_kwargs = client.models.generate_content.call_args.kwargs
    assert isinstance(call_kwargs["contents"], list)
    assert len(call_kwargs["contents"]) == 2


def test_empty_or_corrupted_pdf_raises() -> None:
    with pytest.raises(PDFProcessingError):
        asyncio.run(analyzeNotice(b""))

    with pytest.raises(PDFProcessingError):
        extract_text_from_pdf(b"not a valid pdf at all")


def test_unsupported_file_extension_raises(tmp_path: Path) -> None:
    txt_file = tmp_path / "notice.txt"
    txt_file.write_text("hello", encoding="utf-8")
    with pytest.raises(PDFProcessingError):
        asyncio.run(analyzeNotice(txt_file))


def test_gemini_api_failure_raises() -> None:
    client = MagicMock()
    client.models.generate_content.side_effect = genai_errors.APIError(
        code=503,
        response_json={"error": {"message": "Service unavailable"}},
    )
    with pytest.raises(GeminiServiceError):
        asyncio.run(analyzeNotice("Valid notice text", "both", client=client))
