import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import (
    AIConfidence,
    AIFailureCategory,
    AIGenerationStatus,
    AIReviewRating,
    EscalationReason,
    TicketCategory,
    TicketPriority,
    TicketStatus,
)

if TYPE_CHECKING:
    from app.models.knowledge import KnowledgeArticle
    from app.models.user import User


def generate_ticket_number() -> str:
    return f"HD-{uuid.uuid4().hex[:12].upper()}"


class Ticket(Base):
    __tablename__ = "tickets"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    ticket_number: Mapped[str] = mapped_column(
        String(15), unique=True, index=True, default=generate_ticket_number
    )
    title: Mapped[str] = mapped_column(String(160))
    description: Mapped[str] = mapped_column(Text)
    status: Mapped[TicketStatus] = mapped_column(
        Enum(
            TicketStatus,
            name="ticket_status",
            native_enum=False,
            create_constraint=True,
            values_callable=lambda enum: [item.value for item in enum],
        ),
        default=TicketStatus.OPEN,
        index=True,
    )
    priority: Mapped[TicketPriority] = mapped_column(
        Enum(
            TicketPriority,
            name="ticket_priority",
            native_enum=False,
            create_constraint=True,
            values_callable=lambda enum: [item.value for item in enum],
        ),
        default=TicketPriority.MEDIUM,
    )
    category: Mapped[TicketCategory] = mapped_column(
        Enum(
            TicketCategory,
            name="ticket_category",
            native_enum=False,
            create_constraint=True,
            values_callable=lambda enum: [item.value for item in enum],
        ),
        default=TicketCategory.OTHER,
    )
    creator_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    ai_assistance_provided: Mapped[bool] = mapped_column(Boolean, default=False)
    human_assistance_required: Mapped[bool] = mapped_column(Boolean, default=False)
    is_escalated: Mapped[bool] = mapped_column(Boolean, default=False)
    escalation_reason: Mapped[EscalationReason | None] = mapped_column(
        Enum(
            EscalationReason,
            name="escalation_reason",
            native_enum=False,
            create_constraint=True,
            values_callable=lambda enum: [item.value for item in enum],
        ),
        nullable=True,
    )
    ai_attempt_count: Mapped[int] = mapped_column(Integer, default=0)
    ai_generation_in_progress: Mapped[bool] = mapped_column(Boolean, default=False)
    ai_generation_started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    ai_last_attempt_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    creator: Mapped["User"] = relationship(back_populates="created_tickets")
    comments: Mapped[list["TicketComment"]] = relationship(
        back_populates="ticket",
        cascade="all, delete-orphan",
        order_by="TicketComment.created_at",
    )
    ai_responses: Mapped[list["AIResponse"]] = relationship(
        back_populates="ticket",
        cascade="all, delete-orphan",
        order_by="AIResponse.created_at",
    )
    ai_generation_audits: Mapped[list["AIGenerationAudit"]] = relationship(
        back_populates="ticket",
        cascade="all, delete-orphan",
        order_by="AIGenerationAudit.requested_at",
    )

    @property
    def latest_ai_failure_category(self) -> AIFailureCategory | None:
        return next(
            (
                audit.failure_category
                for audit in reversed(self.ai_generation_audits)
                if audit.failure_category is not None
            ),
            None,
        )


class TicketComment(Base):
    __tablename__ = "ticket_comments"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    ticket_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tickets.id", ondelete="CASCADE"), index=True
    )
    author_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), index=True
    )
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    ticket: Mapped[Ticket] = relationship(back_populates="comments")
    author: Mapped["User"] = relationship(back_populates="comments")


