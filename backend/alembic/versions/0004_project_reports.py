"""Add project_reports, project_checklist_items, project_decisions, and clarification_answers tables.

Revision ID: 0004_project_reports
Revises: 0003_gmail_oauth
Create Date: 2026-12-30
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004_project_reports"
down_revision: str | None = "0003_gmail_oauth"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_json_type = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "project_reports",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "conversation_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("conversations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("report_data", _json_type, nullable=False),
        sa.Column("source_message_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "conversation_id", "version", name="uq_project_reports_conv_version"
        ),
    )
    op.create_index("ix_project_reports_user_id", "project_reports", ["user_id"])
    op.create_index(
        "ix_project_reports_conversation_id", "project_reports", ["conversation_id"]
    )
    op.create_index(
        "ix_project_reports_user_conv",
        "project_reports",
        ["user_id", "conversation_id"],
    )

    op.create_table(
        "project_checklist_items",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "conversation_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("conversations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("source_key", sa.String(length=160), nullable=False),
        sa.Column("title", sa.String(length=500), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("category", sa.String(length=100), nullable=False, server_default="General"),
        sa.Column(
            "phase",
            sa.String(length=120),
            nullable=False,
            server_default="Requirement Finalization",
        ),
        sa.Column("priority", sa.String(length=16), nullable=False, server_default="medium"),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="pending"),
        sa.Column("completion_source", sa.String(length=255), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('pending', 'in_progress', 'completed', 'blocked')",
            name="ck_project_checklist_status",
        ),
        sa.CheckConstraint(
            "priority IN ('high', 'medium', 'low')",
            name="ck_project_checklist_priority",
        ),
        sa.UniqueConstraint(
            "conversation_id", "source_key", name="uq_project_checklist_conv_source"
        ),
    )
    op.create_index(
        "ix_project_checklist_items_user_id", "project_checklist_items", ["user_id"]
    )
    op.create_index(
        "ix_project_checklist_items_conversation_id",
        "project_checklist_items",
        ["conversation_id"],
    )
    op.create_index(
        "ix_project_checklist_user_conv",
        "project_checklist_items",
        ["user_id", "conversation_id"],
    )

    op.create_table(
        "project_decisions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "conversation_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("conversations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("source_key", sa.String(length=160), nullable=False),
        sa.Column("topic", sa.String(length=255), nullable=False),
        sa.Column("statement", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="unresolved"),
        sa.Column("evidence", sa.Text(), nullable=True),
        sa.Column("decided_by", sa.String(length=120), nullable=True),
        sa.Column("history", _json_type, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('confirmed', 'unresolved')",
            name="ck_project_decisions_status",
        ),
        sa.UniqueConstraint(
            "conversation_id", "source_key", name="uq_project_decisions_conv_source"
        ),
    )
    op.create_index("ix_project_decisions_user_id", "project_decisions", ["user_id"])
    op.create_index(
        "ix_project_decisions_conversation_id",
        "project_decisions",
        ["conversation_id"],
    )
    op.create_index(
        "ix_project_decisions_user_conv",
        "project_decisions",
        ["user_id", "conversation_id"],
    )

    op.create_table(
        "clarification_answers",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "conversation_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("conversations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("question_id", sa.String(length=100), nullable=False),
        sa.Column("question_text", sa.Text(), nullable=False),
        sa.Column("category", sa.String(length=100), nullable=False, server_default="General"),
        sa.Column("priority", sa.String(length=16), nullable=False, server_default="medium"),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="unanswered"),
        sa.Column("answer_text", sa.Text(), nullable=True),
        sa.Column("source", sa.String(length=120), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('unanswered', 'answered', 'needs_more_info', 'pending_approval')",
            name="ck_clarification_answers_status",
        ),
        sa.CheckConstraint(
            "priority IN ('high', 'medium', 'low')",
            name="ck_clarification_answers_priority",
        ),
        sa.UniqueConstraint(
            "conversation_id", "question_id", name="uq_clarification_conv_question"
        ),
    )
    op.create_index(
        "ix_clarification_answers_user_id", "clarification_answers", ["user_id"]
    )
    op.create_index(
        "ix_clarification_answers_conversation_id",
        "clarification_answers",
        ["conversation_id"],
    )
    op.create_index(
        "ix_clarification_user_conv",
        "clarification_answers",
        ["user_id", "conversation_id"],
    )


def downgrade() -> None:
    op.drop_table("clarification_answers")
    op.drop_table("project_decisions")
    op.drop_table("project_checklist_items")
    op.drop_table("project_reports")
