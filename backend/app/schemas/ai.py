from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, StringConstraints

from app.core.config import AIMode
from app.models.enums import (
    AIConfidence,
    AIFailureCategory,
    AIGenerationStatus,
    AIReviewRating,
)

InternalNote = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
]


class AIStatusRead(BaseModel):
    mode: AIMode
    model: str | None
    key_configured: bool
    provider_status: str


class AIResponseSourceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    article_id: UUID
    title: str


class AIReviewUpsert(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rating: AIReviewRating
    internal_note: InternalNote | None = None


class AIReviewRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    response_id: UUID
    reviewer_id: UUID
    rating: AIReviewRating
    internal_note: str | None
    created_at: datetime
    updated_at: datetime


class AIGenerationAuditRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    ticket_id: UUID
    response_id: UUID | None
    provider: str
    model: str
    mode: str
    requested_at: datetime
    completed_at: datetime
    duration_ms: int
    status: AIGenerationStatus
    failure_category: AIFailureCategory | None
    confidence: AIConfidence | None
    escalation_recommended: bool
    knowledge_article_ids: list[str]
    redaction_occurred: bool
