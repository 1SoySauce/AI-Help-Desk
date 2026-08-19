import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.dependencies import AdministratorUser
from app.core.config import AIMode, Settings, get_settings
from app.db.session import get_db
from app.models.enums import AIReviewRating, EscalationReason
from app.models.ticket import AIResponse, AIResponseReview
from app.schemas.ai import AIReviewRead, AIReviewUpsert, AIStatusRead

router = APIRouter(prefix="/admin/ai")


@router.get("/status", response_model=AIStatusRead)
def get_ai_status(
    administrator: AdministratorUser,
    settings: Annotated[Settings, Depends(get_settings)],
) -> AIStatusRead:
    del administrator
    key = settings.openai_api_key
    key_configured = bool(key and key.get_secret_value().strip())
    return AIStatusRead(
        mode=settings.ai_mode,
        model=(
            settings.openai_model
            if settings.ai_mode == AIMode.OPENAI
            else "deterministic-tier-1"
        ),
        key_configured=key_configured,
        provider_status=(
            "configured_not_probed"
            if settings.ai_mode == AIMode.OPENAI
            else "offline_mock_ready"
        ),
    )


@router.put("/responses/{response_id}/review", response_model=AIReviewRead)
def review_ai_response(
    response_id: uuid.UUID,
    payload: AIReviewUpsert,
    administrator: AdministratorUser,
    db: Annotated[Session, Depends(get_db)],
) -> AIResponseReview:
    response = db.get(AIResponse, response_id)
    if response is None:
        raise HTTPException(status_code=404, detail="AI response not found")
    if response.review is None:
        review = AIResponseReview(
            response_id=response.id,
            reviewer_id=administrator.id,
            rating=payload.rating,
            internal_note=payload.internal_note,
        )
        db.add(review)
    else:
        review = response.review
        review.reviewer_id = administrator.id
        review.rating = payload.rating
        review.internal_note = payload.internal_note

    if payload.rating == AIReviewRating.UNSAFE:
        response.ticket.is_escalated = True
        response.ticket.human_assistance_required = True
        response.ticket.escalation_reason = EscalationReason.ADMINISTRATOR_DECISION
    db.commit()
    db.refresh(review)
    return review
