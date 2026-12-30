"""Add email_drafts table for client clarification email generator.

Revision ID: 0002_email_drafts
Revises: 0001_initial_schema
Create Date: 2026-12-30 00:25:00

"""
from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = "0002_email_drafts"
down_revision: str | Sequence[str] | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "email_drafts",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("conversation_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("recipient_email", sa.String(length=320), nullable=False),
        sa.Column("subject", sa.String(length=255), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('draft', 'sent', 'failed')",
            name="ck_email_drafts_status",
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["conversation_id"], ["conversations.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_email_drafts_user_id", "email_drafts", ["user_id"], unique=False)
    op.create_index(
        "ix_email_drafts_conversation_id",
        "email_drafts",
        ["conversation_id"],
        unique=False,
    )
    op.create_index(
        "ix_email_drafts_conversation_updated",
        "email_drafts",
        ["conversation_id", "updated_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_email_drafts_conversation_updated", table_name="email_drafts")
    op.drop_index("ix_email_drafts_conversation_id", table_name="email_drafts")
    op.drop_index("ix_email_drafts_user_id", table_name="email_drafts")
    op.drop_table("email_drafts")
