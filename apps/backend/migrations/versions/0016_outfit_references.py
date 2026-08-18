"""Store uploaded outfit reference images and resolved job source paths."""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "0016_outfit_references"
down_revision: str | None = "0015_generation_recipe"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("outfits", sa.Column("reference_path", sa.String(length=4096), nullable=True))
    op.add_column("outfits", sa.Column("reference_media_type", sa.String(length=120), nullable=True))
    op.add_column("generation_jobs", sa.Column("outfit_reference_path", sa.String(length=4096), nullable=True))


def downgrade() -> None:
    op.drop_column("generation_jobs", "outfit_reference_path")
    op.drop_column("outfits", "reference_media_type")
    op.drop_column("outfits", "reference_path")