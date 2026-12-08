"""Create audit_events table (single Alembic head for C7/C8).

Revision ID: 0001_audit_events
Revises:
Create Date: 2026-12-08 18:50:00
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0001_audit_events"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "audit_events",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("run_id", sa.String(length=128), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("event_type", sa.String(length=128), nullable=False),
        sa.Column("timestamp_iso", sa.String(length=64), nullable=False),
        sa.Column("prev_hash", sa.String(length=64), nullable=False),
        sa.Column("event_hash", sa.String(length=64), nullable=False),
        sa.Column("payload_json", sa.Text(), nullable=False),
        sa.UniqueConstraint("run_id", "seq", name="uq_audit_events_run_seq"),
    )
    op.create_index("ix_audit_events_run_seq", "audit_events", ["run_id", "seq"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_audit_events_run_seq", table_name="audit_events")
    op.drop_table("audit_events")
