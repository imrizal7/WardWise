"""Schemas for unified community feed."""

from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class FeedPostType(str, Enum):
    OFFICIAL_SOURCE_NOTICE = "official_source_notice"
    CITIZEN_ISSUE_REPORT = "citizen_issue_report"


class FeedFilter(str, Enum):
    ALL = "all"
    NOTICES = "notices"
    CITIZEN_REPORTS = "citizen_reports"


class FeedPost(BaseModel):
    """Unified feed item representing either a published notice or a citizen issue report."""

    id: str
    postType: FeedPostType
    referenceId: str
    title: str
    summary: str
    summaryNe: Optional[str] = None
    category: Optional[str] = None
    issuingAuthority: Optional[str] = None
    sourceUrl: Optional[str] = None
    location: Optional[str] = None
    status: str
    isAiSummary: bool = False
    isVerifiedGovernment: bool = False
    createdAt: str
    metadata: Dict[str, Any] = Field(default_factory=dict)


class FeedResponse(BaseModel):
    """Response returned by GET /api/feed."""

    items: List[FeedPost] = Field(default_factory=list)
    total: int = 0
    postTypeFilter: Optional[FeedPostType] = None
    filter: str = "all"
    wardFilter: Optional[str] = None
