from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import verify_password
from app.models.knowledge import KnowledgeArticle
from app.models.ticket import AIGenerationAudit, AIResponse, Ticket, TicketComment
from app.models.user import User
from app.services.demo_seed import (
    DEMO_ADMIN_EMAIL,
    DEMO_EMPLOYEE_EMAIL,
    seed_demo_data,
)


def _count(db: Session, model: type[object]) -> int:
    return db.scalar(select(func.count()).select_from(model)) or 0


def test_demo_seed_is_synthetic_representative_and_repeatably_reset(
    db_session: Session,
) -> None:
    assert (
        seed_demo_data(
            db_session,
            employee_password="DemoEmployee!2026",
            administrator_password="DemoAdministrator!2026",
        )
        == 5
    )
    assert _count(db_session, Ticket) == 5
    assert _count(db_session, AIResponse) == 1
    assert _count(db_session, AIGenerationAudit) == 1
    assert _count(db_session, TicketComment) == 3
    assert _count(db_session, KnowledgeArticle) == 1

    employee = db_session.scalar(select(User).where(User.email == DEMO_EMPLOYEE_EMAIL))
    administrator = db_session.scalar(
        select(User).where(User.email == DEMO_ADMIN_EMAIL)
    )
    assert employee is not None and administrator is not None
    assert verify_password("DemoEmployee!2026", employee.password_hash)
    assert verify_password("DemoAdministrator!2026", administrator.password_hash)

    tickets = list(db_session.scalars(select(Ticket)).all())
    assert {ticket.status.value for ticket in tickets} >= {
        "open",
        "in_progress",
        "resolved",
    }
    assert any(ticket.is_escalated for ticket in tickets)
    serialized = " ".join(
        [item.title + " " + item.description for item in tickets]
    ).lower()
    assert "demo" in serialized or "synthetic" in serialized

    assert (
        seed_demo_data(
            db_session,
            employee_password="DemoEmployee!2026",
            administrator_password="DemoAdministrator!2026",
            reset=True,
        )
        == 5
    )
    assert _count(db_session, User) == 2
    assert _count(db_session, Ticket) == 5
    assert _count(db_session, AIResponse) == 1
