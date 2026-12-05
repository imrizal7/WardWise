"""Live Gemini API smoke test for WardWise AI services.

Usage:
    python scripts/live_gemini_smoke_test.py
    python scripts/live_gemini_smoke_test.py --image path/to/issue.jpg
"""

from __future__ import annotations

import argparse
import asyncio
import json
import mimetypes
import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app.services.gemini import (
    analyzeNotice,
    answerNoticeQuestion,
    classifyIssue,
)

SAMPLE_NOTICE = """
[Page 1]
Kathmandu Metropolitan City - Ward 5 Office
Public Tender Notice (Ref: KMC-W5-2082-09)
Published Date: 2082-11-01
Project Name: Ward 5 Roadside Drainage & Blacktop Improvement
Location: Ward 5, Handigaun
Estimated Cost: NPR 25,00,000
Submission Deadline: 2082-11-15 at 12:00 PM
""".strip()


def load_dotenv_file(env_path: Path) -> None:
    """Load key=value pairs from .env into os.environ without printing secrets."""
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


async def run_test_1_notice_analysis() -> bool:
    print("\n=== TEST 1: Notice Analysis ===")
    try:
        result = await analyzeNotice(SAMPLE_NOTICE, language="both")
        print("SUCCESS:")
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return True
    except Exception as exc:
        print(f"FAILED: {type(exc).__name__}: {exc}")
        return False


async def run_test_2_notice_qa() -> bool:
    print("\n=== TEST 2: Notice Question Answering ===")
    try:
        q1 = "What is the submission deadline?"
        r1 = await answerNoticeQuestion(SAMPLE_NOTICE, q1)
        print(f"Q1: {q1}")
        print(json.dumps(r1, indent=2, ensure_ascii=False))

        q2 = "What is the name of the contractor who won the project?"
        r2 = await answerNoticeQuestion(SAMPLE_NOTICE, q2)
        print(f"\nQ2: {q2}")
        print(json.dumps(r2, indent=2, ensure_ascii=False))

        if not r2.get("cannot_answer"):
            print("WARNING: Expected cannot_answer=true for missing contractor info.")
        return True
    except Exception as exc:
        print(f"FAILED: {type(exc).__name__}: {exc}")
        return False


async def run_test_3_issue_classification() -> bool:
    print("\n=== TEST 3: Issue Classification (Description Only) ===")
    try:
        desc = "Water is overflowing from a blocked roadside drain near the school."
        result = await classifyIssue(desc)
        print("SUCCESS:")
        print(f"Category: {result.get('category')}")
        print(f"Summary: {result.get('summary')}")
        print(f"Observations: {result.get('observations')}")
        print(f"English Draft: {result.get('complaint_draft_en')}")
        print(f"Nepali Draft: {result.get('complaint_draft_ne')}")
        print(f"Confidence: {result.get('confidence')}")
        print(f"Caveats: {result.get('caveats')}")
        return True
    except Exception as exc:
        print(f"FAILED: {type(exc).__name__}: {exc}")
        return False


async def run_test_4_optional_image(image_path: str | None) -> bool | None:
    print("\n=== TEST 4: Optional Image Classification ===")
    if not image_path:
        print("SKIPPED: No --image provided.")
        return None
    try:
        path = Path(image_path)
        image_bytes = path.read_bytes()
        mime_type, _ = mimetypes.guess_type(str(path))
        mime_type = mime_type or "image/jpeg"
        result = await classifyIssue(
            "Please check this local civic issue.",
            image=image_bytes,
            mime_type=mime_type,
        )
        print("SUCCESS:")
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return True
    except Exception as exc:
        print(f"FAILED: {type(exc).__name__}: {exc}")
        return False


async def main() -> int:
    parser = argparse.ArgumentParser(description="Live Gemini API smoke test for WardWise.")
    parser.add_argument("--image", help="Optional path to a local test image.", default=None)
    args = parser.parse_args()

    load_dotenv_file(REPO_ROOT / ".env")
    if not os.getenv("GEMINI_API_KEY"):
        print("ERROR: GEMINI_API_KEY is not set in .env or environment.")
        return 1

    results = {
        "TEST 1 (analyzeNotice)": await run_test_1_notice_analysis(),
        "TEST 2 (answerNoticeQuestion)": await run_test_2_notice_qa(),
        "TEST 3 (classifyIssue text)": await run_test_3_issue_classification(),
        "TEST 4 (classifyIssue image)": await run_test_4_optional_image(args.image),
    }

    print("\n=== FINAL SUMMARY ===")
    failed = 0
    for name, status in results.items():
        label = "SKIPPED" if status is None else ("PASSED" if status else "FAILED")
        if status is False:
            failed += 1
        print(f"- {name}: {label}")

    return 1 if failed > 0 else 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
