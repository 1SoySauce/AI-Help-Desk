from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.enums import (
    AIConfidence,
    AIGenerationStatus,
    EscalationReason,
    TicketCategory,
    TicketPriority,
    TicketStatus,
    UserRole,
)
from app.models.knowledge import KnowledgeArticle
from app.models.ticket import (
    AIGenerationAudit,
    AIResponse,
    AIResponseSource,
    Ticket,
    TicketComment,
)
from app.models.user import User

DEMO_EMPLOYEE_EMAIL = "demo.employee@example.com"
DEMO_ADMIN_EMAIL = "demo.admin@example.com"
DEMO_PASSWORD_MIN_LENGTH = 12
DEMO_PASSWORD_MAX_LENGTH = 128


def _validate_demo_passwords(
    *, employee_password: str, administrator_password: str
) -> None:
    if not all(
        DEMO_PASSWORD_MIN_LENGTH <= len(password) <= DEMO_PASSWORD_MAX_LENGTH
        for password in (employee_password, administrator_password)
    ):
        raise ValueError("Demo passwords must be between 12 and 128 characters")


def _upsert_user(
    db: Session,
    *,
    email: str,
    full_name: str,
    password: str,
    role: UserRole,
) -> User:
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(email=email, full_name=full_name, password_hash="", role=role)
        db.add(user)
    user.full_name = full_name
    user.password_hash = hash_password(password)
    user.role = role
    user.is_active = True
    db.flush()
    return user


def _sync_demo_accounts(
    db: Session,
    *,
    employee_password: str,
    administrator_password: str,
) -> tuple[User, User]:
    _validate_demo_passwords(
        employee_password=employee_password,
        administrator_password=administrator_password,
    )
    employee = _upsert_user(
        db,
        email=DEMO_EMPLOYEE_EMAIL,
        full_name="Demo Employee",
        password=employee_password,
        role=UserRole.EMPLOYEE,
    )
    administrator = _upsert_user(
        db,
        email=DEMO_ADMIN_EMAIL,
        full_name="Demo Administrator",
        password=administrator_password,
        role=UserRole.ADMINISTRATOR,
    )
    return employee, administrator


def sync_demo_accounts(
    db: Session,
    *,
    employee_password: str,
    administrator_password: str,
) -> None:
    """Create or update only the two reserved demo account rows."""
    try:
        _sync_demo_accounts(
            db,
            employee_password=employee_password,
            administrator_password=administrator_password,
        )
        db.commit()
    except Exception:
        db.rollback()
        raise


