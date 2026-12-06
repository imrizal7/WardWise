"""End-to-end backend integration tests for Member 3's Gemini AI service layer."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = REPO_ROOT / "backend"
for path_str in (str(REPO_ROOT), str(BACKEND_ROOT)):
    if path_str not in sys.path:
        sys.path.insert(0, path_str)

from app.core.config import Settings, get_settings  # noqa: E402
from app.main import create_app  # noqa: E402
from app.repositories.database import WardWiseRepository, get_repository  # noqa: E402
from app.schemas.issue import IssueCategory  # noqa: E402
from app.services.gemini.gemini_service import (  # noqa: E402
    GeminiConfigurationError,
    GeminiRateLimitError,
    GeminiResponseError,
)
from app.services.gemini.notice_analysis import PDFProcessingError  # noqa: E402


def _build_pdf_bytes(pages_text: list[str]) -> bytes:
    """Build a valid multi-page PDF byte payload."""
    objects: list[bytes] = []
    page_obj_ids: list[int] = []
    next_id = 4

    for _ in pages_text:
        page_obj_ids.append(next_id)
        next_id += 2

    kids_str = " ".join(f"{pid} 0 R" for pid in page_obj_ids)
    objects.append(b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")
    objects.append(
        f"2 0 obj\n<< /Type /Pages /Kids [{kids_str}] /Count {len(pages_text)} >>\nendobj\n".encode()
    )
    objects.append(b"3 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n")

    for idx, text in enumerate(pages_text):
        page_id = page_obj_ids[idx]
        content_id = page_id + 1
        escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        stream = f"BT\n/F1 12 Tf\n72 720 Td\n({escaped}) Tj\nET\n".encode(
            "latin-1", errors="replace"
        )
        objects.append(
            (
                f"{page_id} 0 obj\n"
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
                f"/Resources << /Font << /F1 3 0 R >> >> /Contents {content_id} 0 R >>\n"
                f"endobj\n"
            ).encode()
        )
        objects.append(
            f"{content_id} 0 obj\n<< /Length {len(stream)} >>\nstream\n".encode()
            + stream
            + b"endstream\nendobj\n"
        )

    header = b"%PDF-1.4\n"
    body = bytearray()
    offsets = [0]
    current_offset = len(header)
    for obj in objects:
        offsets.append(current_offset)
        body.extend(obj)
        current_offset += len(obj)

    xref_offset = len(header) + len(body)
    xref_lines = [f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode()]
    for off in offsets[1:]:
        xref_lines.append(f"{off:010d} 00000 n \n".encode())

    trailer = (
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\n"
        f"startxref\n{xref_offset}\n%%EOF\n"
    ).encode()
    return header + bytes(body) + b"".join(xref_lines) + trailer


JPEG_BYTES = b"\xff\xd8\xff\xe0" + b"\x00" * 32
PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
WEBP_BYTES = b"RIFF\x24\x00\x00\x00WEBP" + b"\x00" * 24


@pytest.fixture()
def integration_env(tmp_path: Path):
    """Create a TestClient backed by the real GeminiServiceBridge and temp SQLite DB."""
    settings = Settings(
        _env_file=None,
        DATABASE_PATH=str(tmp_path / "integration.db"),
        UPLOAD_DIR=str(tmp_path / "uploads"),
        DEMO_ADMIN_TOKEN="test-demo-token",
    )
    repo = WardWiseRepository(settings.DATABASE_PATH, settings.UPLOAD_DIR)
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_repository] = lambda: repo

    with TestClient(app) as client:
        yield client, repo, settings


def test_default_upload_limit_is_20mb_and_rejects_oversized_files(
    integration_env, monkeypatch: pytest.MonkeyPatch
) -> None:
    client, _, settings = integration_env
    assert settings.MAX_PDF_SIZE_MB == 20
    assert settings.MAX_IMAGE_SIZE_MB == 20
    assert settings.max_pdf_bytes == 20 * 1024 * 1024

    oversized_pdf = b"%PDF-1.4\n" + b"0" * (20 * 1024 * 1024 + 1)
    res_pdf = client.post(
        "/api/notices/analyze",
        files={"file": ("huge_notice.pdf", oversized_pdf, "application/pdf")},
    )
    assert res_pdf.status_code == 413

    oversized_img = PNG_BYTES + b"0" * (20 * 1024 * 1024 + 1)
    res_img = client.post(
        "/api/notices/analyze",
        files={"file": ("huge_notice.png", oversized_img, "image/png")},
    )
    assert res_img.status_code == 413

    res_issue = client.post(
        "/api/issues/analyze",
        data={"description": "Large pothole blocking traffic near Ward 2"},
        files={"image": ("huge_issue.png", oversized_img, "image/png")},
    )
    assert res_issue.status_code == 413


def test_pdf_upload_extraction_analysis_and_db_persistence(
    integration_env, monkeypatch: pytest.MonkeyPatch
) -> None:
    client, repo, _ = integration_env
    pdf_bytes = _build_pdf_bytes([
        "Kathmandu Ward 4 Notice: Drinking water pipeline maintenance on Dec 18, 2026.",
        "Contact Ward 4 office before Dec 15, 2026 for emergency tanker requests.",
    ])

    extract_calls: list[tuple[bytes, str]] = []
    analyze_calls: list[tuple[str, str]] = []

    async def fake_extract(file_bytes: bytes, mime_type: str, filename: str | None = None):
        extract_calls.append((file_bytes, mime_type))
        return {
            "extractedText": (
                "[Page 1]\nKathmandu Ward 4 Notice: Drinking water pipeline maintenance on Dec 18, 2026.\n\n"
                "[Page 2]\nContact Ward 4 office before Dec 15, 2026 for emergency tanker requests."
            ),
            "pageCount": 2,
            "pages": [
                {"page": 1, "text": "Kathmandu Ward 4 Notice: Drinking water pipeline maintenance on Dec 18, 2026."},
                {"page": 2, "text": "Contact Ward 4 office before Dec 15, 2026 for emergency tanker requests."},
            ],
            "extractionMethod": "pypdf",
            "detectedLanguages": ["en"],
            "warnings": ["Page 2 footer stamp slightly faded."],
        }

    async def fake_analyze(document_text: str, language: str = "en"):
        analyze_calls.append((document_text, language))
        return {
            "noticeType": "water_supply",
            "title": "Ward 4 Water Pipeline Maintenance",
            "issuingAuthority": "Kathmandu Ward 4 Office",
            "publishedDate": "2026-12-05",
            "deadline": "2026-12-15",
            "projectName": "Ward 4 Water Pipeline Maintenance",
            "location": "Ward 4",
            "budgetText": None,
            "tenderReference": None,
            "summaryEn": "Water supply maintenance scheduled for Dec 18, 2026.",
            "summaryNe": "वडा ४ मा खानेपानी पाइपलाइन मर्मत सूचना।",
            "keyPoints": ["Maintenance on Dec 18, 2026", "Tanker requests before Dec 15, 2026"],
            "missingFields": ["budgetText"],
            "uncertainties": [],
            "sourcePages": [1, 2],
        }

    import app.services.gemini.notice_extraction as ne_mod
    import app.services.gemini.notice_analysis as na_mod

    monkeypatch.setattr(ne_mod, "extractNoticeFromFile", fake_extract)
    monkeypatch.setattr(na_mod, "analyzeNotice", fake_analyze)

    res = client.post(
        "/api/notices/analyze",
        files={"file": ("ward4_water.pdf", pdf_bytes, "application/pdf")},
        data={"language": "en", "sourceUrl": "https://example.gov.np/water.pdf"},
    )
    assert res.status_code == 200, res.text
    data = res.json()

    # No duplicate calls
    assert len(extract_calls) == 1
    assert extract_calls[0] == (pdf_bytes, "application/pdf")
    assert len(analyze_calls) == 1
    assert "[Page 1]" in analyze_calls[0][0]
    assert "[Page 2]" in analyze_calls[0][0]

    # Warnings & extraction metadata preserved in response
    assert data["fileName"] == "ward4_water.pdf"
    assert data["mimeType"] == "application/pdf"
    assert data["extractionMethod"] == "pypdf"
    assert data["detectedLanguages"] == ["en"]
    assert data["extractionWarnings"] == ["Page 2 footer stamp slightly faded."]
    assert len(data["pages"]) == 2
    assert data["extraction"]["title"] == "Ward 4 Water Pipeline Maintenance"

    # Verify SQLite persistence of all required extraction fields
    doc = repo.get_document(data["documentId"])
    assert doc is not None
    assert doc["fileName"] == "ward4_water.pdf"
    assert doc["mimeType"] == "application/pdf"
    assert doc["extractionMethod"] == "pypdf"
    assert doc["detectedLanguages"] == ["en"]
    assert doc["extractionWarnings"] == ["Page 2 footer stamp slightly faded."]
    assert len(doc["pages"]) == 2
    assert "Drinking water pipeline maintenance" in doc["fullText"]


@pytest.mark.parametrize(
    ("filename", "content_type", "payload", "expected_mime"),
    [
        ("notice.jpg", "image/jpeg", JPEG_BYTES, "image/jpeg"),
        ("notice.jpeg", "image/jpg", JPEG_BYTES, "image/jpeg"),
        ("notice.png", "image/png", PNG_BYTES, "image/png"),
        ("notice.webp", "image/webp", WEBP_BYTES, "image/webp"),
    ],
)
def test_image_notice_uploads_supported_with_correct_mime_types(
    integration_env,
    monkeypatch: pytest.MonkeyPatch,
    filename: str,
    content_type: str,
    payload: bytes,
    expected_mime: str,
) -> None:
    client, repo, _ = integration_env
    captured: list[tuple[bytes, str]] = []

    async def fake_extract(file_bytes: bytes, mime_type: str, filename: str | None = None):
        captured.append((file_bytes, mime_type))
        return {
            "extractedText": "[Page 1]\nWard 7 Public Cleanliness Drive on Saturday.",
            "pageCount": 1,
            "pages": [{"page": 1, "text": "Ward 7 Public Cleanliness Drive on Saturday."}],
            "extractionMethod": "gemini_vision",
            "detectedLanguages": ["en", "ne"],
            "warnings": ["Slightly skewed photo"],
        }

    async def fake_analyze(document_text: str, language: str = "en"):
        return {
            "noticeType": "public_notice",
            "title": "Ward 7 Cleanliness Drive",
            "summaryEn": "Public cleanliness drive on Saturday.",
            "summaryNe": "शनिबार सार्वजनिक सरसफाइ अभियान।",
            "sourcePages": [1],
        }

    import app.services.gemini.notice_extraction as ne_mod
    import app.services.gemini.notice_analysis as na_mod

    monkeypatch.setattr(ne_mod, "extractNoticeFromFile", fake_extract)
    monkeypatch.setattr(na_mod, "analyzeNotice", fake_analyze)

    res = client.post(
        "/api/notices/analyze",
        files={"file": (filename, payload, content_type)},
        data={"language": "en"},
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert captured == [(payload, expected_mime)]
    assert body["mimeType"] == expected_mime
    assert body["extractionMethod"] == "gemini_vision"
    assert body["detectedLanguages"] == ["en", "ne"]
    assert body["extractionWarnings"] == ["Slightly skewed photo"]

    doc = repo.get_document(body["documentId"])
    assert doc is not None
    assert doc["mimeType"] == expected_mime
    assert doc["extractionMethod"] == "gemini_vision"


def test_invalid_file_types_rejected(integration_env) -> None:
    client, _, _ = integration_env

    res_txt = client.post(
        "/api/notices/analyze",
        files={"file": ("notice.txt", b"Plain text notice", "text/plain")},
    )
    assert res_txt.status_code == 400

    res_bad_sig = client.post(
        "/api/notices/analyze",
        files={"file": ("fake.png", b"NOT_A_PNG", "image/png")},
    )
    assert res_bad_sig.status_code == 400

    res_bad_issue_img = client.post(
        "/api/issues/analyze",
        data={"description": "Broken streetlight on main road"},
        files={"image": ("script.sh", b"#!/bin/sh", "text/plain")},
    )
    assert res_bad_issue_img.status_code == 400


def test_notice_qa_uses_uploaded_notice_and_preserves_page_evidence(
    integration_env, monkeypatch: pytest.MonkeyPatch
) -> None:
    client, repo, _ = integration_env
    pdf_bytes = _build_pdf_bytes([
        "Ward 3 Road Paving Notice.",
        "Bids must be submitted by December 28, 2026 at Room 204.",
    ])

    async def fake_extract(file_bytes: bytes, mime_type: str, filename: str | None = None):
        return {
            "extractedText": (
                "[Page 1]\nWard 3 Road Paving Notice.\n\n"
                "[Page 2]\nBids must be submitted by December 28, 2026 at Room 204."
            ),
            "pageCount": 2,
            "pages": [
                {"page": 1, "text": "Ward 3 Road Paving Notice."},
                {"page": 2, "text": "Bids must be submitted by December 28, 2026 at Room 204."},
            ],
            "extractionMethod": "pypdf",
            "detectedLanguages": ["en"],
            "warnings": [],
        }

    async def fake_analyze(document_text: str, language: str = "en"):
        return {
            "noticeType": "tender",
            "title": "Ward 3 Road Paving Tender",
            "summaryEn": "Road paving tender in Ward 3.",
            "summaryNe": "वडा ३ सडक कालोपत्रे बोलपत्र।",
            "sourcePages": [1, 2],
        }

    qa_contexts: list[tuple[str, str]] = []

    async def fake_qa(document_text: str, question: str):
        qa_contexts.append((document_text, question))
        if "budget" in question.lower():
            return {
                "answer": "The uploaded notice does not specify a budget.",
                "language": "en",
                "cannot_answer": True,
                "source_pages": [],
                "source_sections": [],
                "supporting_excerpt": "",
                "confidence": "high",
                "caveats": [],
            }
        return {
            "answer": "Bids must be submitted by December 28, 2026 at Room 204.",
            "language": "en",
            "cannot_answer": False,
            "source_pages": [2],
            "source_sections": ["Submission Details"],
            "supporting_excerpt": "Bids must be submitted by December 28, 2026 at Room 204.",
            "confidence": "high",
            "caveats": [],
        }

    import app.services.gemini.notice_extraction as ne_mod
    import app.services.gemini.notice_analysis as na_mod
    import app.services.gemini.notice_qa as nq_mod

    monkeypatch.setattr(ne_mod, "extractNoticeFromFile", fake_extract)
    monkeypatch.setattr(na_mod, "analyzeNotice", fake_analyze)
    monkeypatch.setattr(nq_mod, "answerNoticeQuestion", fake_qa)

    analyze_res = client.post(
        "/api/notices/analyze",
        files={"file": ("ward3_paving.pdf", pdf_bytes, "application/pdf")},
    )
    doc_id = analyze_res.json()["documentId"]

    pub_res = client.post(
        "/api/notices/publish",
        json={
            "documentId": doc_id,
            "noticeType": "tender",
            "title": "Ward 3 Road Paving Tender",
            "summaryEn": "Road paving tender in Ward 3.",
            "sourcePages": [1, 2],
        },
        headers={"X-Demo-Admin-Token": "test-demo-token"},
    )
    assert pub_res.status_code == 201
    notice_id = pub_res.json()["notice"]["id"]

    qa_res = client.post(
        f"/api/notices/{notice_id}/ask",
        json={"question": "Where and when must bids be submitted?"},
    )
    assert qa_res.status_code == 200, qa_res.text
    qa_data = qa_res.json()
    assert qa_data["cannotAnswer"] is False
    assert len(qa_data["evidence"]) == 1
    assert qa_data["evidence"][0]["page"] == 2
    assert qa_data["evidence"][0]["section"] == "Submission Details"
    assert "Room 204" in qa_data["evidence"][0]["quote"]
    assert "Ward 3 Road Paving Notice." in qa_contexts[0][0]

    unans_res = client.post(
        f"/api/notices/{notice_id}/ask",
        json={"question": "What is the allocated budget?"},
    )
    assert unans_res.status_code == 200
    assert unans_res.json()["cannotAnswer"] is True
    assert unans_res.json()["evidence"] == []

    # Verify Q&A persisted in SQLite
    rows = repo.conn.execute(
        "SELECT * FROM questions WHERE notice_id = ?", (notice_id,)
    ).fetchall()
    assert len(rows) == 2


@pytest.mark.parametrize(
    ("raw_category", "expected_category"),
    [
        ("pothole", IssueCategory.POTHOLE.value),
        ("road", IssueCategory.POTHOLE.value),
        ("drainage", IssueCategory.DRAINAGE.value),
        ("waste", IssueCategory.WASTE.value),
        ("streetlight", IssueCategory.STREETLIGHT.value),
        ("footpath", IssueCategory.FOOTPATH.value),
        ("water_supply", IssueCategory.WATER_SUPPLY.value),
        ("other", IssueCategory.OTHER.value),
    ],
)
def test_issue_classification_all_seven_categories_and_optional_image(
    integration_env,
    monkeypatch: pytest.MonkeyPatch,
    raw_category: str,
    expected_category: str,
) -> None:
    client, _, _ = integration_env
    captured: list[tuple[str, bytes | None, str | None]] = []

    async def fake_classify(
        description: str,
        image: bytes | None = None,
        mime_type: str | None = None,
    ):
        captured.append((description, image, mime_type))
        return {
            "category": raw_category,
            "summary": f"Classified as {expected_category}",
            "observations": ["Observed issue"],
            "possible_impact": "Affects pedestrians",
            "missing_information": ["Exact pole number"],
            "complaint_draft_en": "Please inspect.",
            "complaint_draft_ne": "कृपया जाँच गर्नुहोस्।",
            "confidence": "high",
            "caveats": [],
        }

    import app.services.gemini.issue_classification as ic_mod

    monkeypatch.setattr(ic_mod, "classifyIssue", fake_classify)

    res = client.post(
        "/api/issues/analyze",
        data={"description": "Issue reported near Ward 5 chowk", "location": "Ward 5"},
        files={"image": ("photo.webp", WEBP_BYTES, "image/webp")},
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["category"] == expected_category
    assert body["missingDetails"] == ["Exact pole number"]
    assert body["imageRef"] is not None
    assert captured[0][1] == WEBP_BYTES
    assert captured[0][2] == "image/webp"


def test_gemini_service_error_mapping_and_credential_redaction(
    integration_env, monkeypatch: pytest.MonkeyPatch
) -> None:
    client, _, _ = integration_env
    pdf_bytes = _build_pdf_bytes(["Ward 1 public notice for error handling tests."])

    import app.services.gemini.notice_extraction as ne_mod
    import app.services.gemini.notice_analysis as na_mod

    async def ok_extract(file_bytes: bytes, mime_type: str, filename: str | None = None):
        return {
            "extractedText": "[Page 1]\nWard 1 public notice.",
            "pageCount": 1,
            "pages": [{"page": 1, "text": "Ward 1 public notice."}],
            "extractionMethod": "pypdf",
            "detectedLanguages": ["en"],
            "warnings": [],
        }

    monkeypatch.setattr(ne_mod, "extractNoticeFromFile", ok_extract)

    # 1. Missing API key -> 503 without exposing key
    async def raise_config(*args, **kwargs):
        raise GeminiConfigurationError("GEMINI_API_KEY is missing")

    monkeypatch.setattr(na_mod, "analyzeNotice", raise_config)
    r503 = client.post(
        "/api/notices/analyze",
        files={"file": ("n.pdf", pdf_bytes, "application/pdf")},
    )
    assert r503.status_code == 503

    # 2. Rate limit -> 429
    async def raise_rate(*args, **kwargs):
        raise GeminiRateLimitError("Quota exceeded for AIzaSyDummySecretKey1234567890")

    monkeypatch.setattr(na_mod, "analyzeNotice", raise_rate)
    r429 = client.post(
        "/api/notices/analyze",
        files={"file": ("n.pdf", pdf_bytes, "application/pdf")},
    )
    assert r429.status_code == 429
    assert "AIzaSy" not in r429.text

    # 3. Malformed response -> 502 with API key redacted
    async def raise_resp(*args, **kwargs):
        raise GeminiResponseError("Bad response using key AIzaSySecretToken987654321")

    monkeypatch.setattr(na_mod, "analyzeNotice", raise_resp)
    r502 = client.post(
        "/api/notices/analyze",
        files={"file": ("n.pdf", pdf_bytes, "application/pdf")},
    )
    assert r502.status_code == 502
    assert "AIzaSySecretToken987654321" not in r502.text

    # 4. Corrupted/unreadable PDF -> 422
    async def raise_pdf(*args, **kwargs):
        raise PDFProcessingError("PDF is password-protected")

    monkeypatch.setattr(ne_mod, "extractNoticeFromFile", raise_pdf)
    r422 = client.post(
        "/api/notices/analyze",
        files={"file": ("n.pdf", pdf_bytes, "application/pdf")},
    )
    assert r422.status_code == 422
