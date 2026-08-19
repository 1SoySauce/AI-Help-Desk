import uuid

from sqlalchemy import Select, select
from sqlalchemy.orm import Session, selectinload

from app.models.ticket import AIResponse, AIResponseSource, Ticket, TicketComment


def _ticket_query() -> Select[tuple[Ticket]]:
    return select(Ticket).options(
        selectinload(Ticket.creator),
        selectinload(Ticket.ai_generation_audits),
        selectinload(Ticket.ai_responses)
        .selectinload(AIResponse.sources)
        .selectinload(AIResponseSource.article),
        selectinload(Ticket.ai_responses).selectinload(AIResponse.review),
    )


def list_tickets(db: Session, creator_id: uuid.UUID | None = None) -> list[Ticket]:
    query = _ticket_query().order_by(Ticket.created_at.desc())
    if creator_id is not None:
        query = query.where(Ticket.creator_id == creator_id)
    return list(db.scalars(query).all())


def get_ticket(db: Session, ticket_id: uuid.UUID) -> Ticket | None:
    query = (
        _ticket_query()
        .where(Ticket.id == ticket_id)
        .options(selectinload(Ticket.comments).selectinload(TicketComment.author))
        .options(selectinload(Ticket.ai_responses))
    )
    return db.scalar(query)
