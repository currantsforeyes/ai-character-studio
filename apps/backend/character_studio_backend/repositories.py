"""Repository boundaries and SQLAlchemy-backed implementations."""

from dataclasses import dataclass
import json
from datetime import datetime, timezone
from typing import List, Protocol
from uuid import uuid4

from sqlalchemy.orm import Session, selectinload, sessionmaker

from .db.models import (
    Character as CharacterModel,
    CharacterReference as ReferenceModel,
    CharacterRevision as RevisionModel,
    Look as LookModel,
    Outfit as OutfitModel,
    GeneratedAsset as AssetModel,
    GenerationJob as JobModel,
)
from .schemas import GenerationRequest, JobStatus, ReferenceApprovalStatus, ReviewStatus

SessionFactory = sessionmaker[Session]


def _decode_list(value: str) -> list[str]:
    try:
        decoded = json.loads(value)
    except json.JSONDecodeError:
        return []
    return [str(item) for item in decoded] if isinstance(decoded, list) else []

def utc_now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class CharacterRecord:
    id: str
    name: str
    description: str
    created_at: datetime


@dataclass
class ReferenceRecord:
    id: str
    character_id: str
    source_path: str
    label: str
    approved: bool
    created_at: datetime
    approval_status: ReferenceApprovalStatus
    thumbnail_path: str | None
    media_type: str | None


@dataclass
class RevisionRecord:
    id: str
    character_id: str
    revision_number: int
    canonical_reference_id: str | None
    snapshot_json: str
    created_at: datetime

@dataclass
class LookRecord:
    id: str
    character_id: str
    name: str
    description: str
    hair: str
    makeup: str
    styling_notes: str
    prompt_fragments: list[str]
    negative_constraints: list[str]
    default_outfit_id: str | None
    created_at: datetime


@dataclass
class OutfitRecord:
    id: str
    character_id: str
    name: str
    description: str
    prompt_fragments: list[str]
    negative_constraints: list[str]
    tags: list[str]
    reference_path: str | None
    reference_media_type: str | None
    created_at: datetime


@dataclass
class AssetRecord:
    id: str
    preview_path: str
    manifest_path: str
    seed: int
    review_status: ReviewStatus = ReviewStatus.PENDING
    reviewed_at: datetime | None = None


@dataclass
class JobRecord:
    id: str
    request: GenerationRequest
    status: JobStatus
    progress: int
    message: str
    created_at: datetime
    updated_at: datetime
    asset: AssetRecord | None = None
    error: str | None = None


class CharacterRepository(Protocol):
    def create(self, name: str, description: str) -> CharacterRecord: ...

    def get(self, character_id: str) -> CharacterRecord | None: ...

    def list(self) -> list[CharacterRecord]: ...


class ReferenceRepository(Protocol):
    def create(self, character_id: str, source_path: str, label: str, approved: bool = False, approval_status: ReferenceApprovalStatus = ReferenceApprovalStatus.PENDING, thumbnail_path: str | None = None, media_type: str | None = None) -> ReferenceRecord: ...

    def list_for_character(self, character_id: str) -> list[ReferenceRecord]: ...
    def clear_canonical(self, character_id: str) -> None: ...
    def set_canonical(self, character_id: str, reference_id: str) -> ReferenceRecord | None: ...
    def review_reference(self, character_id: str, reference_id: str, status: ReferenceApprovalStatus) -> ReferenceRecord | None: ...
    def set_thumbnail(self, reference_id: str, thumbnail_path: str, media_type: str) -> ReferenceRecord | None: ...


class RevisionRepository(Protocol):
    def create(self, character_id: str, canonical_reference_id: str | None, snapshot_json: str) -> RevisionRecord: ...

    def get(self, character_id: str, revision_id: str) -> RevisionRecord | None: ...
    def list_for_character(self, character_id: str) -> list[RevisionRecord]: ...

