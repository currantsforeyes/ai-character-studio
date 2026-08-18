"""Persist the selected production recipe on generation jobs."""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "0015_generation_recipe"
down_revision: str | None = "0014_job_query_indexes"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("generation_jobs", sa.Column("recipe_id", sa.String(length=120), nullable=True))


def downgrade() -> None:
    op.drop_column("generation_jobs", "recipe_id")