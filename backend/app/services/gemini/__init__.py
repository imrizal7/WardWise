"""WardWise Gemini AI service layer."""

from .gemini_service import (
    GeminiConfigurationError,
    GeminiRateLimitError,
    GeminiResponseError,
    GeminiServiceError,
    create_gemini_client,
)
from .issue_classification import IssueClassificationResult, classifyIssue, classify_issue
from .notice_analysis import (
    NoticeAnalysisResult,
    PDFProcessingError,
    analyzeNotice,
    analyze_notice,
    extract_text_from_pdf,
)
from .notice_qa import (
    NoticeEvidence,
    NoticeQAResult,
    answerNoticeQuestion,
    answer_notice_question,
)

__all__ = [
    "GeminiConfigurationError",
    "GeminiRateLimitError",
    "GeminiResponseError",
    "GeminiServiceError",
    "IssueClassificationResult",
    "NoticeAnalysisResult",
    "NoticeEvidence",
    "NoticeQAResult",
    "PDFProcessingError",
    "analyzeNotice",
    "analyze_notice",
    "answerNoticeQuestion",
    "answer_notice_question",
    "classifyIssue",
    "classify_issue",
    "create_gemini_client",
    "extract_text_from_pdf",
]