class LookRepository(Protocol):
    def create(
        self,
        character_id: str,
        name: str,
        description: str,
        hair: str,
        makeup: str,
        styling_notes: str,
        prompt_fragments: list[str],
        negative_constraints: list[str],
        default_outfit_id: str | None,
    ) -> LookRecord: ...

    def list_for_character(self, character_id: str) -> list[LookRecord]: ...


class OutfitRepository(Protocol):
    def create(
        self,
        character_id: str,
        name: str,
        description: str,
        prompt_fragments: list[str],
        negative_constraints: list[str],
        tags: list[str],
        reference_path: str | None = None,
        reference_media_type: str | None = None,
    ) -> OutfitRecord: ...

    def list_for_character(self, character_id: str) -> list[OutfitRecord]: ...


class JobRepository(Protocol):
    def create(self, request: GenerationRequest) -> JobRecord: ...

    def get(self, job_id: str) -> JobRecord | None: ...
    def list(self, limit: int | None = None, offset: int = 0) -> list[JobRecord]: ...
    def list_completed(self, limit: int | None = None, offset: int = 0) -> List[JobRecord]: ...

    def update(
        self,
        job_id: str,
        status: JobStatus,
        progress: int,
        message: str,
        error: str | None = None,
    ) -> JobRecord: ...

    def set_asset(self, job_id: str, asset: AssetRecord) -> JobRecord: ...
    def review_asset(self, job_id: str, status: ReviewStatus) -> JobRecord: ...


class SqlAlchemyCharacterRepository:
    def __init__(self, session_factory: SessionFactory) -> None:
        self._session_factory = session_factory

    def create(self, name: str, description: str) -> CharacterRecord:
        model = CharacterModel(
            id=uuid4().hex,
            name=name,
            description=description,
            created_at=utc_now(),
        )
        with self._session_factory() as session:
            session.add(model)
            session.commit()
            session.refresh(model)
            return self._to_record(model)

    def get(self, character_id: str) -> CharacterRecord | None:
        with self._session_factory() as session:
            model = session.get(CharacterModel, character_id)
            return self._to_record(model) if model else None

    def list(self) -> list[CharacterRecord]:
        with self._session_factory() as session:
            models = session.query(CharacterModel).order_by(CharacterModel.created_at).all()
            return [self._to_record(model) for model in models]

    @staticmethod
    def _to_record(model: CharacterModel) -> CharacterRecord:
        return CharacterRecord(model.id, model.name, model.description, model.created_at)


class SqlAlchemyReferenceRepository:
    def __init__(self, session_factory: SessionFactory) -> None:
        self._session_factory = session_factory

    def create(self, character_id: str, source_path: str, label: str, approved: bool = False, approval_status: ReferenceApprovalStatus = ReferenceApprovalStatus.PENDING, thumbnail_path: str | None = None, media_type: str | None = None) -> ReferenceRecord:
        model = ReferenceModel(
            id=uuid4().hex,
            character_id=character_id,
            source_path=source_path,
            label=label,
            approved=approved,
            approval_status=(ReferenceApprovalStatus.APPROVED if approved else approval_status).value,
            thumbnail_path=thumbnail_path,
            media_type=media_type,
            created_at=utc_now(),
        )
        with self._session_factory() as session:
            session.add(model)
            session.commit()
            session.refresh(model)
            return self._to_record(model)

    def list_for_character(self, character_id: str) -> list[ReferenceRecord]:
        with self._session_factory() as session:
            models = (
                session.query(ReferenceModel)
                .filter(ReferenceModel.character_id == character_id)
                .order_by(ReferenceModel.created_at)
                .all()
            )
            return [self._to_record(model) for model in models]

    def set_canonical(self, character_id: str, reference_id: str) -> ReferenceRecord | None:
        with self._session_factory() as session:
            target = session.get(ReferenceModel, reference_id)
            if target is None or target.character_id != character_id:
                return None
            session.query(ReferenceModel).filter(
                ReferenceModel.character_id == character_id,
            ).update({ReferenceModel.approved: False, ReferenceModel.approval_status: ReferenceApprovalStatus.PENDING.value})
            target.approved = True
            target.approval_status = ReferenceApprovalStatus.APPROVED.value
            session.commit()
            session.refresh(target)
            return self._to_record(target)

    def review_reference(self, character_id: str, reference_id: str, status: ReferenceApprovalStatus) -> ReferenceRecord | None:
        with self._session_factory() as session:
            target = session.get(ReferenceModel, reference_id)
            if target is None or target.character_id != character_id:
                return None
            target.approval_status = status.value
            target.approved = status == ReferenceApprovalStatus.APPROVED
            session.commit()
            session.refresh(target)
            return self._to_record(target)

    def set_thumbnail(self, reference_id: str, thumbnail_path: str, media_type: str) -> ReferenceRecord | None:
        with self._session_factory() as session:
            target = session.get(ReferenceModel, reference_id)
            if target is None:
                return None
            target.thumbnail_path = thumbnail_path
            target.media_type = media_type
            session.commit()
            session.refresh(target)
            return self._to_record(target)

    @staticmethod
    def _to_record(model: ReferenceModel) -> ReferenceRecord:
        return ReferenceRecord(
            model.id,
            model.character_id,
            model.source_path,
            model.label,
            model.approved,
            model.created_at,
            ReferenceApprovalStatus(model.approval_status),
            model.thumbnail_path,
            model.media_type,
        )


