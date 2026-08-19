import re
import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.knowledge import KnowledgeArticle

_WORD_PATTERN = re.compile(r"[a-z0-9][a-z0-9_-]{2,}")
_STOP_WORDS = {
    "about",
    "after",
    "again",
    "also",
    "been",
    "from",
    "have",
    "help",
    "into",
    "issue",
    "please",
    "that",
    "their",
    "there",
    "this",
    "ticket",
    "with",
    "will",
}


@dataclass(frozen=True)
class KnowledgeExcerpt:
    article_id: uuid.UUID
    title: str
    excerpt: str


class KnowledgeRetrievalService:
    """Small, deterministic first-pass retrieval over approved company articles."""

    def __init__(self, *, limit: int = 3, excerpt_length: int = 1200) -> None:
        self.limit = limit
        self.excerpt_length = excerpt_length

    @staticmethod
    def _keywords(value: str) -> set[str]:
        return {
            word
            for word in _WORD_PATTERN.findall(value.lower())
            if word not in _STOP_WORDS
        }

    def retrieve(
        self, db: Session, title: str, description: str
    ) -> list[KnowledgeExcerpt]:
        query_terms = self._keywords(f"{title} {description}")
        if not query_terms:
            return []

        articles = db.scalars(
            select(KnowledgeArticle).where(
                KnowledgeArticle.is_active.is_(True),
                KnowledgeArticle.approved_for_ai.is_(True),
            )
        ).all()
        ranked: list[tuple[int, KnowledgeArticle]] = []
        for article in articles:
            title_terms = self._keywords(article.title)
            category_terms = self._keywords(article.category)
            tag_terms = self._keywords(" ".join(article.tags or []))
            content_terms = self._keywords(article.content)
            score = (
                6 * len(query_terms & title_terms)
                + 4 * len(query_terms & tag_terms)
                + 3 * len(query_terms & category_terms)
                + len(query_terms & content_terms)
            )
            if score > 0:
                ranked.append((score, article))

        ranked.sort(key=lambda item: (-item[0], item[1].title.lower()))
        return [
            KnowledgeExcerpt(
                article_id=article.id,
                title=article.title,
                excerpt=self._relevant_excerpt(article.content, query_terms),
            )
            for _, article in ranked[: self.limit]
        ]

    def _relevant_excerpt(self, content: str, query_terms: set[str]) -> str:
        normalized = " ".join(content.split())
        if len(normalized) <= self.excerpt_length:
            return normalized
        lowered = normalized.lower()
        positions = [lowered.find(term) for term in query_terms]
        first_match = min(
            (position for position in positions if position >= 0), default=0
        )
        start = max(0, first_match - self.excerpt_length // 4)
        end = min(len(normalized), start + self.excerpt_length)
        excerpt = normalized[start:end]
        if start:
            excerpt = "…" + excerpt
        if end < len(normalized):
            excerpt += "…"
        return excerpt


def get_knowledge_retrieval_service() -> KnowledgeRetrievalService:
    return KnowledgeRetrievalService()
