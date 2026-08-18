"""Add reference review state and imported thumbnail metadata."""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "0003_reference_review_and_thumbnails"
down_revision: str | None = "0002_asset_review_state"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "character_references",
        sa.Column("approval_status", sa.String(length=16), nullable=False, server_default="pending"),
    )
    op.add_column(
        "character_references",
        sa.Column("thumbnail_path", sa.String(length=4096), nullable=True),
    )
    op.add_column(
        "character_references",
        sa.Column("media_type", sa.String(length=120), nullable=True),
    )
    op.execute(
        "UPDATE character_references SET approval_status = 'approved' WHERE approved = 1"
    )


def downgrade() -> None:
    op.drop_column("character_references", "media_type")
    op.drop_column("character_references", "thumbnail_path")
    op.drop_column("character_references", "approval_status")
