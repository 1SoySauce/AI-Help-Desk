import logging
import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.dependencies import AdministratorUser
from app.db.session import get_db
from app.models.enums import EscalationReason, TicketStatus
from app.models.ticket import Ticket, TicketComment
from app.repositories.tickets import get_ticket, list_tickets
from app.schemas.ticket import (
    AdminTicketDetail,
    AdminTicketRead,
    CommentCreate,
    CommentRead,
    TicketAdminUpdate,
    TicketDeletionResult,
)

router = APIRouter(prefix="/admin/tickets")
logger = logging.getLogger(__name__)


def _get_ticket_or_404(db: Session, ticket_id: uuid.UUID) -> Ticket:
    ticket = get_ticket(db, ticket_id)
    if ticket is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ticket not found",
        )
    return ticket


@router.get("", response_model=list[AdminTicketRead])
def get_all_tickets(
    administrator: AdministratorUser,
    db: Annotated[Session, Depends(get_db)],
) -> list[Ticket]:
    del administrator
    return list_tickets(db)


@router.get("/{ticket_id}", response_model=AdminTicketDetail)
def get_any_ticket(
    ticket_id: uuid.UUID,
    administrator: AdministratorUser,
    db: Annotated[Session, Depends(get_db)],
) -> Ticket:
    del administrator
    return _get_ticket_or_404(db, ticket_id)


@router.delete("/{ticket_id}", response_model=TicketDeletionResult)
def delete_ticket_permanently(
    ticket_id: uuid.UUID,
    administrator: AdministratorUser,
    db: Annotated[Session, Depends(get_db)],
) -> TicketDeletionResult:
    """Permanently delete one ticket and its ticket-owned records."""
    del administrator
    ticket = _get_ticket_or_404(db, ticket_id)
    try:
        db.delete(ticket)
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("Administrator ticket deletion failed ticket_id=%s", ticket_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Ticket could not be deleted",
        ) from exc
    return TicketDeletionResult(
        message="Ticket permanently deleted", ticket_id=ticket_id
    )


@router.patch("/{ticket_id}", response_model=AdminTicketDetail)
def update_ticket_workflow(
    ticket_id: uuid.UUID,
    payload: TicketAdminUpdate,
    administrator: AdministratorUser,
    db: Annotated[Session, Depends(get_db)],
) -> Ticket:
    del administrator
    ticket = _get_ticket_or_404(db, ticket_id)
    changes = payload.model_dump(exclude_unset=True, exclude_none=True)
    if not changes:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="At least one ticket field must be provided",
        )
    for field, value in changes.items():
        setattr(ticket, field, value)
    if ticket.is_escalated:
        ticket.human_assistance_required = True
        ticket.escalation_reason = EscalationReason.ADMINISTRATOR_DECISION
    db.commit()
    return get_ticket(db, ticket.id) or ticket


@router.post("/{ticket_id}/close", response_model=AdminTicketDetail)
def close_ticket(
    ticket_id: uuid.UUID,
    administrator: AdministratorUser,
    db: Annotated[Session, Depends(get_db)],
) -> Ticket:
    del administrator
    ticket = _get_ticket_or_404(db, ticket_id)
    if ticket.status != TicketStatus.CLOSED:
        ticket.status = TicketStatus.CLOSED
        ticket.updated_at = datetime.now(UTC)
        db.commit()
    return get_ticket(db, ticket.id) or ticket


@router.post(
    "/{ticket_id}/comments",
    response_model=CommentRead,
    status_code=status.HTTP_201_CREATED,
)
def add_administrator_comment(
    ticket_id: uuid.UUID,
    payload: CommentCreate,
    administrator: AdministratorUser,
    db: Annotated[Session, Depends(get_db)],
) -> TicketComment:
    ticket = _get_ticket_or_404(db, ticket_id)
    comment = TicketComment(
        ticket_id=ticket.id,
        author_id=administrator.id,
        body=payload.body,
    )
    ticket.updated_at = datetime.now(UTC)
    db.add(comment)
    db.commit()
    db.refresh(comment)
    return comment
