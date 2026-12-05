"""Schemas for notice analysis, publishing, and document metadata."""

from typing import Any, List, Optional

from pydantic import BaseModel, Field, model_validator


class SourcePage(BaseModel):
    """Extracted text for a single PDF or notice page."""

    page: int = Field(..., ge=1)
    text: str


class NoticeFileExtraction(BaseModel):
    """Normalized file extraction result from extractNoticeFromFile."""

    extractedText: str
    pageCount: int = Field(..., ge=1)
    pages: List[SourcePage] = Field(default_factory=list)
    extractionMethod: str = "pypdf"
    detectedLanguages: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)


class NoticeExtraction(BaseModel):
    """Structured notice extraction matching WardWise shared contract."""

    noticeType: str = "other"
    title: Optional[str] = None
    issuingAuthority: Optional[str] = None
    publishedDate: Optional[str] = None
    deadline: Optional[str] = None
    projectName: Optional[str] = None
    location: Optional[str] = None
    budgetText: Optional[str] = None
    tenderReference: Optional[str] = None
    summaryEn: str = ""
    summaryNe: str = ""
    keyPoints: List[str] = Field(default_factory=list)
    missingFields: List[str] = Field(default_factory=list)
    uncertainties: List[str] = Field(default_factory=list)
    sourcePages: List[int] = Field(default_factory=list)


class NoticeAnalyzeResponse(BaseModel):
    """Draft response returned by POST /api/notices/analyze (not published)."""

    draftId: str
    documentId: str
    fileName: str
    mimeType: str = "application/pdf"
    pageCount: int
    sourceUrl: Optional[str] = None
    language: str = "en"
    status: str = "draft_for_review"
    extractionMethod: Optional[str] = None
    detectedLanguages: List[str] = Field(default_factory=list)
    extractionWarnings: List[str] = Field(default_factory=list)
    pages: List[SourcePage] = Field(default_factory=list)
    extraction: NoticeExtraction


class NoticePublishRequest(BaseModel):
    """
    Admin-reviewed notice payload submitted to POST /api/notices/publish.

    Accepts both Member 1's nested format ({ draftId, sourceUrl, fileName, extraction })
    and flat fields ({ documentId, noticeType, title, summaryEn, ... }).
    """

    documentId: str = Field(..., min_length=1)
    noticeType: str = Field(..., min_length=1)
    title: str = Field(..., min_length=1, max_length=300)
    issuingAuthority: Optional[str] = None
    publishedDate: Optional[str] = None
    deadline: Optional[str] = None
    projectName: Optional[str] = None
    location: Optional[str] = None
    budgetText: Optional[str] = None
    tenderReference: Optional[str] = None
    summaryEn: str = Field(..., min_length=1)
    summaryNe: str = ""
    keyPoints: List[str] = Field(default_factory=list)
    missingFields: List[str] = Field(default_factory=list)
    uncertainties: List[str] = Field(default_factory=list)
    sourcePages: List[int] = Field(default_factory=list)
    sourceUrl: Optional[str] = None
    fileName: Optional[str] = None
    reviewNotes: Optional[str] = None

    @model_validator(mode="before")
    @classmethod
    def _normalize_nested_extraction(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        normalized = dict(data)
        if "documentId" not in normalized and "draftId" in normalized:
            normalized["documentId"] = normalized["draftId"]
        extraction = normalized.get("extraction")
        if isinstance(extraction, dict):
            for key, value in extraction.items():
                normalized.setdefault(key, value)
        if not str(normalized.get("title") or "").strip() and str(normalized.get("projectName") or "").strip():
            normalized["title"] = str(normalized["projectName"]).strip()
        if not str(normalized.get("noticeType") or "").strip():
            normalized["noticeType"] = "other"
        if not str(normalized.get("summaryEn") or "").strip() and str(normalized.get("summaryNe") or "").strip():
            normalized["summaryEn"] = str(normalized["summaryNe"]).strip()
        return normalized


class NoticeRecord(BaseModel):
    """Persisted notice record."""

    id: str
    documentId: str
    fileName: str
    pageCount: int
    sourceUrl: Optional[str] = None
    noticeType: str
    title: str
    issuingAuthority: Optional[str] = None
    publishedDate: Optional[str] = None
    deadline: Optional[str] = None
    projectName: Optional[str] = None
    location: Optional[str] = None
    budgetText: Optional[str] = None
    tenderReference: Optional[str] = None
    summaryEn: str
    summaryNe: str = ""
    keyPoints: List[str] = Field(default_factory=list)
    missingFields: List[str] = Field(default_factory=list)
    uncertainties: List[str] = Field(default_factory=list)
    sourcePages: List[int] = Field(default_factory=list)
    reviewNotes: Optional[str] = None
    publishedByRole: str = "demo_admin"
    isVerifiedGovernment: bool = False
    isAiSummary: bool = True
    publishedAt: str


class NoticePublishResponse(BaseModel):
    """Response returned by POST /api/notices/publish."""

    item: NoticeRecord
    notice: NoticeRecord
    feedPostId: str
    status: str = "published"
