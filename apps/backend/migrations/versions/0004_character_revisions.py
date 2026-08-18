"""Add character revision snapshots."""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "0004_character_revisions"
down_revision: str | None = "0003_reference_review_and_thumbnails"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "character_revisions",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("character_id", sa.String(length=32), nullable=False),
        sa.Column("revision_number", sa.Integer(), nullable=False),
        sa.Column("canonical_reference_id", sa.String(length=32), nullable=True),
        sa.Column("snapshot_json", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["character_id"], ["characters.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_character_revisions_character_id",
        "character_revisions",
        ["character_id"],
    )
    op.create_index(
        "uq_character_revisions_character_number",
        "character_revisions",
        ["character_id", "revision_number"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("uq_character_revisions_character_number", table_name="character_revisions")
    op.drop_index("ix_character_revisions_character_id", table_name="character_revisions")
    op.drop_table("character_revisions")
