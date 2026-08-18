"""SQLAlchemy ORM models for the persisted character domain."""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Character(Base):
    __tablename__ = "characters"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    references: Mapped[list["CharacterReference"]] = relationship(
        back_populates="character",
        cascade="all, delete-orphan",
    )
    revisions: Mapped[list["CharacterRevision"]] = relationship(
        back_populates="character",
        cascade="all, delete-orphan",
    )
    looks: Mapped[list["Look"]] = relationship(
        back_populates="character",
        cascade="all, delete-orphan",
    )
    outfits: Mapped[list["Outfit"]] = relationship(
        back_populates="character",
        cascade="all, delete-orphan",
    )
    jobs: Mapped[list["GenerationJob"]] = relationship(
        back_populates="character",
        cascade="all, delete-orphan",
    )


class CharacterRevision(Base):
    __tablename__ = "character_revisions"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    character_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("characters.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    revision_number: Mapped[int] = mapped_column(Integer, nullable=False)
    canonical_reference_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    snapshot_json: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    character: Mapped[Character] = relationship(back_populates="revisions")

class Outfit(Base):
    __tablename__ = "outfits"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    character_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("characters.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    prompt_fragments: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    negative_constraints: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    tags: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    reference_path: Mapped[str | None] = mapped_column(String(4096), nullable=True)
    reference_media_type: Mapped[str | None] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    character: Mapped[Character] = relationship(back_populates="outfits")


class Look(Base):
    __tablename__ = "looks"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    character_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("characters.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    hair: Mapped[str] = mapped_column(Text, nullable=False, default="")
    makeup: Mapped[str] = mapped_column(Text, nullable=False, default="")
    styling_notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    prompt_fragments: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    negative_constraints: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    default_outfit_id: Mapped[str | None] = mapped_column(
        String(32),
        ForeignKey("outfits.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    character: Mapped[Character] = relationship(back_populates="looks")


class CharacterReference(Base):
    __tablename__ = "character_references"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    character_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("characters.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    source_path: Mapped[str] = mapped_column(String(4096), nullable=False)
    label: Mapped[str] = mapped_column(String(160), nullable=False)
    approved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    approval_status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    thumbnail_path: Mapped[str | None] = mapped_column(String(4096), nullable=True)
    media_type: Mapped[str | None] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    character: Mapped[Character] = relationship(back_populates="references")


class GenerationJob(Base):
    __tablename__ = "generation_jobs"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    character_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("characters.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    model_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    template: Mapped[str] = mapped_column(String(120), nullable=False)
    recipe_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    preset_ids: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    look_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    outfit_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    reference_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    outfit_reference_path: Mapped[str | None] = mapped_column(String(4096), nullable=True)
    identity_strength: Mapped[str] = mapped_column(String(16), nullable=False, default="balanced")
    identity_adapter_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    identity_revision_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    identity_reference_ids: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    identity_reference_paths: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    aspect_ratio: Mapped[str] = mapped_column(String(8), nullable=False, default="1:1")
    quality_profile: Mapped[str] = mapped_column(String(16), nullable=False, default="fast")
    steps: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sampler: Mapped[str] = mapped_column(String(24), nullable=False, default="auto")
    size_profile: Mapped[str] = mapped_column(String(16), nullable=False, default="auto")
    lora_path: Mapped[str | None] = mapped_column(String(4096), nullable=True)
    lora_scale: Mapped[float] = mapped_column(Float, nullable=False, default=0.8)
    seed: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    progress: Mapped[int] = mapped_column(Integer, nullable=False)
    message: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)

    character: Mapped[Character] = relationship(back_populates="jobs")
    asset: Mapped["GeneratedAsset | None"] = relationship(
        back_populates="job",
        cascade="all, delete-orphan",
        uselist=False,
    )


class GeneratedAsset(Base):
    __tablename__ = "generated_assets"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    job_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("generation_jobs.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    preview_path: Mapped[str] = mapped_column(String(4096), nullable=False)
    manifest_path: Mapped[str] = mapped_column(String(4096), nullable=False)
    seed: Mapped[int] = mapped_column(Integer, nullable=False)
    review_status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    job: Mapped[GenerationJob] = relationship(back_populates="asset")



class UserTemplate(Base):
    __tablename__ = "user_templates"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    scope: Mapped[str] = mapped_column(String(16), nullable=False, default="global")
    character_id: Mapped[str | None] = mapped_column(
        String(32), ForeignKey("characters.id", ondelete="SET NULL"), nullable=True, index=True
    )
    template: Mapped[str] = mapped_column(String(120), nullable=False)
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    preset_ids: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class UserPreset(Base):
    __tablename__ = "user_presets"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    category: Mapped[str] = mapped_column(String(80), nullable=False, default="Custom")
    conflict_group: Mapped[str | None] = mapped_column(String(80), nullable=True)
    tags: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    settings: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class Collection(Base):
    __tablename__ = "collections"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    character_id: Mapped[str | None] = mapped_column(
        String(32), ForeignKey("characters.id", ondelete="SET NULL"), nullable=True, index=True
    )
    template_ids: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    preset_ids: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)