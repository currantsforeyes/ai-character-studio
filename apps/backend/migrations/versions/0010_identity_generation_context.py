"""Persist the selected identity adapter and revision on generation jobs."""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "0010_identity_generation_context"
down_revision: str | None = "0009_generation_controls"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("generation_jobs", sa.Column("identity_adapter_id", sa.String(length=80), nullable=True))
    op.add_column("generation_jobs", sa.Column("identity_revision_id", sa.String(length=32), nullable=True))
    op.add_column("generation_jobs", sa.Column("identity_reference_ids", sa.Text(), nullable=False, server_default="[]"))


def downgrade() -> None:
    op.drop_column("generation_jobs", "identity_reference_ids")
    op.drop_column("generation_jobs", "identity_revision_id")
    op.drop_column("generation_jobs", "identity_adapter_id")