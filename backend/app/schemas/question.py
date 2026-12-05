"""Schemas for notice-grounded Q&A."""

from typing import List, Optional

from pydantic import BaseModel, Field


class NoticeAskRequest(BaseModel):
    """Request body for POST /api/notices/{id}/ask."""

    question: str = Field(..., min_length=2, max_length=1000)


class NoticeEvidence(BaseModel):
    """Page-level source quote supporting an answer."""

    page: Optional[int] = None
    section: Optional[str] = None
    quote: str


class NoticeAskResponse(BaseModel):
    """Response returned by POST /api/notices/{id}/ask."""

    noticeId: str
    question: str
    answer: str
    cannotAnswer: bool = False
    evidence: List[NoticeEvidence] = Field(default_factory=list)
