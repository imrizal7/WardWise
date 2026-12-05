"""Unified community feed endpoint."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.repositories.database import WardWiseRepository, get_repository
from app.schemas.feed import FeedFilter, FeedPostType, FeedResponse
from app.services.feed.feed_service import FeedService

router = APIRouter(prefix="/feed", tags=["feed"])

_TYPE_PARAM_MAP: dict[str, Optional[FeedPostType]] = {
    "all": None,
    "notices": FeedPostType.OFFICIAL_SOURCE_NOTICE,
    "notice": FeedPostType.OFFICIAL_SOURCE_NOTICE,
    "official_source_notice": FeedPostType.OFFICIAL_SOURCE_NOTICE,
    "citizen_reports": FeedPostType.CITIZEN_ISSUE_REPORT,
    "citizen_report": FeedPostType.CITIZEN_ISSUE_REPORT,
    "issues": FeedPostType.CITIZEN_ISSUE_REPORT,
    "issue": FeedPostType.CITIZEN_ISSUE_REPORT,
    "citizen_issue_report": FeedPostType.CITIZEN_ISSUE_REPORT,
}


@router.get(
    "",
    response_model=FeedResponse,
    summary="Retrieve published notices and citizen issue reports",
)
def get_feed_endpoint(
    type: Optional[str] = Query(default=None),
    ward: Optional[str] = Query(default=None),
    filter: Optional[FeedFilter] = Query(default=None),
    postType: Optional[FeedPostType] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    repo: WardWiseRepository = Depends(get_repository),
) -> FeedResponse:
    """
    Return feed posts ordered newest-first.

    Supports Member 1's `type` and `ward` query parameters as well as
    backward-compatible `filter` and `postType` parameters.
    Precedence for type filtering: `type` > `filter` > `postType`.
    """
    resolved_post_type = postType
    resolved_filter = "all"

    if type is not None and type.strip():
        key = type.strip().lower()
        if key not in _TYPE_PARAM_MAP:
            allowed = ", ".join(sorted(_TYPE_PARAM_MAP.keys()))
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Invalid feed type '{type}'. Allowed values: {allowed}.",
            )
        resolved_post_type = _TYPE_PARAM_MAP[key]
        if resolved_post_type == FeedPostType.OFFICIAL_SOURCE_NOTICE:
            resolved_filter = FeedFilter.NOTICES.value
        elif resolved_post_type == FeedPostType.CITIZEN_ISSUE_REPORT:
            resolved_filter = FeedFilter.CITIZEN_REPORTS.value
        else:
            resolved_filter = FeedFilter.ALL.value
    elif filter is not None:
        resolved_filter = filter.value
        if filter == FeedFilter.NOTICES:
            resolved_post_type = FeedPostType.OFFICIAL_SOURCE_NOTICE
        elif filter == FeedFilter.CITIZEN_REPORTS:
            resolved_post_type = FeedPostType.CITIZEN_ISSUE_REPORT
        else:
            resolved_post_type = None
    elif postType == FeedPostType.OFFICIAL_SOURCE_NOTICE:
        resolved_filter = FeedFilter.NOTICES.value
    elif postType == FeedPostType.CITIZEN_ISSUE_REPORT:
        resolved_filter = FeedFilter.CITIZEN_REPORTS.value

    service = FeedService(repo)
    response = service.get_feed(post_type=resolved_post_type, ward=ward, limit=limit)
    response.filter = resolved_filter
    return response
