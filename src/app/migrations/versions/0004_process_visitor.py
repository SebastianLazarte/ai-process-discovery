"""Process visitor

The anonymous browser that created a process on the public demo, which scopes the process
lists (ADR 0019, RS-110). Expand only: the column is nullable, so an existing process has no
visitor, and the previous release ignores it.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-15
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# Alembic reads these names from the module, so they are its public interface.
__all__ = ["branch_labels", "depends_on", "down_revision", "downgrade", "revision", "upgrade"]

revision: str = "0004"
down_revision: str | Sequence[str] | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("processes") as batch_op:
        batch_op.add_column(sa.Column("visitor_id", sa.Uuid(), nullable=True))
        batch_op.create_index("ix_processes_visitor_id", ["visitor_id"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("processes") as batch_op:
        batch_op.drop_index("ix_processes_visitor_id")
        batch_op.drop_column("visitor_id")
