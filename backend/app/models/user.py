import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, Enum, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import UserRole

if TYPE_CHECKING:
    from app.models.knowledge import KnowledgeArticle
    from app.models.ticket import AIResponseReview, Ticket, TicketComment


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[UserRole] = mapped_column(
        Enum(
            UserRole,
            name="user_role",
            native_enum=False,
            create_constraint=True,
            values_callable=lambda enum: [item.value for item in enum],
        ),
        default=UserRole.EMPLOYEE,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    created_tickets: Mapped[list["Ticket"]] = relationship(
        back_populates="creator",
        cascade="all, delete-orphan",
    )
    comments: Mapped[list["TicketComment"]] = relationship(
        back_populates="author",
        cascade="all, delete-orphan",
    )
    knowledge_articles: Mapped[list["KnowledgeArticle"]] = relationship(
        back_populates="created_by"
    )
    ai_response_reviews: Mapped[list["AIResponseReview"]] = relationship(
        back_populates="reviewer"
    )