class SqlAlchemyRevisionRepository:
    def __init__(self, session_factory: SessionFactory) -> None:
        self._session_factory = session_factory

    def create(
        self,
        character_id: str,
        canonical_reference_id: str | None,
        snapshot_json: str,
    ) -> RevisionRecord:
        with self._session_factory() as session:
            latest = (
                session.query(RevisionModel)
                .filter(RevisionModel.character_id == character_id)
                .order_by(RevisionModel.revision_number.desc())
                .first()
            )
            model = RevisionModel(
                id=uuid4().hex,
                character_id=character_id,
                revision_number=(latest.revision_number + 1) if latest else 1,
                canonical_reference_id=canonical_reference_id,
                snapshot_json=snapshot_json,
                created_at=utc_now(),
            )
            session.add(model)
            session.commit()
            session.refresh(model)
            return self._to_record(model)

    def get(self, character_id: str, revision_id: str) -> RevisionRecord | None:
        with self._session_factory() as session:
            model = session.get(RevisionModel, revision_id)
            if model is None or model.character_id != character_id:
                return None
            return self._to_record(model)

    def list_for_character(self, character_id: str) -> list[RevisionRecord]:
        with self._session_factory() as session:
            models = (
                session.query(RevisionModel)
                .filter(RevisionModel.character_id == character_id)
                .order_by(RevisionModel.revision_number.desc())
                .all()
            )
            return [self._to_record(model) for model in models]

    @staticmethod
    def _to_record(model: RevisionModel) -> RevisionRecord:
        return RevisionRecord(
            id=model.id,
            character_id=model.character_id,
            revision_number=model.revision_number,
            canonical_reference_id=model.canonical_reference_id,
            snapshot_json=model.snapshot_json,
            created_at=model.created_at,
        )


class SqlAlchemyOutfitRepository:
    def __init__(self, session_factory: SessionFactory) -> None:
        self._session_factory = session_factory

    def create(
        self,
        character_id: str,
        name: str,
        description: str,
        prompt_fragments: list[str],
        negative_constraints: list[str],
        tags: list[str],
        reference_path: str | None = None,
        reference_media_type: str | None = None,
    ) -> OutfitRecord:
        model = OutfitModel(
            id=uuid4().hex,
            character_id=character_id,
            name=name,
            description=description,
            prompt_fragments=json.dumps(prompt_fragments),
            negative_constraints=json.dumps(negative_constraints),
            tags=json.dumps(tags),
            reference_path=reference_path,
            reference_media_type=reference_media_type,
            created_at=utc_now(),
        )
        with self._session_factory() as session:
            session.add(model)
            session.commit()
            session.refresh(model)
            return self._to_record(model)

    def list_for_character(self, character_id: str) -> list[OutfitRecord]:
        with self._session_factory() as session:
            models = (
                session.query(OutfitModel)
                .filter(OutfitModel.character_id == character_id)
                .order_by(OutfitModel.created_at)
                .all()
            )
            return [self._to_record(model) for model in models]

    @staticmethod
    def _to_record(model: OutfitModel) -> OutfitRecord:
        return OutfitRecord(
            id=model.id,
            character_id=model.character_id,
            name=model.name,
            description=model.description,
            prompt_fragments=_decode_list(model.prompt_fragments),
            negative_constraints=_decode_list(model.negative_constraints),
            tags=_decode_list(model.tags),
            reference_path=model.reference_path,
            reference_media_type=model.reference_media_type,
            created_at=model.created_at,
        )


