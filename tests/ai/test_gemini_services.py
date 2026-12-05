"""Mocked unit tests for WardWise Gemini AI services."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from google.genai import errors as genai_errors

# Ensure repository root is importable when running pytest from any working directory
REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app.services.gemini import (
    GeminiConfigurationError,
    GeminiRateLimitError,
    GeminiResponseError,
    GeminiServiceError,
    analyze_notice,
    answer_notice_question,
    classify_issue,
)
from backend.app.services.gemini.gemini_service import (
    DEFAULT_GEMINI_MODEL,
    get_gemini_api_key,
    get_gemini_model,
)


def _mock_client_with_text(text: str) -> MagicMock:
    """Create a mock genai.Client returning the given response text."""
    client = MagicMock()
    client.models.generate_content.return_value = SimpleNamespace(text=text)
    return client


def test_env_configuration(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(GeminiConfigurationError):
        get_gemini_api_key()

    monkeypatch.setenv("GEMINI_API_KEY", "test-key-123")
    assert get_gemini_api_key() == "test-key-123"

    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    assert get_gemini_model() == DEFAULT_GEMINI_MODEL

    monkeypatch.setenv("GEMINI_MODEL", "gemini-2.5-pro")
    assert get_gemini_model() == "gemini-2.5-pro"


def test_analyze_notice_success() -> None:
    payload = {
        "noticeType": "tender",
        "title": "Ward 5 Road Maintenance",
        "issuingAuthority": "Kathmandu Metropolitan City",
        "publishedDate": "2082-11-01",
        "deadline": "2082-11-15",
        "projectName": "Ward 5 Blacktop",
        "location": "Ward 5",
        "budgetText": "Estimated cost: NPR 25,00,000",
        "tenderReference": "KMC-W5-2082-09",
        "summaryEn": "Tender for road maintenance in Ward 5.",
        "summaryNe": "वडा ५ को सडक मर्मतका लागि बोलपत्र।",
        "keyPoints": ["Submission deadline is 2082-11-15"],
        "missingFields": [],
        "uncertainties": [],
        "sourcePages": [1, 2],
    }
    client = _mock_client_with_text(json.dumps(payload))

    result = analyze_notice("[Page 1] Tender notice...", language="both", client=client)

    assert result["noticeType"] == "tender"
    assert result["tenderReference"] == "KMC-W5-2082-09"
    assert result["sourcePages"] == [1, 2]
    client.models.generate_content.assert_called_once()


def test_analyze_notice_handles_markdown_fences() -> None:
    payload = {
        "noticeType": "public_notice",
        "title": "Water Supply Schedule",
        "issuingAuthority": None,
        "publishedDate": None,
        "deadline": None,
        "projectName": None,
        "location": "Ward 3",
        "budgetText": None,
        "tenderReference": None,
        "summaryEn": "Water supply notice.",
        "summaryNe": None,
        "keyPoints": [],
        "missingFields": ["issuingAuthority", "publishedDate"],
        "uncertainties": [],
        "sourcePages": [1],
    }
    fenced = f"```json\n{json.dumps(payload)}\n```"
    client = _mock_client_with_text(fenced)

    result = analyze_notice("Water supply notice", language="en", client=client)
    assert result["issuingAuthority"] is None
    assert "issuingAuthority" in result["missingFields"]


def test_analyze_notice_empty_input_raises() -> None:
    with pytest.raises(ValueError):
        analyze_notice("   ")


def test_answer_notice_question_grounded() -> None:
    payload = {
        "answer": "The submission deadline is 2082-11-15 as stated on page 2.",
        "cannotAnswer": False,
        "evidence": [{"page": 2, "quote": "Last date of submission: 2082-11-15"}],
    }
    client = _mock_client_with_text(json.dumps(payload))

    result = answer_notice_question(
        "[Page 2] Last date of submission: 2082-11-15",
        "When is the deadline?",
        client=client,
    )

    assert result["cannotAnswer"] is False
    assert result["evidence"][0]["page"] == 2


def test_answer_notice_question_missing_info() -> None:
    payload = {
        "answer": "The supplied notice does not specify the contractor phone number.",
        "cannotAnswer": True,
        "evidence": [],
    }
    client = _mock_client_with_text(json.dumps(payload))

    result = answer_notice_question(
        "[Page 1] Road maintenance notice.",
        "What is the contractor's phone number?",
        client=client,
    )

    assert result["cannotAnswer"] is True
    assert result["evidence"] == []


def test_answer_notice_question_empty_inputs_raise() -> None:
    with pytest.raises(ValueError):
        answer_notice_question("", "Question?")
    with pytest.raises(ValueError):
        answer_notice_question("Notice text", "   ")


def test_classify_issue_text_only() -> None:
    payload = {
        "category": "drainage",
        "summary": "Possible blocked roadside drainage near school.",
        "missingDetails": ["Exact ward number"],
        "confidence": "medium",
        "caveats": ["AI-suggested category; citizen confirmation required."],
    }
    client = _mock_client_with_text(json.dumps(payload))

    result = classify_issue("Water is overflowing from the roadside drain.", client=client)

    assert result["category"] == "drainage"
    assert result["confidence"] == "medium"
    assert len(result["caveats"]) == 1


def test_classify_issue_with_image() -> None:
    payload = {
        "category": "pothole",
        "summary": "Possible pothole on paved road.",
        "missingDetails": [],
        "confidence": "high",
        "caveats": ["Citizen confirmation required."],
    }
    client = _mock_client_with_text(json.dumps(payload))

    result = classify_issue(
        "Large pothole on main road",
        image_bytes=b"\x89PNG\r\n\x1a\nfake",
        mime_type="image/png",
        client=client,
    )

    assert result["category"] == "pothole"
    call_kwargs = client.models.generate_content.call_args.kwargs
    assert isinstance(call_kwargs["contents"], list)
    assert len(call_kwargs["contents"]) == 2


def test_classify_issue_image_without_mime_raises() -> None:
    with pytest.raises(ValueError):
        classify_issue("Broken streetlight", image_bytes=b"1234", mime_type=None)


def test_malformed_json_raises_response_error() -> None:
    client = _mock_client_with_text("{not valid json")
    with pytest.raises(GeminiResponseError):
        analyze_notice("Valid notice text", client=client)


def test_invalid_schema_raises_response_error() -> None:
    bad_payload = {
        "category": "invalid_category",
        "summary": "Something",
        "missingDetails": [],
        "confidence": "medium",
        "caveats": [],
    }
    client = _mock_client_with_text(json.dumps(bad_payload))
    with pytest.raises(GeminiResponseError):
        classify_issue("Some issue", client=client)


def test_rate_limit_error_mapped() -> None:
    client = MagicMock()
    client.models.generate_content.side_effect = genai_errors.APIError(
        code=429,
        response_json={"error": {"message": "Quota exceeded"}},
    )
    with pytest.raises(GeminiRateLimitError):
        analyze_notice("Some notice", client=client)


def test_generic_api_error_mapped() -> None:
    client = MagicMock()
    client.models.generate_content.side_effect = genai_errors.APIError(
        code=500,
        response_json={"error": {"message": "Internal error"}},
    )
    with pytest.raises(GeminiServiceError):
        analyze_notice("Some notice", client=client)
