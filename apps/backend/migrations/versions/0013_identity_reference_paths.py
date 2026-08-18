"""Persist local approved reference paths for native identity binding."""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "0013_identity_reference_paths"
down_revision: str | None = "0012_generation_model_override"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("generation_jobs", sa.Column("identity_reference_paths", sa.Text(), nullable=False, server_default="[]"))


def downgrade() -> None:
    op.drop_column("generation_jobs", "identity_reference_paths")
