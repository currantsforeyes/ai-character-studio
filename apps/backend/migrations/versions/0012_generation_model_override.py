"""Persist the explicitly selected generation model override."""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "0012_generation_model_override"
down_revision: str | None = "0011_advanced_generation_controls"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("generation_jobs", sa.Column("model_id", sa.String(length=120), nullable=True))


def downgrade() -> None:
    op.drop_column("generation_jobs", "model_id")
