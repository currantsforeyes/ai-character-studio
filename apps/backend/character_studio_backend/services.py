"""Application services for characters, jobs and the mock provider."""

import base64
import binascii
import json
import asyncio
import logging
import mimetypes
import os
import secrets
from uuid import uuid4
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .catalog import get_catalog as build_catalog, resolve_preset_ids, resolve_recipe, rewrite_prompt, rewrite_recipe_prompt
from .db.database import create_session_factory, database_url_for
from .errors import AppError, NotFoundError
from .identity_adapters import NativeIdentityAdapter, ReferenceMetadataAdapter
from .logging_config import get_logger, log_event
from .resource_repositories import CollectionRecord, CollectionRepository, UserPresetRecord, UserPresetRepository, UserTemplateRecord, UserTemplateRepository
from .events import JobEventBroker, WorkerEvent
from .providers import GenerationProvider, MockGenerationProvider
from .repositories import (
    AssetRecord,
    CharacterRecord,
    JobRecord,
    ReferenceRecord,
    LookRecord,
    OutfitRecord,
    RevisionRecord,
    SessionFactory,
    SqlAlchemyCharacterRepository,
    SqlAlchemyJobRepository,
    SqlAlchemyReferenceRepository,
    SqlAlchemyLookRepository,
    SqlAlchemyOutfitRepository,
    SqlAlchemyRevisionRepository,
)
from .schemas import (
    AssetResponse,
    AssetReviewRequest,
    PromoteReferenceRequest,
    CharacterCreateRequest,
    CharacterRevisionResponse,
    LookCreateRequest,
    LookResponse,
    OutfitCreateRequest,
    OutfitResponse,
    CharacterResponse,
    CatalogResponse,
    CollectionCreateRequest,
    CollectionResponse,
    GenerationJobResponse,
    GenerationRequest,
    JobStatus,
    ReferenceCreateRequest,
    ReferenceApprovalStatus,
    ReferenceResponse,
    ReviewStatus,
    SaveJobTemplateRequest,
    StorageAuditResponse,
    UserPresetCreateRequest,
    UserPresetResponse,
    UserTemplateCreateRequest,
    UserTemplateResponse,
    UserTemplateUpdateRequest,
    IdentityConditioning,
)


TERMINAL_STATUSES = {JobStatus.COMPLETE, JobStatus.FAILED, JobStatus.CANCELLED, JobStatus.INTERRUPTED}
RETRYABLE_STATUSES = {JobStatus.FAILED, JobStatus.CANCELLED, JobStatus.INTERRUPTED}
STALE_JOB_AGE = timedelta(minutes=5)
DEFAULT_MAX_REFERENCE_IMAGE_BYTES = 50 * 1024 * 1024
SUPPORTED_IMAGE_MEDIA_TYPES = {"image/gif", "image/jpeg", "image/png", "image/webp"}
logger = get_logger("service")

def _reference_image_byte_limit() -> int:
    configured = os.environ.get("CHARACTER_STUDIO_MAX_REFERENCE_IMAGE_BYTES", "").strip()
    if not configured:
        return DEFAULT_MAX_REFERENCE_IMAGE_BYTES
    try:
        value = int(configured)
    except ValueError:
        return DEFAULT_MAX_REFERENCE_IMAGE_BYTES
    return value if value > 0 else DEFAULT_MAX_REFERENCE_IMAGE_BYTES


def _detected_image_media_type(content: bytes) -> str | None:
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if content.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if content.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    if len(content) >= 12 and content.startswith(b"RIFF") and content[8:12] == b"WEBP":
        return "image/webp"
    return None


