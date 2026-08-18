"""Persist explicit generation quality and composition controls."""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "0009_generation_controls"
down_revision: str | None = "0008_generation_context"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("generation_jobs", sa.Column("identity_strength", sa.String(length=16), nullable=False, server_default="balanced"))
    op.add_column("generation_jobs", sa.Column("aspect_ratio", sa.String(length=8), nullable=False, server_default="1:1"))
    op.add_column("generation_jobs", sa.Column("quality_profile", sa.String(length=16), nullable=False, server_default="fast"))


def downgrade() -> None:
    op.drop_column("generation_jobs", "quality_profile")
    op.drop_column("generation_jobs", "aspect_ratio")
    op.drop_column("generation_jobs", "identity_strength")