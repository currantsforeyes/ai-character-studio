"""Persist advanced sampler, sizing and LoRA generation controls."""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "0011_advanced_generation_controls"
down_revision: str | None = "0010_identity_generation_context"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("generation_jobs", sa.Column("steps", sa.Integer(), nullable=True))
    op.add_column("generation_jobs", sa.Column("sampler", sa.String(length=24), nullable=False, server_default="auto"))
    op.add_column("generation_jobs", sa.Column("size_profile", sa.String(length=16), nullable=False, server_default="auto"))
    op.add_column("generation_jobs", sa.Column("lora_path", sa.String(length=4096), nullable=True))
    op.add_column("generation_jobs", sa.Column("lora_scale", sa.Float(), nullable=False, server_default="0.8"))


def downgrade() -> None:
    op.drop_column("generation_jobs", "lora_scale")
    op.drop_column("generation_jobs", "lora_path")
    op.drop_column("generation_jobs", "size_profile")
    op.drop_column("generation_jobs", "sampler")
    op.drop_column("generation_jobs", "steps")