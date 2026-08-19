import uuid
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.dependencies import CurrentUser
from app.core.config import AIMode, Settings, get_settings
from app.db.session import get_db
from app.models.enums import (
    AIFailureCategory,
    AIGenerationStatus,
    EscalationReason,
    TicketStatus,
)
from app.models.ticket import (
    AIGenerationAudit,
    AIResponse,
    AIResponseSource,
    Ticket,
    TicketComment,
)
from app.repositories.tickets import get_ticket, list_tickets
from app.schemas.ticket import (
    AIResponseRead,
    CommentCreate,
    CommentRead,
    TicketCreate,
    TicketDetail,
    TicketEmployeeUpdate,
    TicketRead,
)
from app.services.ai import (
    AIService,
    AIServiceError,
    get_ai_service,
    sanitize_ticket_text,
)
from app.services.escalation import (
    EscalationService,
    get_escalation_service,
)
from app.services.knowledge import (
    KnowledgeRetrievalService,
    get_knowledge_retrieval_service,
)

router = APIRouter(prefix="/tickets")


def _get_owned_ticket_or_404(
    db: Session, ticket_id: uuid.UUID, creator_id: uuid.UUID
) -> Ticket:
    ticket = get_ticket(db, ticket_id)
    if ticket is None or ticket.creator_id != creator_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ticket not found",
        )
    return ticket


