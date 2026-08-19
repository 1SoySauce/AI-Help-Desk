from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.models.enums import (
    AIConfidence,
    AIFailureCategory,
    EscalationReason,
    TicketCategory,
    TicketPriority,
    TicketStatus,
)
from app.schemas.ai import AIGenerationAuditRead, AIResponseSourceRead, AIReviewRead
from app.schemas.user import UserSummary

Title = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=3, max_length=160)
]
Description = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=10, max_length=10000)
]
CommentBody = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)
]


class TicketCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Title
    description: Description
    priority: TicketPriority = TicketPriority.MEDIUM
    category: TicketCategory = TicketCategory.OTHER


class TicketEmployeeUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Title | None = None
    description: Description | None = None
    priority: TicketPriority | None = None
    category: TicketCategory | None = None


class TicketAdminUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: TicketStatus | None = None
    priority: TicketPriority | None = None
    category: TicketCategory | None = None
    is_escalated: bool | None = None


class CommentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    body: CommentBody


class CommentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    body: str
    created_at: datetime
    author: UserSummary


class AIResponseRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    response_text: str
    provider: str
    model: str
    mode: str
    confidence: AIConfidence
    category: str
    suggested_next_action: str
    requires_human_assistance: bool
    escalation_reason: EscalationReason | None
    sources: list[AIResponseSourceRead] = Field(default_factory=list)
    created_at: datetime


class AdminAIResponseRead(AIResponseRead):
    review: AIReviewRead | None = None


class TicketRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    ticket_number: str
    title: str
    description: str
    status: TicketStatus
    priority: TicketPriority
    category: TicketCategory
    creator_id: UUID
    creator: UserSummary
    created_at: datetime
    updated_at: datetime
    ai_assistance_provided: bool
    human_assistance_required: bool
    is_escalated: bool
    escalation_reason: EscalationReason | None
    ai_attempt_count: int
    ai_generation_in_progress: bool


class TicketDetail(TicketRead):
    comments: list[CommentRead] = Field(default_factory=list)
    ai_responses: list[AIResponseRead] = Field(default_factory=list)


class AdminTicketRead(TicketRead):
    latest_ai_failure_category: AIFailureCategory | None = None


class AdminTicketDetail(TicketRead):
    comments: list[CommentRead] = Field(default_factory=list)
    ai_responses: list[AdminAIResponseRead] = Field(default_factory=list)
    ai_generation_audits: list[AIGenerationAuditRead] = Field(default_factory=list)
    latest_ai_failure_category: AIFailureCategory | None = None


class TicketDeletionResult(BaseModel):
    message: str
    ticket_id: UUID
