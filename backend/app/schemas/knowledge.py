from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

ArticleTitle = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=3, max_length=200)
]
ArticleContent = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=20, max_length=50000)
]
ArticleCategory = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=2, max_length=80)
]


class _KnowledgeArticleFields(BaseModel):
    title: ArticleTitle
    content: ArticleContent
    category: ArticleCategory
    tags: list[str] = Field(default_factory=list, max_length=20)
    approved_for_ai: bool = False

    @field_validator("tags")
    @classmethod
    def normalize_tags(cls, tags: list[str]) -> list[str]:
        normalized: list[str] = []
        for tag in tags:
            cleaned = tag.strip().lower()
            if not cleaned or len(cleaned) > 50:
                raise ValueError("Tags must contain 1 to 50 characters")
            if cleaned not in normalized:
                normalized.append(cleaned)
        return normalized


class KnowledgeArticleCreate(_KnowledgeArticleFields):
    model_config = ConfigDict(extra="forbid")


class KnowledgeArticleUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: ArticleTitle | None = None
    content: ArticleContent | None = None
    category: ArticleCategory | None = None
    tags: list[str] | None = Field(default=None, max_length=20)
    approved_for_ai: bool | None = None
    is_active: bool | None = None

    @field_validator("tags")
    @classmethod
    def normalize_tags(cls, tags: list[str] | None) -> list[str] | None:
        if tags is None:
            return None
        return _KnowledgeArticleFields.normalize_tags(tags)


class KnowledgeArticleRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    content: str
    category: str
    tags: list[str]
    is_active: bool
    approved_for_ai: bool
    created_at: datetime
    updated_at: datetime