class SqlAlchemyLookRepository:
    def __init__(self, session_factory: SessionFactory) -> None:
        self._session_factory = session_factory

    def create(
        self,
        character_id: str,
        name: str,
        description: str,
        hair: str,
        makeup: str,
        styling_notes: str,
        prompt_fragments: list[str],
        negative_constraints: list[str],
        default_outfit_id: str | None,
    ) -> LookRecord:
        model = LookModel(
            id=uuid4().hex,
            character_id=character_id,
            name=name,
            description=description,
            hair=hair,
            makeup=makeup,
            styling_notes=styling_notes,
            prompt_fragments=json.dumps(prompt_fragments),
            negative_constraints=json.dumps(negative_constraints),
            default_outfit_id=default_outfit_id,
            created_at=utc_now(),
        )
        with self._session_factory() as session:
            session.add(model)
            session.commit()
            session.refresh(model)
            return self._to_record(model)

    def list_for_character(self, character_id: str) -> list[LookRecord]:
        with self._session_factory() as session:
            models = (
                session.query(LookModel)
                .filter(LookModel.character_id == character_id)
                .order_by(LookModel.created_at)
                .all()
            )
            return [self._to_record(model) for model in models]

    @staticmethod
    def _to_record(model: LookModel) -> LookRecord:
        return LookRecord(
            id=model.id,
            character_id=model.character_id,
            name=model.name,
            description=model.description,
            hair=model.hair,
            makeup=model.makeup,
            styling_notes=model.styling_notes,
            prompt_fragments=_decode_list(model.prompt_fragments),
            negative_constraints=_decode_list(model.negative_constraints),
            default_outfit_id=model.default_outfit_id,
            created_at=model.created_at,
        )


