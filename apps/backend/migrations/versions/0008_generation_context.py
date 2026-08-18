"""Persist selected Looks, Outfits and identity references on generation jobs."""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "0008_generation_context"
down_revision: str | None = "0007_user_resources"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("generation_jobs", sa.Column("look_id", sa.String(length=32), nullable=True))
    op.add_column("generation_jobs", sa.Column("outfit_id", sa.String(length=32), nullable=True))
    op.add_column("generation_jobs", sa.Column("reference_id", sa.String(length=32), nullable=True))


def downgrade() -> None:
    op.drop_column("generation_jobs", "reference_id")
    op.drop_column("generation_jobs", "outfit_id")
    op.drop_column("generation_jobs", "look_id")