def seed_demo_data(
    db: Session,
    *,
    employee_password: str,
    administrator_password: str,
    reset: bool = False,
) -> int:
    """Create or restore synthetic portfolio data through normal account records."""
    employee, administrator = _sync_demo_accounts(
        db,
        employee_password=employee_password,
        administrator_password=administrator_password,
    )
    demo_user_ids = (employee.id, administrator.id)
    existing_tickets = list(
        db.scalars(select(Ticket).where(Ticket.creator_id.in_(demo_user_ids))).all()
    )
    if existing_tickets and not reset:
        raise ValueError("Demo data already exists; pass reset=True to restore it")
    for ticket in existing_tickets:
        db.delete(ticket)
    db.flush()

    for article in db.scalars(
        select(KnowledgeArticle).where(
            KnowledgeArticle.created_by_id == administrator.id,
            KnowledgeArticle.category == "demo",
        )
    ).all():
        db.delete(article)
    db.flush()

    article = KnowledgeArticle(
        title="Demo VPN connection checklist",
        content=(
            "Confirm internet access, restart the approved VPN client, and record the exact "
            "error code. Never request or share passwords or multifactor authentication codes."
        ),
        category="demo",
        tags=["demo", "vpn", "network"],
        is_active=True,
        approved_for_ai=True,
        created_by_id=administrator.id,
    )
    db.add(article)
    db.flush()

    now = datetime.now(UTC)
    tickets = [
        Ticket(
            title="External monitor flickers after docking",
            description=(
                "The synthetic demo monitor flickers for a few seconds after the laptop is "
                "connected to its dock. No real employee or device data is included."
            ),
            status=TicketStatus.OPEN,
            priority=TicketPriority.MEDIUM,
            category=TicketCategory.HARDWARE,
            creator_id=employee.id,
            created_at=now - timedelta(days=5),
            updated_at=now - timedelta(days=5),
        ),
        Ticket(
            title="Demo VPN cannot reconnect",
            description=(
                "The synthetic VPN client displays a connection error after the demo laptop "
                "wakes from sleep."
            ),
            status=TicketStatus.IN_PROGRESS,
            priority=TicketPriority.HIGH,
            category=TicketCategory.NETWORK,
            creator_id=employee.id,
            ai_assistance_provided=True,
            created_at=now - timedelta(days=4),
            updated_at=now - timedelta(days=4, minutes=-5),
            ai_attempt_count=1,
            ai_last_attempt_at=now - timedelta(days=4, minutes=-5),
        ),
        Ticket(
            title="Request access to the demo reporting tool",
            description=(
                "The fictional demo employee needs read-only access to a fictional reporting "
                "workspace for portfolio testing."
            ),
            status=TicketStatus.IN_PROGRESS,
            priority=TicketPriority.LOW,
            category=TicketCategory.ACCOUNT_ACCESS,
            creator_id=employee.id,
            human_assistance_required=True,
            created_at=now - timedelta(days=3),
            updated_at=now - timedelta(days=3, minutes=-10),
        ),
        Ticket(
            title="Synthetic phishing message reported",
            description=(
                "A clearly fake suspicious message was received by the demo account. No link "
                "was opened and no credentials were entered."
            ),
            status=TicketStatus.IN_PROGRESS,
            priority=TicketPriority.URGENT,
            category=TicketCategory.SECURITY,
            creator_id=employee.id,
            human_assistance_required=True,
            is_escalated=True,
            escalation_reason=EscalationReason.ADMINISTRATOR_DECISION,
            created_at=now - timedelta(days=2),
            updated_at=now - timedelta(days=2, minutes=-15),
        ),
        Ticket(
            title="Demo printer queue was paused",
            description=(
                "The fictional office printer queue was paused in this synthetic resolved example."
            ),
            status=TicketStatus.RESOLVED,
            priority=TicketPriority.LOW,
            category=TicketCategory.SOFTWARE,
            creator_id=employee.id,
            created_at=now - timedelta(days=1),
            updated_at=now - timedelta(days=1, minutes=-20),
        ),
    ]
    db.add_all(tickets)
    db.flush()

    ai_response = AIResponse(
        ticket_id=tickets[1].id,
        response_text=(
            "Confirm regular internet access, fully exit and reopen the approved VPN client, "
            "then record the exact error code if reconnection still fails. Do not share a "
            "password or authentication code."
        ),
        provider="demo-seed",
        model="portfolio-demo",
        mode="seeded",
        confidence=AIConfidence.HIGH,
        category="network",
        suggested_next_action="Restart the VPN client and record the exact error code.",
        requires_human_assistance=False,
    )
    db.add(ai_response)
    db.flush()
    db.add(AIResponseSource(response_id=ai_response.id, article_id=article.id))
    db.add(
        AIGenerationAudit(
            ticket_id=tickets[1].id,
            response_id=ai_response.id,
            provider="demo-seed",
            model="portfolio-demo",
            mode="seeded",
            requested_at=now - timedelta(days=4, minutes=-4),
            completed_at=now - timedelta(days=4, minutes=-5),
            duration_ms=650,
            status=AIGenerationStatus.SUCCESS,
            failure_category=None,
            confidence=AIConfidence.HIGH,
            escalation_recommended=False,
            knowledge_article_ids=[str(article.id)],
            redaction_occurred=False,
        )
    )
    db.add_all(
        [
            TicketComment(
                ticket_id=tickets[2].id,
                author_id=administrator.id,
                body=(
                    "Demo administrator response: the fictional access request is being reviewed "
                    "through the normal approval workflow."
                ),
            ),
            TicketComment(
                ticket_id=tickets[3].id,
                author_id=administrator.id,
                body=(
                    "Demo administrator response: this synthetic security ticket has been "
                    "escalated for human review."
                ),
            ),
            TicketComment(
                ticket_id=tickets[4].id,
                author_id=administrator.id,
                body="Demo administrator response: the fictional print queue was resumed.",
            ),
        ]
    )
    db.commit()
    return len(tickets)