class AIResponse(Base):
    __tablename__ = "ai_responses"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    ticket_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tickets.id", ondelete="CASCADE"), index=True
    )
    response_text: Mapped[str] = mapped_column(Text)
    provider: Mapped[str] = mapped_column(String(40))
    model: Mapped[str] = mapped_column(String(120))
    mode: Mapped[str] = mapped_column(String(20))
    confidence: Mapped[AIConfidence] = mapped_column(
        Enum(
            AIConfidence,
            name="ai_confidence",
            native_enum=False,
            create_constraint=True,
            values_callable=lambda enum: [item.value for item in enum],
        )
    )
    category: Mapped[str] = mapped_column(String(100))
    suggested_next_action: Mapped[str] = mapped_column(String(500))
    requires_human_assistance: Mapped[bool] = mapped_column(Boolean, default=False)
    escalation_reason: Mapped[EscalationReason | None] = mapped_column(
        Enum(
            EscalationReason,
            name="ai_response_escalation_reason",
            native_enum=False,
            create_constraint=True,
            values_callable=lambda enum: [item.value for item in enum],
        ),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    ticket: Mapped[Ticket] = relationship(back_populates="ai_responses")
    sources: Mapped[list["AIResponseSource"]] = relationship(
        back_populates="response",
        cascade="all, delete-orphan",
        order_by="AIResponseSource.article_id",
    )
    review: Mapped["AIResponseReview | None"] = relationship(
        back_populates="response", cascade="all, delete-orphan", uselist=False
    )
    generation_audit: Mapped["AIGenerationAudit | None"] = relationship(
        back_populates="response", uselist=False
    )


class AIResponseSource(Base):
    __tablename__ = "ai_response_sources"

    response_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("ai_responses.id", ondelete="CASCADE"), primary_key=True
    )
    article_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("knowledge_articles.id", ondelete="RESTRICT"), primary_key=True
    )

    response: Mapped[AIResponse] = relationship(back_populates="sources")
    article: Mapped["KnowledgeArticle"] = relationship(
        back_populates="ai_response_sources"
    )

    @property
    def title(self) -> str:
        return self.article.title


class AIResponseReview(Base):
    __tablename__ = "ai_response_reviews"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    response_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("ai_responses.id", ondelete="CASCADE"), unique=True, index=True
    )
    reviewer_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), index=True
    )
    rating: Mapped[AIReviewRating] = mapped_column(
        Enum(
            AIReviewRating,
            name="ai_review_rating",
            native_enum=False,
            create_constraint=True,
            values_callable=lambda enum: [item.value for item in enum],
        )
    )
    internal_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    response: Mapped[AIResponse] = relationship(back_populates="review")
    reviewer: Mapped["User"] = relationship(back_populates="ai_response_reviews")


class AIGenerationAudit(Base):
    __tablename__ = "ai_generation_audits"
    __table_args__ = (UniqueConstraint("response_id"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    ticket_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tickets.id", ondelete="CASCADE"), index=True
    )
    response_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("ai_responses.id", ondelete="SET NULL"), nullable=True
    )
    provider: Mapped[str] = mapped_column(String(40))
    model: Mapped[str] = mapped_column(String(120))
    mode: Mapped[str] = mapped_column(String(20))
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    duration_ms: Mapped[int] = mapped_column(Integer)
    status: Mapped[AIGenerationStatus] = mapped_column(
        Enum(
            AIGenerationStatus,
            name="ai_generation_status",
            native_enum=False,
            create_constraint=True,
            values_callable=lambda enum: [item.value for item in enum],
        )
    )
    failure_category: Mapped[AIFailureCategory | None] = mapped_column(
        Enum(
            AIFailureCategory,
            name="ai_failure_category",
            native_enum=False,
            create_constraint=True,
            values_callable=lambda enum: [item.value for item in enum],
        ),
        nullable=True,
    )
    confidence: Mapped[AIConfidence | None] = mapped_column(
        Enum(
            AIConfidence,
            name="ai_audit_confidence",
            native_enum=False,
            create_constraint=True,
            values_callable=lambda enum: [item.value for item in enum],
        ),
        nullable=True,
    )
    escalation_recommended: Mapped[bool] = mapped_column(Boolean, default=False)
    knowledge_article_ids: Mapped[list[str]] = mapped_column(JSON, default=list)
    redaction_occurred: Mapped[bool] = mapped_column(Boolean, default=False)

    ticket: Mapped[Ticket] = relationship(back_populates="ai_generation_audits")
    response: Mapped[AIResponse | None] = relationship(
        back_populates="generation_audit"
    )
