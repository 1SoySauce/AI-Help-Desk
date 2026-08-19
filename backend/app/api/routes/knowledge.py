import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import AdministratorUser, CurrentUser
from app.db.session import get_db
from app.models.knowledge import KnowledgeArticle
from app.schemas.knowledge import (
    KnowledgeArticleCreate,
    KnowledgeArticleRead,
    KnowledgeArticleUpdate,
)

public_router = APIRouter(prefix="/knowledge-articles")
admin_router = APIRouter(prefix="/admin/knowledge-articles")


@public_router.get("", response_model=list[KnowledgeArticleRead])
def list_approved_articles(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> list[KnowledgeArticle]:
    del current_user
    return list(
        db.scalars(
            select(KnowledgeArticle)
            .where(
                KnowledgeArticle.is_active.is_(True),
                KnowledgeArticle.approved_for_ai.is_(True),
            )
            .order_by(KnowledgeArticle.title)
        ).all()
    )


@public_router.get("/{article_id}", response_model=KnowledgeArticleRead)
def get_approved_article(
    article_id: uuid.UUID,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> KnowledgeArticle:
    del current_user
    article = db.get(KnowledgeArticle, article_id)
    if article is None or not article.is_active or not article.approved_for_ai:
        raise HTTPException(status_code=404, detail="Knowledge article not found")
    return article


@admin_router.get("", response_model=list[KnowledgeArticleRead])
def list_all_articles(
    administrator: AdministratorUser,
    db: Annotated[Session, Depends(get_db)],
) -> list[KnowledgeArticle]:
    del administrator
    return list(
        db.scalars(
            select(KnowledgeArticle).order_by(KnowledgeArticle.updated_at.desc())
        ).all()
    )


@admin_router.post(
    "", response_model=KnowledgeArticleRead, status_code=status.HTTP_201_CREATED
)
def create_article(
    payload: KnowledgeArticleCreate,
    administrator: AdministratorUser,
    db: Annotated[Session, Depends(get_db)],
) -> KnowledgeArticle:
    article = KnowledgeArticle(
        **payload.model_dump(),
        created_by_id=administrator.id,
    )
    db.add(article)
    db.commit()
    db.refresh(article)
    return article


@admin_router.patch("/{article_id}", response_model=KnowledgeArticleRead)
def update_article(
    article_id: uuid.UUID,
    payload: KnowledgeArticleUpdate,
    administrator: AdministratorUser,
    db: Annotated[Session, Depends(get_db)],
) -> KnowledgeArticle:
    del administrator
    article = db.get(KnowledgeArticle, article_id)
    if article is None:
        raise HTTPException(status_code=404, detail="Knowledge article not found")
    changes = payload.model_dump(exclude_unset=True, exclude_none=True)
    if not changes:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="At least one knowledge article field must be provided",
        )
    for field, value in changes.items():
        setattr(article, field, value)
    db.commit()
    db.refresh(article)
    return article
