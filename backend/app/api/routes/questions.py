"""Notice-grounded Q&A endpoint."""

from fastapi import APIRouter, Depends, HTTPException, status

from app.repositories.database import WardWiseRepository, get_repository
from app.schemas.question import NoticeAskRequest, NoticeAskResponse
from app.services.ai_client import (
    AIServiceExecutionError,
    AIServiceUnavailableError,
    GeminiServiceBridge,
    get_ai_bridge,
)

router = APIRouter(prefix="/notices", tags=["questions"])


@router.post(
    "/{notice_id}/ask",
    response_model=NoticeAskResponse,
    summary="Ask a question grounded in a specific published notice",
)
async def ask_notice_question_endpoint(
    notice_id: str,
    payload: NoticeAskRequest,
    repo: WardWiseRepository = Depends(get_repository),
    ai: GeminiServiceBridge = Depends(get_ai_bridge),
) -> NoticeAskResponse:
    """Retrieve the selected notice's extracted text and call Member 2's answerNoticeQuestion()."""
    notice = repo.get_notice(notice_id)
    if not notice:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Notice '{notice_id}' not found.",
        )

    document = repo.get_document(notice.documentId)
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Source document '{notice.documentId}' for notice '{notice_id}' was not found.",
        )

    try:
        answer, cannot_answer, evidence = await ai.answer_notice_question(
            document["fullText"], payload.question.strip()
        )
    except AIServiceUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except AIServiceExecutionError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

    repo.save_notice_question(
        notice_id=notice_id,
        question=payload.question.strip(),
        answer=answer,
        cannot_answer=cannot_answer,
        evidence=evidence,
    )

    return NoticeAskResponse(
        noticeId=notice_id,
        question=payload.question.strip(),
        answer=answer,
        cannotAnswer=cannot_answer,
        evidence=evidence,
    )
