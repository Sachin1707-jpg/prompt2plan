"""Add input_source column to messages table to track text vs audio provenance.

Revision ID: 0005_audio_input_source
Revises: 0004_project_reports
Create Date: 2026-12-30
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005_audio_input_source"
down_revision: str | None = "0004_project_reports"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "messages",
        sa.Column(
            "input_source",
            sa.String(length=20),
            nullable=False,
            server_default="text",
        ),
    )
    op.create_check_constraint(
        "ck_messages_input_source",
        "messages",
        "input_source IN ('text', 'audio')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_messages_input_source", "messages", type_="check")
    op.drop_column("messages", "input_source")