class CharacterStudioService:
    def __init__(
        self,
        *,
        data_root: Path | None = None,
        database_url: str | None = None,
        provider: GenerationProvider | None = None,
    ) -> None:
        project_root = Path(__file__).resolve().parents[3]
        configured_root = os.environ.get("CHARACTER_STUDIO_DATA_DIR")
        self.data_root = data_root or Path(
            configured_root or project_root / ".character-studio-data"
        )
        self.data_root.mkdir(parents=True, exist_ok=True)
        self.database_url = database_url or database_url_for(self.data_root)
        self.session_factory: SessionFactory = create_session_factory(self.database_url)
        self.characters = SqlAlchemyCharacterRepository(self.session_factory)
        self.references = SqlAlchemyReferenceRepository(self.session_factory)
        self.revisions = SqlAlchemyRevisionRepository(self.session_factory)
        self.looks = SqlAlchemyLookRepository(self.session_factory)
        self.outfits = SqlAlchemyOutfitRepository(self.session_factory)
        self.jobs = SqlAlchemyJobRepository(self.session_factory)
        self.user_templates = UserTemplateRepository(self.session_factory)
        self.user_presets = UserPresetRepository(self.session_factory)
        self.collections = CollectionRepository(self.session_factory)
        self.provider = provider or MockGenerationProvider()
        self.events = JobEventBroker()
        self._tasks: dict[str, asyncio.Task[None]] = {}
        self.reconcile_jobs()
        log_event(logger, logging.INFO, "service_ready", database_url=self.database_url, provider=type(self.provider).__name__)

    def create_character(self, request: CharacterCreateRequest) -> CharacterResponse:
        record = self.characters.create(request.name.strip(), request.description.strip())
        return self._character_response(record)

    def list_characters(self) -> list[CharacterResponse]:
        return [self._character_response(record) for record in self.characters.list()]

    def create_outfit(
        self,
        character_id: str,
        request: OutfitCreateRequest,
    ) -> OutfitResponse:
        self._require_character(character_id)
        reference_path = None
        reference_media_type = None
        if request.reference_data:
            reference_path, reference_media_type = self._store_thumbnail(
                uuid4().hex,
                request.reference_data,
                folder="outfits",
            )
        record = self.outfits.create(
            character_id,
            request.name.strip(),
            request.description.strip(),
            [item.strip() for item in request.prompt_fragments if item.strip()],
            [item.strip() for item in request.negative_constraints if item.strip()],
            [item.strip() for item in request.tags if item.strip()],
            reference_path,
            reference_media_type,
        )
        return self._outfit_response(record)

    def list_outfits(self, character_id: str) -> list[OutfitResponse]:
        self._require_character(character_id)
        return [self._outfit_response(record) for record in self.outfits.list_for_character(character_id)]

    def get_outfit_reference(self, character_id: str, outfit_id: str) -> tuple[Path, str]:
        self._require_character(character_id)
        record = next((item for item in self.outfits.list_for_character(character_id) if item.id == outfit_id), None)
        if record is None:
            raise NotFoundError("outfit", outfit_id)
        if record.reference_path is None or not Path(record.reference_path).is_file():
            raise AppError("OUTFIT_REFERENCE_NOT_FOUND", "This outfit does not have an uploaded reference image.", status_code=404)
        return Path(record.reference_path), record.reference_media_type or "image/*"

    def create_look(
        self,
        character_id: str,
        request: LookCreateRequest,
    ) -> LookResponse:
        self._require_character(character_id)
        if request.default_outfit_id is not None:
            outfit = next(
                (
                    item
                    for item in self.outfits.list_for_character(character_id)
                    if item.id == request.default_outfit_id
                ),
                None,
            )
            if outfit is None:
                raise AppError(
                    "OUTFIT_NOT_FOUND",
                    "The selected default outfit does not belong to this character.",
                    status_code=422,
                )
        record = self.looks.create(
            character_id,
            request.name.strip(),
            request.description.strip(),
            request.hair.strip(),
            request.makeup.strip(),
            request.styling_notes.strip(),
            [item.strip() for item in request.prompt_fragments if item.strip()],
            [item.strip() for item in request.negative_constraints if item.strip()],
            request.default_outfit_id,
        )
        return self._look_response(record)

    def list_looks(self, character_id: str) -> list[LookResponse]:
        self._require_character(character_id)
        return [self._look_response(record) for record in self.looks.list_for_character(character_id)]
    def create_reference(
        self,
        character_id: str,
        request: ReferenceCreateRequest,
    ) -> ReferenceResponse:
        self._require_character(character_id)
        source_path = request.source_path.strip()
        stored_upload: tuple[str, str] | None = None
        if request.thumbnail_data and not source_path:
            stored_upload = self._store_thumbnail(uuid4().hex, request.thumbnail_data)
            source_path = stored_upload[0]
        if not source_path:
            raise AppError(
                "REFERENCE_SOURCE_REQUIRED",
                "Upload an image or enter a local source path for this reference.",
                status_code=422,
            )
        record = self.references.create(
            character_id,
            source_path,
            request.label.strip(),
        )
        if request.thumbnail_data:
            thumbnail_path, media_type = stored_upload or self._store_thumbnail(record.id, request.thumbnail_data)
            updated = self.references.set_thumbnail(record.id, thumbnail_path, media_type)
            if updated is not None:
                record = updated
        else:
            preview = self._store_source_preview(record.id, source_path)
            if preview is not None:
                preview_path, media_type = preview
                updated = self.references.set_thumbnail(record.id, preview_path, media_type)
                if updated is not None:
                    record = updated
        return self._reference_response(record)

    def list_references(self, character_id: str) -> list[ReferenceResponse]:
        self._require_character(character_id)
        return [
            self._reference_response(record)
            for record in self.references.list_for_character(character_id)
        ]

    def review_reference(
        self,
        character_id: str,
        reference_id: str,
        status: ReferenceApprovalStatus,
    ) -> ReferenceResponse:
        self._require_character(character_id)
        if status == ReferenceApprovalStatus.APPROVED:
            return self.set_canonical_reference(character_id, reference_id)

        previous_canonical = self._current_canonical_reference_id(character_id)
        record = self.references.review_reference(character_id, reference_id, status)
        if record is None:
            raise NotFoundError("reference", reference_id)
        if previous_canonical == reference_id:
            self.revisions.create(
                character_id,
                None,
                json.dumps({"canonical_reference_id": None}),
            )
        return self._reference_response(record)

    def set_canonical_reference(self, character_id: str, reference_id: str) -> ReferenceResponse:
        self._require_character(character_id)
        previous_canonical = self._current_canonical_reference_id(character_id)
        record = self.references.set_canonical(character_id, reference_id)
        if record is None:
            raise NotFoundError("reference", reference_id)
        if previous_canonical != record.id:
            self.revisions.create(
                character_id,
                record.id,
                json.dumps({"canonical_reference_id": record.id}),
            )
        return self._reference_response(record)

    def list_revisions(self, character_id: str) -> list[CharacterRevisionResponse]:
        self._require_character(character_id)
        current_canonical = self._current_canonical_reference_id(character_id)
        return [
            self._revision_response(record, current_canonical)
            for record in self.revisions.list_for_character(character_id)
        ]

    def restore_revision(
        self,
        character_id: str,
        revision_id: str,
    ) -> CharacterRevisionResponse:
        self._require_character(character_id)
        revision = self.revisions.get(character_id, revision_id)
        if revision is None:
            raise NotFoundError("revision", revision_id)

        if revision.canonical_reference_id is None:
            previous_canonical = self._current_canonical_reference_id(character_id)
            self.references.clear_canonical(character_id)
            if previous_canonical is not None:
                self.revisions.create(
                    character_id,
                    None,
                    json.dumps({"canonical_reference_id": None}),
                )
        else:
            reference = next(
                (
                    item
                    for item in self.references.list_for_character(character_id)
                    if item.id == revision.canonical_reference_id
                ),
                None,
            )
            if reference is None:
                raise AppError(
                    "REVISION_REFERENCE_MISSING",
                    "The reference captured by this revision is no longer available.",
                    status_code=409,
                )
            self.set_canonical_reference(character_id, reference.id)

        latest = self.revisions.list_for_character(character_id)
        current_canonical = self._current_canonical_reference_id(character_id)
        return self._revision_response(latest[0] if latest else revision, current_canonical)

    def _current_canonical_reference_id(self, character_id: str) -> str | None:
        """Prefer the saved canonical reference, then fall back to any usable image."""
        references = self.references.list_for_character(character_id)
        return next(
            (record.id for record in references if record.approved),
            next(
                (record.id for record in references if self._reference_preview(record) is not None),
                None,
            ),
        )

    def _current_generation_reference_id(self, character_id: str) -> str | None:
        """Prefer an approved usable image, then any usable uploaded image."""
        references = self.references.list_for_character(character_id)
        return next(
            (
                record.id
                for record in references
                if record.approved and self._reference_preview(record) is not None
            ),
            next(
                (record.id for record in references if self._reference_preview(record) is not None),
                None,
            ),
        )
    def _revision_response(
        self,
        record: RevisionRecord,
        current_canonical: str | None,
    ) -> CharacterRevisionResponse:
        label = next(
            (
                reference.label
                for reference in self.references.list_for_character(record.character_id)
                if reference.id == record.canonical_reference_id
            ),
            None,
        )
        return CharacterRevisionResponse(
            id=record.id,
            character_id=record.character_id,
            revision_number=record.revision_number,
            canonical_reference_id=record.canonical_reference_id,
            canonical_reference_label=label,
            created_at=record.created_at,
            is_current=record.canonical_reference_id == current_canonical,
        )

    def _store_thumbnail(self, reference_id: str, thumbnail_data: str, folder: str = "references") -> tuple[str, str]:
        if not thumbnail_data.startswith("data:image/") or "," not in thumbnail_data:
            raise AppError(
                "INVALID_THUMBNAIL",
                "Reference thumbnails must be image data from a local file.",
                status_code=422,
            )
        header, encoded = thumbnail_data.split(",", 1)
        header_parts = header[5:].split(";")
        media_type = header_parts[0].lower()
        parameters = {part.lower() for part in header_parts[1:]}
        if media_type not in SUPPORTED_IMAGE_MEDIA_TYPES or "base64" not in parameters:
            raise AppError(
                "INVALID_THUMBNAIL",
                "Reference images must be base64-encoded PNG, JPEG, WebP, or GIF data.",
                status_code=422,
            )

        byte_limit = _reference_image_byte_limit()
        encoded_limit = 4 * ((byte_limit + 2) // 3)
        if len(encoded) > encoded_limit:
            raise AppError(
                "REFERENCE_IMAGE_TOO_LARGE",
                f"Reference images cannot exceed {byte_limit} bytes.",
                status_code=413,
            )
        try:
            content = base64.b64decode(encoded, validate=True)
        except (ValueError, binascii.Error) as exc:
            raise AppError(
                "INVALID_THUMBNAIL",
                "The selected reference thumbnail could not be decoded.",
                status_code=422,
            ) from exc
        if len(content) > byte_limit:
            raise AppError(
                "REFERENCE_IMAGE_TOO_LARGE",
                f"Reference images cannot exceed {byte_limit} bytes.",
                status_code=413,
            )
        detected_media_type = _detected_image_media_type(content)
        if detected_media_type is None or detected_media_type != media_type:
            raise AppError(
                "INVALID_THUMBNAIL",
                "The uploaded data does not match its declared image type.",
                status_code=422,
            )
        return self._store_image_bytes(reference_id, content, media_type, folder)

    @staticmethod
    def _source_image_info(source_path: str) -> tuple[Path, str] | None:
        path = Path(source_path).expanduser()
        if not path.is_file():
            return None
        media_type = mimetypes.guess_type(path.name)[0]
        if media_type not in {"image/jpeg", "image/png", "image/webp", "image/gif"}:
            return None
        return path, media_type

    def _store_source_preview(self, reference_id: str, source_path: str) -> tuple[str, str] | None:
        source = self._source_image_info(source_path)
        if source is None:
            return None
        path, media_type = source
        try:
            content = path.read_bytes()
        except OSError:
            return None


        return self._store_image_bytes(reference_id, content, media_type)

    def _reference_preview(self, record: ReferenceRecord) -> tuple[Path, str] | None:
        if record.thumbnail_path:
            thumbnail = Path(record.thumbnail_path)
            if thumbnail.is_file():
                return thumbnail, record.media_type or mimetypes.guess_type(thumbnail.name)[0] or "image/*"
        return self._source_image_info(record.source_path)
    def _store_image_bytes(self, reference_id: str, content: bytes, media_type: str, folder: str = "references") -> tuple[str, str]:


        extension = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp", "image/gif": ".gif"}.get(media_type, ".img")
        thumbnail_root = self.data_root / folder
        thumbnail_root.mkdir(parents=True, exist_ok=True)
        thumbnail_path = thumbnail_root / f"{reference_id}{extension}"
        thumbnail_path.write_bytes(content)
        return str(thumbnail_path), media_type

    def get_reference_thumbnail(self, character_id: str, reference_id: str) -> tuple[Path, str]:
        self._require_character(character_id)
        record = next(
            (item for item in self.references.list_for_character(character_id) if item.id == reference_id),
            None,
        )
        if record is None:
            raise NotFoundError("reference", reference_id)
        preview = self._reference_preview(record)
        if preview is None:
            raise AppError(
                "THUMBNAIL_NOT_FOUND",
                "This reference does not have an accessible image.",
                status_code=404,
            )
        return preview
    async def submit_generation(self, request: GenerationRequest) -> GenerationJobResponse:
        try:
            recipe = resolve_recipe(request.recipe_id)
        except ValueError as exc:
            raise AppError("UNKNOWN_RECIPE", str(exc), status_code=422) from exc

        recipe_preset_ids = [*request.preset_ids, *(recipe.preset_ids if recipe else [])]
        recipe_updates = {}
        if recipe is not None:
            recipe_updates["template"] = recipe.template_id
            if request.aspect_ratio == "1:1":
                recipe_updates["aspect_ratio"] = recipe.default_aspect_ratio
            if request.quality_profile == "fast":
                recipe_updates["quality_profile"] = recipe.default_quality_profile
        request = request.model_copy(update=recipe_updates)
        try:
            resolved_presets = resolve_preset_ids(recipe_preset_ids, self._user_preset_manifests())
        except ValueError as exc:
            raise AppError("UNKNOWN_PRESET", str(exc), status_code=422) from exc
        request = request.model_copy(
            update={
                "recipe_id": recipe.id if recipe else None,
                "preset_ids": [preset.id for preset in resolved_presets],
                "prompt": rewrite_recipe_prompt(rewrite_prompt(request.prompt, resolved_presets), recipe),
            }
        )
        character = self._require_character(request.character_id)
        request = self._bind_identity_context(request, character)
        self._validate_generation_context(request)
        if request.seed is None:
            request = request.model_copy(update={"seed": secrets.randbelow(2_147_483_647) + 1})
        if request.outfit_id is not None:
            outfit = next(item for item in self.outfits.list_for_character(request.character_id) if item.id == request.outfit_id)
            request = request.model_copy(update={"outfit_reference_path": outfit.reference_path})
        job = self.jobs.create(request)
        log_event(logger, logging.INFO, "job_submitted", job_id=job.id, character_id=job.request.character_id, model_id=job.request.model_id or "auto")
        await self._publish(job)
        task = asyncio.create_task(self._run_job(job.id, character))
        self._tasks[job.id] = task
        task.add_done_callback(lambda _: self._tasks.pop(job.id, None))
        return self._job_response(job)

    def get_catalog(self) -> CatalogResponse:
        return build_catalog(self._user_preset_manifests())

    def list_user_templates(self, character_id: str | None = None) -> list[UserTemplateResponse]:
        records = self.user_templates.list()
        if character_id is not None:
            records = [item for item in records if item.scope == "global" or item.character_id == character_id]
        return [self._user_template_response(item) for item in records]

    def create_user_template(self, request: UserTemplateCreateRequest) -> UserTemplateResponse:
        character_id = self._validate_template_scope(request.scope, request.character_id)
        self._validate_template_inputs(request.template, request.preset_ids)
        record = self.user_templates.create(request.name.strip(), request.description.strip(), request.scope, character_id, request.template, request.prompt.strip(), request.preset_ids)
        return self._user_template_response(record)

    def save_job_as_template(self, job_id: str, request: SaveJobTemplateRequest) -> UserTemplateResponse:
        job = self._require_job(job_id)
        if job.status != JobStatus.COMPLETE or job.asset is None:
            raise AppError("TEMPLATE_SOURCE_NOT_READY", "Only a completed generation can be saved as a template.", status_code=409)
        character_id = self._validate_template_scope(request.scope, request.character_id or job.request.character_id)
        record = self.user_templates.create(request.name.strip(), request.description.strip(), request.scope, character_id, job.request.template, job.request.prompt, job.request.preset_ids)
        return self._user_template_response(record)

    def update_user_template(self, template_id: str, request: UserTemplateUpdateRequest) -> UserTemplateResponse:
        current = self.user_templates.get(template_id)
        if current is None:
            raise NotFoundError("user template", template_id)
        values = request.model_dump(exclude_unset=True)
        scope = values.get("scope", current.scope)
        character_id = values.get("character_id", current.character_id)
        if scope == "global":
            character_id = None
        character_id = self._validate_template_scope(scope, character_id)
        values["scope"] = scope
        values["character_id"] = character_id
        if "template" in values or "preset_ids" in values:
            self._validate_template_inputs(values.get("template", current.template), values.get("preset_ids", current.preset_ids))
        record = self.user_templates.update(template_id, **values)
        if record is None:
            raise NotFoundError("user template", template_id)
        return self._user_template_response(record)

    def list_user_presets(self) -> list[UserPresetResponse]:
        return [self._user_preset_response(item) for item in self.user_presets.list()]

    def create_user_preset(self, request: UserPresetCreateRequest) -> UserPresetResponse:
        record = self.user_presets.create(request.name.strip(), request.description.strip(), request.category.strip(), request.conflict_group.strip() if request.conflict_group else None, [item.strip() for item in request.tags if item.strip()], {key.strip(): value.strip() for key, value in request.settings.items() if key.strip() and value.strip()})
        return self._user_preset_response(record)

    def list_collections(self) -> list[CollectionResponse]:
        return [self._collection_response(item) for item in self.collections.list()]

    def create_collection(self, request: CollectionCreateRequest) -> CollectionResponse:
        if request.character_id is not None:
            self._require_character(request.character_id)
        built_in_template_ids = {item.id for item in build_catalog().templates}
        available_template_ids = built_in_template_ids | {item.id for item in self.user_templates.list()}
        unknown_templates = [item for item in request.template_ids if item not in available_template_ids]
        if unknown_templates:
            raise AppError("UNKNOWN_TEMPLATE", f"Unknown template '{unknown_templates[0]}'.", status_code=422)
        try:
            self._resolve_presets(request.preset_ids)
        except ValueError as exc:
            raise AppError("UNKNOWN_PRESET", str(exc), status_code=422) from exc
        record = self.collections.create(request.name.strip(), request.description.strip(), request.character_id, request.template_ids, request.preset_ids)
        return self._collection_response(record)

    def _resolve_presets(self, preset_ids: list[str]):
        return resolve_preset_ids(preset_ids, self._user_preset_manifests())

    def _user_preset_manifests(self):
        from .schemas import PresetManifest
        return [PresetManifest(id=item.id, name=item.name, description=item.description, category=item.category, conflict_group=item.conflict_group, tags=item.tags, settings=item.settings, is_builtin=False) for item in self.user_presets.list()]

    def _validate_template_inputs(self, template: str, preset_ids: list[str]) -> None:
        if template not in {item.id for item in build_catalog().templates}:
            raise AppError("UNKNOWN_TEMPLATE", f"Unknown template '{template}'.", status_code=422)
        try:
            self._resolve_presets(preset_ids)
        except ValueError as exc:
            raise AppError("UNKNOWN_PRESET", str(exc), status_code=422) from exc

    def _validate_template_scope(self, scope: str, character_id: str | None) -> str | None:
        if scope == "character":
            if character_id is None:
                raise AppError("CHARACTER_SCOPE_REQUIRED", "A character-specific resource needs a character.", status_code=422)
            self._require_character(character_id)
            return character_id
        return None

    def get_job(self, job_id: str) -> GenerationJobResponse:
        self.reconcile_stale_jobs()
        return self._job_response(self._require_job(job_id))

    def list_jobs(self, limit: int = 100, offset: int = 0) -> list[GenerationJobResponse]:
        self.reconcile_stale_jobs()
        return [self._job_response(record) for record in self.jobs.list(limit=limit, offset=offset)]

    def list_library(self, limit: int = 100, offset: int = 0) -> list[GenerationJobResponse]:
        return [self._job_response(record) for record in self.jobs.list_completed(limit=limit, offset=offset)]

    def review_asset(
        self,
        job_id: str,
        request: AssetReviewRequest,
    ) -> GenerationJobResponse:
        job = self._require_job(job_id)
        if job.status != JobStatus.COMPLETE or job.asset is None:
            raise AppError(
                "ASSET_NOT_REVIEWABLE",
                "Only completed jobs with generated assets can be reviewed.",
                status_code=409,
            )
        updated = self.jobs.review_asset(job_id, request.status)
        return self._job_response(updated)

    def promote_to_reference(
        self,
        job_id: str,
        request: PromoteReferenceRequest,
    ) -> ReferenceResponse:
        job = self._require_job(job_id)
        if not request.confirm_canonical:
            raise AppError(
                "CANONICAL_CONFIRMATION_REQUIRED",
                "Confirm that this generated asset should become a canonical identity reference.",
                status_code=409,
            )
        if job.status != JobStatus.COMPLETE or job.asset is None:
            raise AppError(
                "ASSET_NOT_PROMOTABLE",
                "Only completed jobs with generated assets can become references.",
                status_code=409,
            )
        if job.asset.review_status != ReviewStatus.KEPT:
            raise AppError(
                "ASSET_MUST_BE_KEPT",
                "Keep the asset in the Library before promoting it to a reference.",
                status_code=409,
            )
        reference = self.references.create(
            job.request.character_id,
            job.asset.preview_path,
            "Generated canonical reference",
        )
        return self.set_canonical_reference(job.request.character_id, reference.id)

    async def retry_job(self, job_id: str) -> GenerationJobResponse:
        job = self._require_job(job_id)
        if job.status not in RETRYABLE_STATUSES:
            raise AppError(
                "JOB_NOT_RETRYABLE",
                "Only failed, cancelled or interrupted jobs can be retried.",
                status_code=409,
            )
        return await self.submit_generation(job.request)

    def reconcile_jobs(self) -> None:
        reconciled = 0
        for job in self.jobs.list():
            if job.status not in TERMINAL_STATUSES:
                reconciled += 1
                self.jobs.update(
                    job.id,
                    JobStatus.INTERRUPTED,
                    job.progress,
                    "Interrupted by backend restart",
                    error="The job stopped when the backend restarted. Retry it to continue.",
                )
        if reconciled:
            log_event(logger, logging.WARNING, "jobs_reconciled", count=reconciled, reason="backend_restart")

    def reconcile_stale_jobs(self) -> int:
        now = datetime.now(timezone.utc)
        reconciled = 0
        for job in self.jobs.list():
            if job.status in TERMINAL_STATUSES or job.id in self._tasks:
                continue
            updated_at = job.updated_at
            if updated_at.tzinfo is None:
                updated_at = updated_at.replace(tzinfo=timezone.utc)
            if now - updated_at <= STALE_JOB_AGE:
                continue
            reconciled += 1
            self.jobs.update(
                job.id,
                JobStatus.INTERRUPTED,
                job.progress,
                "Interrupted after stale worker state",
                error="The worker stopped responding. Retry this job to continue.",
            )
        if reconciled:
            log_event(logger, logging.WARNING, "jobs_reconciled", count=reconciled, reason="stale_worker_state")
        return reconciled
    async def cancel_job(self, job_id: str) -> GenerationJobResponse:
        job = self._require_job(job_id)
        if job.status in TERMINAL_STATUSES:
            return self._job_response(job)
        updated = self.jobs.update(
            job_id,
            JobStatus.CANCELLED,
            0,
            "Cancelled",
        )
        task = self._tasks.get(job_id)
        if task is not None:
            task.cancel()
        await self._publish(updated)
        return self._job_response(updated)

    async def _run_job(self, job_id: str, character: CharacterRecord) -> None:
        job = self._require_job(job_id)
        try:
            await self._update_job(job_id, JobStatus.PREPARING, 10, "Preparing mock generation")
            await asyncio.sleep(0.05)
            await self._update_job(
                job_id,
                JobStatus.GENERATING,
                35,
                "Generating deterministic preview",
            )
            asset = await self.provider.generate(
                job.request,
                character,
                job.id,
                self.data_root,
                self._identity_conditioning(job.request),
            )
            await self._update_job(
                job_id,
                JobStatus.POST_PROCESSING,
                85,
                "Writing generation manifest",
            )
            await asyncio.sleep(0.05)
            self.jobs.set_asset(job.id, asset)
            await self._update_job(job_id, JobStatus.COMPLETE, 100, "Generation complete")
        except asyncio.CancelledError:
            current = self.jobs.get(job_id)
            if current is not None and current.status != JobStatus.CANCELLED:
                await self._update_job(job_id, JobStatus.CANCELLED, 0, "Cancelled")
        except Exception as exc:  # pragma: no cover - defensive boundary
            current = self.jobs.get(job_id)
            progress = current.progress if current is not None else 0
            await self._update_job(
                job_id,
                JobStatus.FAILED,
                progress,
                "Generation failed",
                error=str(exc),
            )

    async def _update_job(
        self,
        job_id: str,
        status: JobStatus,
        progress: int,
        message: str,
        *,
        error: str | None = None,
    ) -> JobRecord:
        updated = self.jobs.update(job_id, status, progress, message, error)
        log_event(logger, logging.INFO, "job_status_changed", job_id=job_id, status=status.value, progress=progress)
        await self._publish(updated)
        return updated

    async def _publish(self, job: JobRecord) -> None:
        await self.events.publish(
            WorkerEvent(job.id, job.status, job.progress, job.message)
        )

    def _bind_identity_context(
        self,
        request: GenerationRequest,
        character: CharacterRecord,
    ) -> GenerationRequest:
        selected_reference_id = request.reference_id or self._current_generation_reference_id(character.id)
        if selected_reference_id is None:
            return request.model_copy(
                update={
                    "reference_id": None,
                    "identity_adapter_id": None,
                    "identity_revision_id": None,
                    "identity_reference_ids": [],
                    "identity_reference_paths": [],
                }
            )

        reference = next(
            (
                item
                for item in self.references.list_for_character(character.id)
                if item.id == selected_reference_id
            ),
            None,
        )
        if reference is None:
            raise AppError(
                "REFERENCE_NOT_FOUND",
                "The selected identity reference does not belong to this character.",
                status_code=422,
            )

        revision = next(
            (
                item
                for item in self.revisions.list_for_character(character.id)
                if item.canonical_reference_id == reference.id
            ),
            None,
        )
        adapter = NativeIdentityAdapter() if request.model_id == "native-image-placeholder" else ReferenceMetadataAdapter()
        if isinstance(adapter, NativeIdentityAdapter) and not adapter.ready():
            raise AppError("NATIVE_IDENTITY_NOT_CONFIGURED", adapter.readiness_message(), status_code=409)
        try:
            conditioning = adapter.prepare_conditioning(
                character,
                [reference],
                request.identity_strength,
                revision.id if revision is not None else None,
            )
        except ValueError as exc:
            raise AppError("IDENTITY_CONTEXT_INVALID", str(exc), status_code=422) from exc

        return request.model_copy(
            update={
                "reference_id": reference.id,
                "identity_adapter_id": conditioning.adapter_id,
                "identity_revision_id": conditioning.revision_id,
                "identity_reference_ids": conditioning.reference_ids,
                "identity_reference_paths": conditioning.reference_paths,
            }
        )

    @staticmethod
    def _identity_conditioning(request: GenerationRequest) -> IdentityConditioning | None:
        if not request.identity_adapter_id or not request.identity_reference_ids:
            return None
        return IdentityConditioning(
            adapter_id=request.identity_adapter_id,
            character_id=request.character_id,
            revision_id=request.identity_revision_id,
            reference_ids=request.identity_reference_ids,
            reference_paths=request.identity_reference_paths,
            strength=request.identity_strength,
            message="Selected reference identity context restored from the persisted generation request.",
        )
    def _validate_generation_context(self, request: GenerationRequest) -> None:
        self._require_character(request.character_id)
        if request.look_id is not None and not any(item.id == request.look_id for item in self.looks.list_for_character(request.character_id)):
            raise AppError("LOOK_NOT_FOUND", "The selected Look does not belong to this character.", status_code=422)
        if request.outfit_id is not None and not any(item.id == request.outfit_id for item in self.outfits.list_for_character(request.character_id)):
            raise AppError("OUTFIT_NOT_FOUND", "The selected Outfit does not belong to this character.", status_code=422)
        if request.reference_id is not None and not any(item.id == request.reference_id for item in self.references.list_for_character(request.character_id)):
            raise AppError("REFERENCE_NOT_FOUND", "The selected reference does not belong to this character.", status_code=422)

    def _require_character(self, character_id: str) -> CharacterRecord:
        record = self.characters.get(character_id)
        if record is None:
            raise NotFoundError("character", character_id)
        return record

    def _require_job(self, job_id: str) -> JobRecord:
        record = self.jobs.get(job_id)
        if record is None:
            raise NotFoundError("job", job_id)
        return record

    def _character_response(self, record: CharacterRecord) -> CharacterResponse:
        references = self.references.list_for_character(record.id)
        thumbnail_reference = next(
            (reference for reference in references if self._reference_preview(reference)),
            next((reference for reference in references if self._reference_preview(reference)), None),
        )
        return CharacterResponse(
            id=record.id,
            name=record.name,
            description=record.description,
            created_at=record.created_at,
            references_count=len(references),
            thumbnail_reference_id=thumbnail_reference.id if thumbnail_reference else None,
        )
    @staticmethod
    def _outfit_response(record: OutfitRecord) -> OutfitResponse:
        return OutfitResponse(
            id=record.id,
            character_id=record.character_id,
            name=record.name,
            description=record.description,
            prompt_fragments=record.prompt_fragments,
            negative_constraints=record.negative_constraints,
            tags=record.tags,
            reference_thumbnail_path=record.reference_path,
            reference_media_type=record.reference_media_type,
            created_at=record.created_at,
        )

    @staticmethod
    def _look_response(record: LookRecord) -> LookResponse:
        return LookResponse(
            id=record.id,
            character_id=record.character_id,
            name=record.name,
            description=record.description,
            hair=record.hair,
            makeup=record.makeup,
            styling_notes=record.styling_notes,
            prompt_fragments=record.prompt_fragments,
            negative_constraints=record.negative_constraints,
            default_outfit_id=record.default_outfit_id,
            created_at=record.created_at,
        )

    def _reference_response(self, record: ReferenceRecord) -> ReferenceResponse:
        preview = self._reference_preview(record)
        return ReferenceResponse(
            id=record.id,
            character_id=record.character_id,
            source_path=record.source_path,
            label=record.label,
            approved=record.approved,
            created_at=record.created_at,
            approval_status=record.approval_status,
            thumbnail_path=str(preview[0]) if preview else None,
            media_type=preview[1] if preview else record.media_type,
        )
    @staticmethod
    def _user_template_response(record: UserTemplateRecord) -> UserTemplateResponse:
        return UserTemplateResponse(id=record.id, name=record.name, description=record.description, scope=record.scope, character_id=record.character_id, template=record.template, prompt=record.prompt, preset_ids=record.preset_ids, created_at=record.created_at, updated_at=record.updated_at)

    @staticmethod
    def _user_preset_response(record: UserPresetRecord) -> UserPresetResponse:
        return UserPresetResponse(id=record.id, name=record.name, description=record.description, category=record.category, conflict_group=record.conflict_group, tags=record.tags, settings=record.settings, created_at=record.created_at, updated_at=record.updated_at)

    @staticmethod
    def _collection_response(record: CollectionRecord) -> CollectionResponse:
        return CollectionResponse(id=record.id, name=record.name, description=record.description, character_id=record.character_id, template_ids=record.template_ids, preset_ids=record.preset_ids, created_at=record.created_at, updated_at=record.updated_at)

    @staticmethod
    def _job_response(job: JobRecord) -> GenerationJobResponse:
        return GenerationJobResponse(
            id=job.id,
            character_id=job.request.character_id,
            model_id=job.request.model_id,
            prompt=job.request.prompt,
            template=job.request.template,
            recipe_id=job.request.recipe_id,
            preset_ids=job.request.preset_ids,
            look_id=job.request.look_id,
            outfit_id=job.request.outfit_id,
            reference_id=job.request.reference_id,
            outfit_reference_path=job.request.outfit_reference_path,
            identity_strength=job.request.identity_strength,
            identity_adapter_id=job.request.identity_adapter_id,
            identity_revision_id=job.request.identity_revision_id,
            identity_reference_ids=job.request.identity_reference_ids,
            aspect_ratio=job.request.aspect_ratio,
            quality_profile=job.request.quality_profile,
            steps=job.request.steps,
            sampler=job.request.sampler,
            size_profile=job.request.size_profile,
            lora_path=job.request.lora_path,
            lora_scale=job.request.lora_scale,
            seed=job.request.seed,
            status=job.status,
            progress=job.progress,
            message=job.message,
            created_at=job.created_at,
            updated_at=job.updated_at,
            asset=(
                AssetResponse(
                    id=job.asset.id,
                    preview_path=job.asset.preview_path,
                    manifest_path=job.asset.manifest_path,
                    seed=job.asset.seed,
                    review_status=job.asset.review_status,
                )
                if job.asset
                else None
            ),
            error=job.error,
        )

    def audit_storage(self) -> StorageAuditResponse:
        """Report missing tracked media and untracked files in managed media roots.

        This is intentionally read-only. External reference source paths and the
        model cache are not scanned because they are user-owned or may be shared
        with other applications.
        """
        data_root = self.data_root.resolve()
        tracked: set[Path] = set()
        missing: set[str] = set()

        def track(path_value: str | None) -> None:
            if not path_value:
                return
            path = Path(path_value).expanduser()
            if not path.is_absolute():
                path = data_root / path
            try:
                resolved = path.resolve()
                resolved.relative_to(data_root)
            except (OSError, ValueError):
                return
            tracked.add(resolved)
            if not resolved.is_file():
                missing.add(str(resolved))

        for character in self.characters.list():
            for reference in self.references.list_for_character(character.id):
                track(reference.thumbnail_path)
        for job in self.jobs.list():
            if job.asset is not None:
                track(job.asset.preview_path)
                track(job.asset.manifest_path)

        orphan_files: list[str] = []
        for root_name in ("references", "previews", "manifests"):
            root = data_root / root_name
            if not root.is_dir():
                continue
            for path in root.rglob("*"):
                if path.is_file() and path.resolve() not in tracked:
                    orphan_files.append(str(path.resolve()))

        missing_files = sorted(missing)
        orphan_files.sort()
        return StorageAuditResponse(
            data_root=str(data_root),
            checked_at=datetime.now(timezone.utc),
            healthy=not missing_files and not orphan_files,
            missing_files=missing_files,
            orphan_files=orphan_files,
        )