"""Add resolved preset selections to generation jobs."""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "0006_generation_preset_ids"
down_revision: str | None = "0005_looks_and_outfits"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "generation_jobs",
        sa.Column("preset_ids", sa.Text(), nullable=False, server_default="[]"),
    )


def downgrade() -> None:
    op.drop_column("generation_jobs", "preset_ids")
