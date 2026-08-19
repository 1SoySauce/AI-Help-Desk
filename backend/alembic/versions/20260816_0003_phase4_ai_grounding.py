"""Add Phase 4 AI grounding, reliability, reviews, and audit metadata.

Revision ID: 20260816_0003
Revises: 20260812_0002
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "20260816_0003"
down_revision: str | None = "20260812_0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _string_enum(name: str, values: list[str]) -> sa.Enum:
    return sa.Enum(*values, name=name, native_enum=False, create_constraint=True)


def upgrade() -> None:
    escalation_values = [
        "administrator_decision",
        "security_sensitive",
        "account_sensitive",
        "lost_or_stolen_equipment",
        "administrator_privileges",
        "sensitive_information",
        "hardware_damage",
        "low_confidence",
        "provider_failure",
        "repeated_ai_attempts",
        "model_recommendation",
        "missing_company_knowledge",
    ]
    failure_values = [
        "authentication",
        "permission",
        "rate_limit",
        "quota",
        "model_access",
        "provider_http",
        "connection",
        "timeout",
        "refusal",
        "incomplete",
        "invalid_response",
        "persistence",
        "configuration",
    ]

    op.add_column(
        "tickets",
        sa.Column(
            "escalation_reason",
            _string_enum("escalation_reason", escalation_values),
            nullable=True,
        ),
    )
    op.add_column(
        "tickets",
        sa.Column("ai_attempt_count", sa.Integer(), server_default="0", nullable=False),
    )
    op.add_column(
        "tickets",
        sa.Column(
            "ai_generation_in_progress",
            sa.Boolean(),
            server_default=sa.false(),
            nullable=False,
        ),
    )
    op.add_column(
        "tickets",
        sa.Column(
            "ai_generation_started_at", sa.DateTime(timezone=True), nullable=True
        ),
    )
    op.add_column(
        "tickets",
        sa.Column("ai_last_attempt_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.add_column(
        "ai_responses",
        sa.Column("mode", sa.String(length=20), server_default="mock", nullable=False),
    )
    op.add_column(
        "ai_responses",
        sa.Column(
            "confidence",
            _string_enum("ai_confidence", ["low", "medium", "high"]),
            server_default="medium",
            nullable=False,
        ),
    )
    op.add_column(
        "ai_responses",
        sa.Column(
            "category",
            sa.String(length=100),
            server_default="general_support",
            nullable=False,
        ),
    )
    op.add_column(
        "ai_responses",
        sa.Column(
            "suggested_next_action",
            sa.String(length=500),
            server_default="Review the troubleshooting result.",
            nullable=False,
        ),
    )
    op.add_column(
        "ai_responses",
        sa.Column(
            "escalation_reason",
            _string_enum("ai_response_escalation_reason", escalation_values),
            nullable=True,
        ),
    )
    op.execute(
        "UPDATE ai_responses SET mode = CASE "
        "WHEN provider = 'openai' THEN 'openai' ELSE 'mock' END"
    )

    op.create_table(
        "knowledge_articles",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("category", sa.String(length=80), nullable=False),
        sa.Column("tags", sa.JSON(), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column(
            "approved_for_ai", sa.Boolean(), server_default=sa.false(), nullable=False
        ),
        sa.Column("created_by_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_knowledge_articles_title", "knowledge_articles", ["title"])
    op.create_index(
        "ix_knowledge_articles_category", "knowledge_articles", ["category"]
    )
    op.create_index(
        "ix_knowledge_articles_is_active", "knowledge_articles", ["is_active"]
    )
    op.create_index(
        "ix_knowledge_articles_approved_for_ai",
        "knowledge_articles",
        ["approved_for_ai"],
    )
    op.create_index(
        "ix_knowledge_articles_created_by_id", "knowledge_articles", ["created_by_id"]
    )

    op.create_table(
        "ai_response_sources",
        sa.Column("response_id", sa.Uuid(), nullable=False),
        sa.Column("article_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["response_id"], ["ai_responses.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["article_id"], ["knowledge_articles.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("response_id", "article_id"),
    )

    op.create_table(
        "ai_response_reviews",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("response_id", sa.Uuid(), nullable=False),
        sa.Column("reviewer_id", sa.Uuid(), nullable=False),
        sa.Column(
            "rating",
            _string_enum(
                "ai_review_rating",
                ["helpful", "partially_helpful", "not_helpful", "unsafe"],
            ),
            nullable=False,
        ),
        sa.Column("internal_note", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["response_id"], ["ai_responses.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["reviewer_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("response_id"),
    )
    op.create_index(
        "ix_ai_response_reviews_response_id",
        "ai_response_reviews",
        ["response_id"],
        unique=True,
    )
    op.create_index(
        "ix_ai_response_reviews_reviewer_id",
        "ai_response_reviews",
        ["reviewer_id"],
    )

    op.create_table(
        "ai_generation_audits",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("ticket_id", sa.Uuid(), nullable=False),
        sa.Column("response_id", sa.Uuid(), nullable=True),
        sa.Column("provider", sa.String(length=40), nullable=False),
        sa.Column("model", sa.String(length=120), nullable=False),
        sa.Column("mode", sa.String(length=20), nullable=False),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=False),
        sa.Column(
            "status",
            _string_enum("ai_generation_status", ["success", "failure"]),
            nullable=False,
        ),
        sa.Column(
            "failure_category",
            _string_enum("ai_failure_category", failure_values),
            nullable=True,
        ),
        sa.Column(
            "confidence",
            _string_enum("ai_audit_confidence", ["low", "medium", "high"]),
            nullable=True,
        ),
        sa.Column(
            "escalation_recommended",
            sa.Boolean(),
            server_default=sa.false(),
            nullable=False,
        ),
        sa.Column("knowledge_article_ids", sa.JSON(), nullable=False),
        sa.Column(
            "redaction_occurred",
            sa.Boolean(),
            server_default=sa.false(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["ticket_id"], ["tickets.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["response_id"], ["ai_responses.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("response_id"),
    )
    op.create_index(
        "ix_ai_generation_audits_ticket_id", "ai_generation_audits", ["ticket_id"]
    )


def downgrade() -> None:
    op.drop_index(
        "ix_ai_generation_audits_ticket_id", table_name="ai_generation_audits"
    )
    op.drop_table("ai_generation_audits")
    op.drop_index(
        "ix_ai_response_reviews_reviewer_id", table_name="ai_response_reviews"
    )
    op.drop_index(
        "ix_ai_response_reviews_response_id", table_name="ai_response_reviews"
    )
    op.drop_table("ai_response_reviews")
    op.drop_table("ai_response_sources")
    op.drop_index(
        "ix_knowledge_articles_created_by_id", table_name="knowledge_articles"
    )
    op.drop_index(
        "ix_knowledge_articles_approved_for_ai", table_name="knowledge_articles"
    )
    op.drop_index("ix_knowledge_articles_is_active", table_name="knowledge_articles")
    op.drop_index("ix_knowledge_articles_category", table_name="knowledge_articles")
    op.drop_index("ix_knowledge_articles_title", table_name="knowledge_articles")
    op.drop_table("knowledge_articles")

    op.drop_column("ai_responses", "escalation_reason")
    op.drop_column("ai_responses", "suggested_next_action")
    op.drop_column("ai_responses", "category")
    op.drop_column("ai_responses", "confidence")
    op.drop_column("ai_responses", "mode")
    op.drop_column("tickets", "ai_last_attempt_at")
    op.drop_column("tickets", "ai_generation_started_at")
    op.drop_column("tickets", "ai_generation_in_progress")
    op.drop_column("tickets", "ai_attempt_count")
    op.drop_column("tickets", "escalation_reason")
