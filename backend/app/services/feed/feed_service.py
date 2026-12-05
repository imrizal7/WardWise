"""Service layer for retrieving and filtering unified community feed posts."""

from typing import Optional

from app.repositories.database import WardWiseRepository
from app.schemas.feed import FeedPostType, FeedResponse


class FeedService:
    """Coordinates feed retrieval across notices and citizen issue reports."""

    def __init__(self, repo: WardWiseRepository) -> None:
        self.repo = repo

    def get_feed(
        self,
        post_type: Optional[FeedPostType] = None,
        ward: Optional[str] = None,
        limit: int = 50,
    ) -> FeedResponse:
        items = self.repo.list_feed_posts(post_type=post_type, ward=ward, limit=limit)
        return FeedResponse(
            items=items,
            total=len(items),
            postTypeFilter=post_type,
            wardFilter=ward.strip() if ward and ward.strip() else None,
        )
