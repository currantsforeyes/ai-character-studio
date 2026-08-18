"""Add character-owned looks and outfits."""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "0005_looks_and_outfits"
down_revision: str | None = "0004_character_revisions"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "outfits",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("character_id", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("prompt_fragments", sa.Text(), nullable=False),
        sa.Column("negative_constraints", sa.Text(), nullable=False),
        sa.Column("tags", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["character_id"], ["characters.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_outfits_character_id", "outfits", ["character_id"])

    op.create_table(
        "looks",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("character_id", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("hair", sa.Text(), nullable=False),
        sa.Column("makeup", sa.Text(), nullable=False),
        sa.Column("styling_notes", sa.Text(), nullable=False),
        sa.Column("prompt_fragments", sa.Text(), nullable=False),
        sa.Column("negative_constraints", sa.Text(), nullable=False),
        sa.Column("default_outfit_id", sa.String(length=32), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["character_id"], ["characters.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["default_outfit_id"], ["outfits.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_looks_character_id", "looks", ["character_id"])


def downgrade() -> None:
    op.drop_index("ix_looks_character_id", table_name="looks")
    op.drop_table("looks")
    op.drop_index("ix_outfits_character_id", table_name="outfits")
    op.drop_table("outfits")
