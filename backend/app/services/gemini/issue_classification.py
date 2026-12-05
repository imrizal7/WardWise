"""Citizen issue classification service using Gemini structured output."""

from __future__ import annotations

import asyncio
from typing import Any, Literal

from google import genai
from google.genai import types as genai_types
from pydantic import BaseModel, Field

from .gemini_service import generate_structured_content
from .prompts import (
    ISSUE_CLASSIFICATION_SYSTEM_INSTRUCTION,
    build_issue_classification_prompt,
)

IssueCategory = Literal[
    "pothole",
    "drainage",
    "waste",
    "streetlight",
    "footpath",
    "water_supply",
    "other",
]


class IssueClassificationResult(BaseModel):
    """Structured issue classification result matching the WardWise README data contract."""

    category: IssueCategory
    summary: str
    missingDetails: list[str] = Field(default_factory=list)
    confidence: Literal["low", "medium", "high"]
    caveats: list[str] = Field(default_factory=list)


def classify_issue(
    description: str,
    image_bytes: bytes | None = None,
    mime_type: str | None = None,
    *,
    client: genai.Client | None = None,
    model: str | None = None,
) -> dict:
    """Classify a citizen-reported local issue from description and optional image.

    Args:
        description: Citizen's text description of the local issue.
        image_bytes: Optional raw bytes of an attached photo.
        mime_type: MIME type of image_bytes (e.g., 'image/jpeg', 'image/png').
        client: Optional pre-configured Gemini client (useful for testing).
        model: Optional Gemini model ID override.

    Returns:
        Dictionary conforming to IssueClassificationResult.
    """
    if not description or not description.strip():
        raise ValueError("description must not be empty.")

    if image_bytes is not None and not mime_type:
        raise ValueError("mime_type is required when image_bytes is provided.")

    prompt = build_issue_classification_prompt(description=description)
    contents: Any
    if image_bytes is not None:
        image_part = genai_types.Part.from_bytes(
            data=image_bytes,
            mime_type=mime_type,
        )
        contents = [prompt, image_part]
    else:
        contents = prompt

    result = generate_structured_content(
        contents=contents,
        schema=IssueClassificationResult,
        system_instruction=ISSUE_CLASSIFICATION_SYSTEM_INSTRUCTION,
        client=client,
        model=model,
    )
    return result.model_dump()


async def classifyIssue(
    description: str,
    image: bytes | None = None,
    mime_type: str | None = None,
    *,
    client: genai.Client | None = None,
    model: str | None = None,
) -> dict:
    """Async wrapper for classify_issue."""
    resolved_mime = mime_type or ("image/jpeg" if image is not None else None)
    return await asyncio.to_thread(
        classify_issue,
        description,
        image,
        resolved_mime,
        client=client,
        model=model,
    )