@router.post("", response_model=TicketDetail, status_code=status.HTTP_201_CREATED)
def create_ticket(
    payload: TicketCreate,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> Ticket:
    ticket = Ticket(
        title=payload.title,
        description=payload.description,
        priority=payload.priority,
        category=payload.category,
        creator_id=current_user.id,
    )
    db.add(ticket)
    db.commit()
    return get_ticket(db, ticket.id) or ticket


@router.get("", response_model=list[TicketRead])
def get_my_tickets(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> list[Ticket]:
    return list_tickets(db, creator_id=current_user.id)


@router.get("/{ticket_id}", response_model=TicketDetail)
def get_my_ticket(
    ticket_id: uuid.UUID,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> Ticket:
    return _get_owned_ticket_or_404(db, ticket_id, current_user.id)


@router.patch("/{ticket_id}", response_model=TicketDetail)
def update_my_ticket(
    ticket_id: uuid.UUID,
    payload: TicketEmployeeUpdate,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> Ticket:
    ticket = _get_owned_ticket_or_404(db, ticket_id, current_user.id)
    if ticket.status != TicketStatus.OPEN:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only open tickets can be edited by their creator",
        )

    changes = payload.model_dump(exclude_unset=True, exclude_none=True)
    if not changes:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="At least one ticket field must be provided",
        )
    for field, value in changes.items():
        setattr(ticket, field, value)
    db.commit()
    return get_ticket(db, ticket.id) or ticket


@router.post(
    "/{ticket_id}/comments",
    response_model=CommentRead,
    status_code=status.HTTP_201_CREATED,
)
def add_ticket_comment(
    ticket_id: uuid.UUID,
    payload: CommentCreate,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> TicketComment:
    ticket = _get_owned_ticket_or_404(db, ticket_id, current_user.id)
    if ticket.status == TicketStatus.CLOSED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Closed tickets cannot receive new comments",
        )

    comment = TicketComment(
        ticket_id=ticket.id,
        author_id=current_user.id,
        body=payload.body,
    )
    ticket.updated_at = datetime.now(UTC)
    db.add(comment)
    db.commit()
    db.refresh(comment)
    return comment


@router.post("/{ticket_id}/ai-response", response_model=AIResponseRead, status_code=201)
def generate_ai_response(
    ticket_id: uuid.UUID,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    ai_service: Annotated[AIService, Depends(get_ai_service)],
    retrieval_service: Annotated[
        KnowledgeRetrievalService, Depends(get_knowledge_retrieval_service)
    ],
    escalation_service: Annotated[EscalationService, Depends(get_escalation_service)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> AIResponse:
    ticket = _get_owned_ticket_or_404(db, ticket_id, current_user.id)
    if ticket.status == TicketStatus.CLOSED:
        raise HTTPException(
            status_code=409, detail="Closed tickets cannot request AI assistance"
        )

    requested_at = datetime.now(UTC)
    recent_user_attempts = (
        db.scalar(
            select(func.count(AIGenerationAudit.id))
            .join(Ticket, AIGenerationAudit.ticket_id == Ticket.id)
            .where(
                Ticket.creator_id == current_user.id,
                AIGenerationAudit.requested_at >= requested_at - timedelta(days=1),
            )
        )
        or 0
    )
    active_user_attempts = (
        db.scalar(
            select(func.count(Ticket.id)).where(
                Ticket.creator_id == current_user.id,
                Ticket.ai_generation_in_progress.is_(True),
            )
        )
        or 0
    )
    if (
        recent_user_attempts + active_user_attempts
        >= settings.ai_max_requests_per_user_per_day
    ):
        ticket.human_assistance_required = True
        if not ticket.is_escalated:
            ticket.escalation_reason = EscalationReason.REPEATED_AI_ATTEMPTS
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="The daily AI assistance limit has been reached; human assistance is required",
        )
    stale_before = requested_at.timestamp() - max(
        120, int(settings.ai_request_timeout_seconds * 2)
    )
    stale_datetime = datetime.fromtimestamp(stale_before, UTC)
    cooldown_before = datetime.fromtimestamp(
        requested_at.timestamp() - settings.ai_request_cooldown_seconds, UTC
    )
    reservation = db.execute(
        update(Ticket)
        .where(
            Ticket.id == ticket.id,
            Ticket.creator_id == current_user.id,
            Ticket.status != TicketStatus.CLOSED,
            Ticket.ai_attempt_count < settings.ai_max_attempts_per_ticket,
            or_(
                Ticket.ai_generation_in_progress.is_(False),
                Ticket.ai_generation_started_at < stale_datetime,
            ),
            or_(
                Ticket.ai_last_attempt_at.is_(None),
                Ticket.ai_last_attempt_at <= cooldown_before,
            ),
        )
        .values(
            ai_generation_in_progress=True,
            ai_generation_started_at=requested_at,
            ai_last_attempt_at=requested_at,
            ai_attempt_count=Ticket.ai_attempt_count + 1,
            updated_at=requested_at,
        )
        .execution_options(synchronize_session=False)
    )
    if reservation.rowcount != 1:
        db.rollback()
        blocked_ticket = _get_owned_ticket_or_404(db, ticket_id, current_user.id)
        if blocked_ticket.status == TicketStatus.CLOSED:
            raise HTTPException(
                status_code=409, detail="Closed tickets cannot request AI assistance"
            )
        if blocked_ticket.ai_generation_in_progress:
            raise HTTPException(
                status_code=409,
                detail="AI assistance is already being generated for this ticket",
            )
        if blocked_ticket.ai_attempt_count >= settings.ai_max_attempts_per_ticket:
            blocked_ticket.human_assistance_required = True
            if not blocked_ticket.is_escalated:
                blocked_ticket.escalation_reason = EscalationReason.REPEATED_AI_ATTEMPTS
            db.commit()
            raise HTTPException(
                status_code=409,
                detail="The AI attempt limit has been reached; human assistance is required",
            )
        raise HTTPException(
            status_code=429,
            detail="Please wait before requesting AI assistance again for this ticket",
        )
    db.commit()
    db.expire_all()
    ticket = _get_owned_ticket_or_404(db, ticket_id, current_user.id)
    safe_title, safe_description, input_redacted = sanitize_ticket_text(
        ticket.title, ticket.description
    )
    knowledge_articles = retrieval_service.retrieve(db, safe_title, safe_description)

    try:
        if knowledge_articles:
            result = ai_service.generate_ticket_response(
                safe_title, safe_description, knowledge_articles
            )
        else:
            result = ai_service.generate_ticket_response(safe_title, safe_description)
    except AIServiceError as exc:
        completed_at = datetime.now(UTC)
        decision = escalation_service.decide(
            title=safe_title,
            description=safe_description,
            confidence=None,
            model_recommends=True,
            attempt_count=ticket.ai_attempt_count,
            max_attempts=settings.ai_max_attempts_per_ticket,
            administrator_escalated=ticket.is_escalated,
            provider_failed=True,
        )
        ticket.human_assistance_required = True
        ticket.escalation_reason = decision.reason
        ticket.ai_generation_in_progress = False
        ticket.ai_generation_started_at = None
        ticket.updated_at = completed_at
        db.add(
            AIGenerationAudit(
                ticket_id=ticket.id,
                provider=settings.ai_mode.value,
                model=(
                    settings.openai_model
                    if settings.ai_mode == AIMode.OPENAI
                    else "deterministic-tier-1"
                ),
                mode=settings.ai_mode.value,
                requested_at=requested_at,
                completed_at=completed_at,
                duration_ms=max(
                    0, int((completed_at - requested_at).total_seconds() * 1000)
                ),
                status=AIGenerationStatus.FAILURE,
                failure_category=exc.category,
                confidence=None,
                escalation_recommended=True,
                knowledge_article_ids=[
                    str(article.article_id) for article in knowledge_articles
                ],
                redaction_occurred=input_redacted,
            )
        )
        db.commit()
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    missing_company_knowledge = not knowledge_articles and result.category.lower() in {
        "access_request",
        "company_policy",
        "internal_procedure",
    }
    decision = escalation_service.decide(
        title=safe_title,
        description=safe_description,
        confidence=result.confidence,
        model_recommends=result.requires_human_assistance,
        attempt_count=ticket.ai_attempt_count,
        max_attempts=settings.ai_max_attempts_per_ticket,
        administrator_escalated=ticket.is_escalated,
        missing_company_knowledge=missing_company_knowledge,
    )
    response_mode = (
        result.provider
        if result.provider in {AIMode.MOCK.value, AIMode.OPENAI.value}
        else settings.ai_mode.value
    )
    ai_response = AIResponse(
        ticket_id=ticket.id,
        response_text=result.response_text,
        provider=result.provider,
        model=result.model,
        mode=response_mode,
        confidence=result.confidence,
        category=result.category,
        suggested_next_action=result.suggested_next_action,
        requires_human_assistance=decision.required,
        escalation_reason=decision.reason,
    )
    ticket.ai_assistance_provided = True
    ticket.human_assistance_required = (
        ticket.human_assistance_required or decision.required
    )
    if ticket.is_escalated:
        ticket.escalation_reason = EscalationReason.ADMINISTRATOR_DECISION
    elif decision.reason is not None:
        ticket.escalation_reason = decision.reason
    ticket.ai_generation_in_progress = False
    ticket.ai_generation_started_at = None
    completed_at = datetime.now(UTC)
    ticket.updated_at = completed_at
    db.add(ai_response)
    try:
        db.flush()
        for article in knowledge_articles:
            db.add(
                AIResponseSource(
                    response_id=ai_response.id,
                    article_id=article.article_id,
                )
            )
        db.add(
            AIGenerationAudit(
                ticket_id=ticket.id,
                response_id=ai_response.id,
                provider=result.provider,
                model=result.model,
                mode=response_mode,
                requested_at=requested_at,
                completed_at=completed_at,
                duration_ms=max(
                    0, int((completed_at - requested_at).total_seconds() * 1000)
                ),
                status=AIGenerationStatus.SUCCESS,
                failure_category=None,
                confidence=result.confidence,
                escalation_recommended=decision.required,
                knowledge_article_ids=[
                    str(article.article_id) for article in knowledge_articles
                ],
                redaction_occurred=input_redacted or result.redaction_occurred,
            )
        )
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        recovery_ticket = db.get(Ticket, ticket.id)
        if recovery_ticket is not None:
            failed_at = datetime.now(UTC)
            recovery_ticket.ai_generation_in_progress = False
            recovery_ticket.ai_generation_started_at = None
            recovery_ticket.human_assistance_required = True
            if not recovery_ticket.is_escalated:
                recovery_ticket.escalation_reason = EscalationReason.PROVIDER_FAILURE
            db.add(
                AIGenerationAudit(
                    ticket_id=recovery_ticket.id,
                    provider=result.provider,
                    model=result.model,
                    mode=response_mode,
                    requested_at=requested_at,
                    completed_at=failed_at,
                    duration_ms=max(
                        0, int((failed_at - requested_at).total_seconds() * 1000)
                    ),
                    status=AIGenerationStatus.FAILURE,
                    failure_category=AIFailureCategory.PERSISTENCE,
                    confidence=result.confidence,
                    escalation_recommended=True,
                    knowledge_article_ids=[
                        str(article.article_id) for article in knowledge_articles
                    ],
                    redaction_occurred=input_redacted or result.redaction_occurred,
                )
            )
            db.commit()
        raise HTTPException(
            status_code=503,
            detail="AI assistance could not be saved; human help desk review is required",
        ) from exc
    db.refresh(ai_response)
    return ai_response
