"""Bring run_snapshots under Alembic (C7).

Earlier versions created this table on first use, so an existing database may already have it.
That table and its rows are kept as they are.

Revision ID: 0002_run_snapshots
Revises: 0001_audit_events
Create Date: 2026-12-13
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0002_run_snapshots"
down_revision: Union[str, None] = "0001_audit_events"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "run_snapshots",
        sa.Column("run_id", sa.String(length=64), primary_key=True),
        sa.Column("run_json", sa.Text(), nullable=False),
        sa.Column("fixtures_json", sa.Text(), nullable=False),
        sa.Column("updated_at", sa.String(length=64), nullable=False),
        if_not_exists=True,
    )


def downgrade() -> None:
    op.drop_table("run_snapshots")