class SqlAlchemyJobRepository:
    def __init__(self, session_factory: SessionFactory) -> None:
        self._session_factory = session_factory

    def create(self, request: GenerationRequest) -> JobRecord:
        now = utc_now()
        model = JobModel(
            id=uuid4().hex,
            character_id=request.character_id,
            model_id=request.model_id,
            prompt=request.prompt,
            template=request.template,
            recipe_id=request.recipe_id,
            preset_ids=json.dumps(request.preset_ids),
            look_id=request.look_id,
            outfit_id=request.outfit_id,
            reference_id=request.reference_id,
            outfit_reference_path=request.outfit_reference_path,
            identity_strength=request.identity_strength,
            identity_adapter_id=request.identity_adapter_id,
            identity_revision_id=request.identity_revision_id,
            identity_reference_ids=json.dumps(request.identity_reference_ids),
            identity_reference_paths=json.dumps(request.identity_reference_paths),
            aspect_ratio=request.aspect_ratio,
            quality_profile=request.quality_profile,
            steps=request.steps,
            sampler=request.sampler,
            size_profile=request.size_profile,
            lora_path=request.lora_path,
            lora_scale=request.lora_scale,
            seed=request.seed,
            status=JobStatus.QUEUED.value,
            progress=0,
            message="Queued",
            created_at=now,
            updated_at=now,
        )
        with self._session_factory() as session:
            session.add(model)
            session.commit()
            session.refresh(model)
            return self._to_record(model)

    def get(self, job_id: str) -> JobRecord | None:
        with self._session_factory() as session:
            model = session.get(JobModel, job_id)
            return self._to_record(model) if model else None

    def list(self, limit: int | None = None, offset: int = 0) -> list[JobRecord]:
        with self._session_factory() as session:
            query = (
                session.query(JobModel)
                .options(selectinload(JobModel.asset))
                .order_by(JobModel.updated_at.desc())
                .offset(offset)
            )
            if limit is not None:
                query = query.limit(limit)
            return [self._to_record(model) for model in query.all()]

    def list_completed(self, limit: int | None = None, offset: int = 0) -> List[JobRecord]:
        with self._session_factory() as session:
            query = (
                session.query(JobModel)
                .options(selectinload(JobModel.asset))
                .filter(JobModel.status == JobStatus.COMPLETE.value, JobModel.asset.has())
                .order_by(JobModel.updated_at.desc())
                .offset(offset)
            )
            if limit is not None:
                query = query.limit(limit)
            return [self._to_record(model) for model in query.all()]

    def update(
        self,
        job_id: str,
        status: JobStatus,
        progress: int,
        message: str,
        error: str | None = None,
    ) -> JobRecord:
        with self._session_factory() as session:
            model = session.get(JobModel, job_id)
            if model is None:
                raise KeyError(job_id)
            model.status = status.value
            model.progress = progress
            model.message = message
            model.updated_at = utc_now()
            model.error = error
            session.commit()
            session.refresh(model)
            return self._to_record(model)

    def set_asset(self, job_id: str, asset: AssetRecord) -> JobRecord:
        with self._session_factory() as session:
            model = session.get(JobModel, job_id)
            if model is None:
                raise KeyError(job_id)
            model.asset = AssetModel(
                id=asset.id,
                job_id=job_id,
                preview_path=asset.preview_path,
                manifest_path=asset.manifest_path,
                seed=asset.seed,
                review_status=ReviewStatus.PENDING.value,
                reviewed_at=None,
            )
            session.commit()
            session.refresh(model)
            return self._to_record(model)

    def review_asset(self, job_id: str, status: ReviewStatus) -> JobRecord:
        with self._session_factory() as session:
            model = session.get(JobModel, job_id)
            if model is None or model.asset is None:
                raise KeyError(job_id)
            model.asset.review_status = status.value
            model.asset.reviewed_at = utc_now()
            session.commit()
            session.refresh(model)
            return self._to_record(model)

    @staticmethod
    def _to_record(model: JobModel) -> JobRecord:
        asset = None
        if model.asset is not None:
            asset = AssetRecord(
                model.asset.id,
                model.asset.preview_path,
                model.asset.manifest_path,
                model.asset.seed,
                ReviewStatus(model.asset.review_status),
                model.asset.reviewed_at,
            )
        return JobRecord(
            id=model.id,
            request=GenerationRequest(
                character_id=model.character_id,
                model_id=model.model_id,
                prompt=model.prompt,
                template=model.template,
                recipe_id=model.recipe_id,
                preset_ids=_decode_list(model.preset_ids),
                look_id=model.look_id,
                outfit_id=model.outfit_id,
                reference_id=model.reference_id,
                outfit_reference_path=model.outfit_reference_path,
                identity_strength=model.identity_strength,
                identity_adapter_id=model.identity_adapter_id,
                identity_revision_id=model.identity_revision_id,
                identity_reference_ids=_decode_list(model.identity_reference_ids),
                identity_reference_paths=_decode_list(model.identity_reference_paths),
                aspect_ratio=model.aspect_ratio,
                quality_profile=model.quality_profile,
                steps=model.steps,
                sampler=model.sampler,
                size_profile=model.size_profile,
                lora_path=model.lora_path,
                lora_scale=model.lora_scale,
                seed=model.seed,
            ),
            status=JobStatus(model.status),
            progress=model.progress,
            message=model.message,
            created_at=model.created_at,
            updated_at=model.updated_at,
            asset=asset,
            error=model.error,
        )
