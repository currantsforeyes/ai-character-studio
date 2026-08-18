"""Add durable review state to generated assets."""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "0002_asset_review_state"
down_revision: str | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "generated_assets",
        sa.Column("review_status", sa.String(length=16), nullable=False, server_default="pending"),
    )
    op.add_column(
        "generated_assets",
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("generated_assets", "reviewed_at")
    op.drop_column("generated_assets", "review_status")
