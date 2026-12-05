"""Tests for document-grounded Q&A (answerNoticeQuestion)."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from google.genai import errors as genai_errors

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app.services.gemini import (
    GeminiServiceError,
    answerNoticeQuestion,
)
from backend.app.services.gemini.notice_qa import MAX_QA_DOCUMENT_CHARS


def _mock_client(payload: dict) -> MagicMock:
    client = MagicMock()
    client.models.generate_content.return_value = SimpleNamespace(
        text=json.dumps(payload, ensure_ascii=False)
    )
    return client


SAMPLE_NOTICE = (
    "[Page 1]\n"
    "Kathmandu Metropolitan City - Ward 5 Office\n"
    "Tender Notice: KMC-W5-2082-09\n"
    "Project: Ward 5 Road Blacktop\n"
    "Estimated Cost: NPR 25,00,000\n"
    "[Page 2]\n"
    "Section 3: Eligibility Criteria\n"
    "Registered Class-D contractors with valid tax clearance are eligible.\n"
    "Section 4: Submission Deadline\n"
    "Bids must be submitted by 2082-11-15 at 12:00 PM."
)


def test_qa_deadline_question() -> None:
    payload = {
        "answer": "The bid submission deadline is 2082-11-15 at 12:00 PM.",
        "language": "en",
        "cannot_answer": False,
        "source_pages": [2],
        "source_sections": ["Section 4: Submission Deadline"],
        "supporting_excerpt": "Bids must be submitted by 2082-11-15 at 12:00 PM.",
        "confidence": "high",
        "caveats": [],
    }
    res = asyncio.run(
        answerNoticeQuestion(SAMPLE_NOTICE, "What is the deadline?", client=_mock_client(payload))
    )
    assert res["cannot_answer"] is False
    assert res["source_pages"] == [2]
    assert "2082-11-15" in res["answer"]


def test_qa_budget_question() -> None:
    payload = {
        "answer": "The estimated cost of the project is NPR 25,00,000.",
        "language": "en",
        "cannot_answer": False,
        "source_pages": [1],
        "source_sections": [],
        "supporting_excerpt": "Estimated Cost: NPR 25,00,000",
        "confidence": "high",
        "caveats": [],
    }
    res = asyncio.run(
        answerNoticeQuestion(SAMPLE_NOTICE, "What is the project budget?", client=_mock_client(payload))
    )
    assert "25,00,000" in res["answer"]
    assert res["source_pages"] == [1]


def test_qa_eligibility_question() -> None:
    payload = {
        "answer": "Registered Class-D contractors with valid tax clearance are eligible.",
        "language": "en",
        "cannot_answer": False,
        "source_pages": [2],
        "source_sections": ["Section 3: Eligibility Criteria"],
        "supporting_excerpt": "Registered Class-D contractors with valid tax clearance are eligible.",
        "confidence": "high",
        "caveats": [],
    }
    res = asyncio.run(
        answerNoticeQuestion(SAMPLE_NOTICE, "Who is eligible to apply?", client=_mock_client(payload))
    )
    assert res["cannot_answer"] is False
    assert "Class-D" in res["answer"]


def test_qa_issuing_authority_question() -> None:
    payload = {
        "answer": "The notice was issued by Kathmandu Metropolitan City - Ward 5 Office.",
        "language": "en",
        "cannot_answer": False,
        "source_pages": [1],
        "source_sections": [],
        "supporting_excerpt": "Kathmandu Metropolitan City - Ward 5 Office",
        "confidence": "high",
        "caveats": [],
    }
    res = asyncio.run(
        answerNoticeQuestion(SAMPLE_NOTICE, "Who issued this notice?", client=_mock_client(payload))
    )
    assert "Kathmandu Metropolitan City" in res["answer"]


def test_qa_absent_information() -> None:
    payload = {
        "answer": "The supplied notice does not specify the contact phone number.",
        "language": "en",
        "cannot_answer": True,
        "source_pages": [],
        "source_sections": [],
        "supporting_excerpt": "",
        "confidence": "high",
        "caveats": [],
    }
    res = asyncio.run(
        answerNoticeQuestion(SAMPLE_NOTICE, "What is the contact phone number?", client=_mock_client(payload))
    )
    assert res["cannot_answer"] is True
    assert res["source_pages"] == []


def test_qa_nepali_question() -> None:
    payload = {
        "answer": "बोलपत्र पेश गर्ने अन्तिम मिति २०८२-११-१५ दिउँसो १२:०० बजेसम्म हो।",
        "language": "ne",
        "cannot_answer": False,
        "source_pages": [2],
        "source_sections": ["Section 4: Submission Deadline"],
        "supporting_excerpt": "Bids must be submitted by 2082-11-15 at 12:00 PM.",
        "confidence": "high",
        "caveats": [],
    }
    res = asyncio.run(
        answerNoticeQuestion(SAMPLE_NOTICE, "बोलपत्र पेश गर्ने अन्तिम मिति कहिले हो?", client=_mock_client(payload))
    )
    assert res["language"] == "ne"
    assert res["cannot_answer"] is False


def test_qa_ambiguous_question() -> None:
    payload = {
        "answer": "The notice mentions an estimated cost of NPR 25,00,000, but does not clarify if VAT is included.",
        "language": "en",
        "cannot_answer": False,
        "source_pages": [1],
        "source_sections": [],
        "supporting_excerpt": "Estimated Cost: NPR 25,00,000",
        "confidence": "medium",
        "caveats": ["Notice does not specify whether VAT is included in the estimated cost."],
    }
    res = asyncio.run(
        answerNoticeQuestion(SAMPLE_NOTICE, "Does the amount include VAT?", client=_mock_client(payload))
    )
    assert res["confidence"] == "medium"
    assert len(res["caveats"]) == 1


def test_qa_unrelated_question() -> None:
    payload = {
        "answer": "The supplied notice does not contain information about weather forecasts.",
        "language": "en",
        "cannot_answer": True,
        "source_pages": [],
        "source_sections": [],
        "supporting_excerpt": "",
        "confidence": "high",
        "caveats": ["Question is unrelated to the supplied notice."],
    }
    res = asyncio.run(
        answerNoticeQuestion(SAMPLE_NOTICE, "What is the weather tomorrow?", client=_mock_client(payload))
    )
    assert res["cannot_answer"] is True


def test_qa_empty_document_and_question_raise() -> None:
    with pytest.raises(ValueError):
        asyncio.run(answerNoticeQuestion("", "What is the deadline?"))
    with pytest.raises(ValueError):
        asyncio.run(answerNoticeQuestion(SAMPLE_NOTICE, "   "))


def test_qa_long_document_truncated_with_caveat() -> None:
    long_doc = "A" * (MAX_QA_DOCUMENT_CHARS + 500)
    payload = {
        "answer": "The supplied notice does not specify this.",
        "language": "en",
        "cannot_answer": True,
        "source_pages": [],
        "source_sections": [],
        "supporting_excerpt": "",
        "confidence": "low",
        "caveats": [],
    }
    res = asyncio.run(
        answerNoticeQuestion(long_doc, "What is the deadline?", client=_mock_client(payload))
    )
    assert any("truncated" in c.lower() for c in res["caveats"])


def test_qa_gemini_api_failure_raises() -> None:
    client = MagicMock()
    client.models.generate_content.side_effect = genai_errors.APIError(
        code=500,
        response_json={"error": {"message": "Internal error"}},
    )
    with pytest.raises(GeminiServiceError):
        asyncio.run(answerNoticeQuestion(SAMPLE_NOTICE, "What is the deadline?", client=client))
