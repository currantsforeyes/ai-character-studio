"""Add indexes for bounded jobs and library queries."""

from collections.abc import Sequence

from alembic import op


revision: str = "0014_job_query_indexes"
down_revision: str | None = "0013_identity_reference_paths"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index("ix_generation_jobs_updated_at", "generation_jobs", ["updated_at"])


def downgrade() -> None:
    op.drop_index("ix_generation_jobs_updated_at", table_name="generation_jobs")