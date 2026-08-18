"""FastAPI application for the Character Studio mock foundation."""

from datetime import datetime, timezone
import logging
import mimetypes
import os
import secrets
from pathlib import Path

from fastapi import FastAPI, Query, Request, WebSocket, WebSocketDisconnect, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse

from .catalog import resolve_preset_ids
from .capabilities import CapabilityResolver
from .errors import AppError
from .hardware import HardwareDetector
from .identity_adapters import IdentityAdapterRegistry
from .logging_config import get_logger, log_event
from .model_adapters import ModelAdapterRegistry
from .model_artifacts import ModelArtifactError, ModelArtifactManager
from .model_registry import ModelRegistry
from .providers import MockGenerationProvider, WorkerGenerationProvider
from .runtime_registry import RuntimeRegistry
from .worker_manager import WorkerSupervisor
from .schemas import (
    AssetReviewRequest,
    PromoteReferenceRequest,
    PresetResolveRequest,
    PresetResolutionResponse,
    CapabilityResolveRequest,
    CapabilityResolutionResponse,
    CatalogResponse,
    CollectionCreateRequest,
    CollectionResponse,
    CharacterCreateRequest,
    CharacterRevisionResponse,
    LookCreateRequest,
    LookResponse,
    OutfitCreateRequest,
    OutfitResponse,
    CharacterResponse,
    ErrorDetail,
    ErrorResponse,
    GenerationJobResponse,
    GenerationRequest,
    HealthResponse,
    SessionResponse,
    HardwareResponse,
    IdentityAdapterRegistryResponse,
    ModelAdapterRegistryResponse,
    ModelRegistryResponse,
    ModelArtifactActionRequest,
    ModelArtifactActionResponse,
    ModelArtifactImportRequest,
    ModelArtifactManifest,
    ModelDownloadResponse,
    LoraCatalogResponse,
    ModelLifecycleResponse,
    ModelLoadRequest,
    RuntimeRegistryResponse,
    WorkerStartRequest,
    WorkerState,
    WorkerStatusResponse,
    ReferenceCreateRequest,
    ReferenceReviewRequest,
    ReferenceResponse,
    SaveJobTemplateRequest,
    StorageAuditResponse,
    UserPresetCreateRequest,
    UserPresetResponse,
    UserTemplateCreateRequest,
    UserTemplateResponse,
    UserTemplateUpdateRequest,
)
from .services import CharacterStudioService, TERMINAL_STATUSES


def create_app(service: CharacterStudioService | None = None) -> FastAPI:
    """Build the HTTP application without starting a server process."""

    logger = get_logger("app")
    application = FastAPI(
        title="Character Studio Backend",
        version="0.1.0",
        description="Local application service for Character Studio.",
    )
    application.state.service = service or CharacterStudioService()
    session_token = os.environ.get("CHARACTER_STUDIO_SESSION_TOKEN", "").strip()
    session_token_path = Path(application.state.service.data_root) / ".session-token"
    if not session_token and session_token_path.is_file():
        session_token = session_token_path.read_text(encoding="utf-8").strip()
    if not session_token:
        session_token = secrets.token_urlsafe(32)
        session_token_path.parent.mkdir(parents=True, exist_ok=True)
        session_token_path.write_text(session_token + "\n", encoding="utf-8")
    application.state.session_token = session_token
    application.state.hardware_detector = HardwareDetector()
    application.state.runtime_registry = RuntimeRegistry(application.state.hardware_detector)
    application.state.adapter_registry = ModelAdapterRegistry(application.state.runtime_registry)
    application.state.identity_adapter_registry = IdentityAdapterRegistry(application.state.runtime_registry)
    application.state.model_registry = ModelRegistry(
        application.state.runtime_registry,
        application.state.adapter_registry,
    )
    application.state.model_artifact_manager = ModelArtifactManager(
        application.state.service.data_root,
        application.state.model_registry,
    )
    application.state.capability_resolver = CapabilityResolver(
        application.state.model_registry,
        application.state.identity_adapter_registry,
    )
    application.state.worker_supervisor = WorkerSupervisor()
    if isinstance(application.state.service.provider, MockGenerationProvider):
        application.state.service.provider = WorkerGenerationProvider(
            application.state.worker_supervisor,
            application.state.service.provider,
        )
    allowed_origins = [
        origin.strip()
        for origin in os.environ.get(
            "CHARACTER_STUDIO_CORS_ORIGINS",
            "http://127.0.0.1:5173,http://localhost:5173,http://tauri.localhost,https://tauri.localhost,tauri://localhost",
        ).split(",")
        if origin.strip()
    ]
    @application.middleware("http")
    async def require_local_session(request: Request, call_next):
        protected_method = request.method not in {"GET", "HEAD", "OPTIONS"}
        protected_path = request.url.path.startswith("/api/v1/") and request.url.path != "/api/v1/session"
        if protected_method and protected_path:
            supplied = request.headers.get("X-Character-Studio-Session", "")
            if not supplied or not secrets.compare_digest(supplied, request.app.state.session_token):
                return JSONResponse(
                    status_code=401,
                    content={"error": {"code": "SESSION_REQUIRED", "message": "This local action needs an active Character Studio session."}},
                )
        return await call_next(request)

    application.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Content-Type", "X-Character-Studio-Session"],
    )

    @application.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        log_event(logger, logging.WARNING, "app_error", code=exc.code, status_code=exc.status_code, path=request.url.path)
        payload = ErrorResponse(
            error=ErrorDetail(code=exc.code, message=exc.message, details=exc.details)
        )
        return JSONResponse(status_code=exc.status_code, content=payload.model_dump(mode="json"))

    @application.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        log_event(logger, logging.WARNING, "validation_error", status_code=422, path=request.url.path, error_count=len(exc.errors()))
        details = {
            ".".join(str(part) for part in error["loc"]): error["msg"]
            for error in exc.errors()
        }
        payload = ErrorResponse(
            error=ErrorDetail(
                code="VALIDATION_ERROR",
                message="The request did not pass validation.",
                details=details,
            )
        )
        return JSONResponse(status_code=422, content=payload.model_dump(mode="json"))

    @application.on_event("shutdown")
    async def shutdown_worker() -> None:
        log_event(logger, logging.INFO, "backend_shutdown")
        application.state.worker_supervisor.stop()

    @application.get("/api/v1/health", response_model=HealthResponse)
    async def health(request: Request) -> HealthResponse:
        return HealthResponse(
            status="ok",
            service="character-studio-backend",
            phase="phase-0",
            worker=request.app.state.worker_supervisor.status().state,
            timestamp=datetime.now(timezone.utc),
        )

    @application.get("/api/v1/session", response_model=SessionResponse)
    async def session(request: Request) -> SessionResponse:
        return SessionResponse(token=request.app.state.session_token)

    @application.get("/api/v1/storage/audit", response_model=StorageAuditResponse)
    async def storage_audit(request: Request) -> StorageAuditResponse:
        return request.app.state.service.audit_storage()
    @application.get("/api/v1/runtime/hardware", response_model=HardwareResponse)
    async def runtime_hardware(request: Request) -> HardwareResponse:
        return request.app.state.hardware_detector.detect()

    @application.get("/api/v1/runtime/registry", response_model=RuntimeRegistryResponse)
    async def runtime_registry(request: Request) -> RuntimeRegistryResponse:
        return request.app.state.runtime_registry.snapshot()

    @application.get("/api/v1/models", response_model=ModelRegistryResponse)
    async def models(request: Request) -> ModelRegistryResponse:
        return request.app.state.model_registry.snapshot()

    @application.get("/api/v1/models/{model_id}/loras", response_model=LoraCatalogResponse)
    async def model_loras(request: Request, model_id: str) -> LoraCatalogResponse:
        try:
            return request.app.state.model_artifact_manager.lora_catalog(model_id)
        except ModelArtifactError as exc:
            raise AppError(exc.code, exc.message, status_code=exc.status_code) from exc

    @application.get("/api/v1/models/{model_id}/download", response_model=ModelDownloadResponse)
    async def model_download_status(request: Request, model_id: str) -> ModelDownloadResponse:
        try:
            return request.app.state.model_artifact_manager.download_status(model_id)
        except ModelArtifactError as exc:
            raise AppError(exc.code, exc.message, status_code=exc.status_code) from exc

    @application.post("/api/v1/models/{model_id}/download", response_model=ModelDownloadResponse, status_code=status.HTTP_202_ACCEPTED)
    async def model_download_start(request: Request, model_id: str) -> ModelDownloadResponse:
        try:
            return request.app.state.model_artifact_manager.start_download(model_id)
        except ModelArtifactError as exc:
            raise AppError(exc.code, exc.message, status_code=exc.status_code) from exc

    @application.get("/api/v1/models/{model_id}/artifact", response_model=ModelArtifactManifest)
    async def model_artifact_status(request: Request, model_id: str) -> ModelArtifactManifest:
        artifact = request.app.state.model_artifact_manager.status(model_id)
        if artifact is None:
            raise AppError("ARTIFACT_NOT_IMPORTED", f"No imported artifact exists for model '{model_id}'.", status_code=404)
        return artifact

    @application.post("/api/v1/models/{model_id}/artifact/import", response_model=ModelArtifactManifest)
    async def model_artifact_import(
        request: Request,
        model_id: str,
        payload: ModelArtifactImportRequest,
    ) -> ModelArtifactManifest:
        try:
            return request.app.state.model_artifact_manager.import_artifact(
                model_id,
                payload.source_path,
                payload.expected_sha256,
            )
        except ModelArtifactError as exc:
            raise AppError(exc.code, exc.message, status_code=exc.status_code) from exc

    @application.post("/api/v1/models/{model_id}/artifact/reference", response_model=ModelArtifactManifest)
    async def model_artifact_reference(
        request: Request,
        model_id: str,
        payload: ModelArtifactImportRequest,
    ) -> ModelArtifactManifest:
        try:
            return request.app.state.model_artifact_manager.reference_artifact(
                model_id,
                payload.source_path,
                payload.expected_sha256,
            )
        except ModelArtifactError as exc:
            raise AppError(exc.code, exc.message, status_code=exc.status_code) from exc
    @application.post("/api/v1/models/{model_id}/artifact/verify", response_model=ModelArtifactManifest)
    async def model_artifact_verify(request: Request, model_id: str) -> ModelArtifactManifest:
        try:
            return request.app.state.model_artifact_manager.verify_artifact(model_id)
        except ModelArtifactError as exc:
            raise AppError(exc.code, exc.message, status_code=exc.status_code) from exc

    @application.post("/api/v1/models/{model_id}/artifact/repair", response_model=ModelArtifactManifest)
    async def model_artifact_repair(request: Request, model_id: str) -> ModelArtifactManifest:
        try:
            return request.app.state.model_artifact_manager.repair_artifact(model_id)
        except ModelArtifactError as exc:
            raise AppError(exc.code, exc.message, status_code=exc.status_code) from exc

    @application.post("/api/v1/models/{model_id}/artifact/disable", response_model=ModelArtifactManifest)
    async def model_artifact_disable(
        request: Request,
        model_id: str,
        payload: ModelArtifactActionRequest,
    ) -> ModelArtifactManifest:
        if not payload.confirm:
            raise AppError("ARTIFACT_CONFIRMATION_REQUIRED", "Disable requires explicit confirmation.", status_code=422)
        try:
            return request.app.state.model_artifact_manager.disable_artifact(model_id)
        except ModelArtifactError as exc:
            raise AppError(exc.code, exc.message, status_code=exc.status_code) from exc

    @application.delete("/api/v1/models/{model_id}/artifact", response_model=ModelArtifactActionResponse)
    async def model_artifact_uninstall(
        request: Request,
        model_id: str,
        payload: ModelArtifactActionRequest,
    ) -> ModelArtifactActionResponse:
        if not payload.confirm:
            raise AppError("ARTIFACT_CONFIRMATION_REQUIRED", "Uninstall requires explicit confirmation.", status_code=422)
        try:
            message = request.app.state.model_artifact_manager.uninstall_artifact(model_id)
        except ModelArtifactError as exc:
            raise AppError(exc.code, exc.message, status_code=exc.status_code) from exc
        return ModelArtifactActionResponse(model_id=model_id, action="uninstalled", message=message)
    @application.get("/api/v1/models/adapters", response_model=ModelAdapterRegistryResponse)
    async def model_adapters(request: Request) -> ModelAdapterRegistryResponse:
        return request.app.state.adapter_registry.snapshot()

    @application.get("/api/v1/identity/adapters", response_model=IdentityAdapterRegistryResponse)
    async def identity_adapters(request: Request) -> IdentityAdapterRegistryResponse:
        return request.app.state.identity_adapter_registry.snapshot()

    @application.get("/api/v1/runtime/capabilities", response_model=CapabilityResolutionResponse)
    async def runtime_capabilities(request: Request) -> CapabilityResolutionResponse:
        return request.app.state.capability_resolver.resolve()

    @application.post(
        "/api/v1/runtime/capabilities/resolve",
        response_model=CapabilityResolutionResponse,
    )
    async def resolve_runtime_capabilities(
        request: Request,
        payload: CapabilityResolveRequest,
    ) -> CapabilityResolutionResponse:
        return request.app.state.capability_resolver.resolve(payload)

    @application.get("/api/v1/runtime/preflight", response_model=CapabilityResolutionResponse)
    async def runtime_preflight(request: Request) -> CapabilityResolutionResponse:
        return request.app.state.capability_resolver.resolve()

    @application.post("/api/v1/runtime/preflight", response_model=CapabilityResolutionResponse)
    async def runtime_preflight_request(
        request: Request,
        payload: CapabilityResolveRequest,
    ) -> CapabilityResolutionResponse:
        return request.app.state.capability_resolver.resolve(payload)

    @application.get("/api/v1/runtime/model", response_model=ModelLifecycleResponse)
    async def runtime_model_status(request: Request) -> ModelLifecycleResponse:
        return request.app.state.worker_supervisor.model_status()

    @application.post("/api/v1/runtime/model/load", response_model=ModelLifecycleResponse)
    async def runtime_model_load(
        request: Request,
        payload: ModelLoadRequest,
    ) -> ModelLifecycleResponse:
        resolution = request.app.state.capability_resolver.resolve(
            CapabilityResolveRequest(
                model_id=payload.model_id,
                execution_mode=payload.execution_mode,
            )
        )
        if not resolution.capable or not resolution.model_id or not resolution.model_adapter_id:
            raise AppError(
                "MODEL_PREFLIGHT_FAILED",
                "Model load was blocked by capability preflight.",
                status_code=409,
                details={
                    "model_id": resolution.model_id or "",
                    "reasons": "; ".join(resolution.reasons),
                },
            )
        worker_status = request.app.state.worker_supervisor.status()
        if worker_status.state != WorkerState.READY:
            raise AppError(
                "WORKER_NOT_READY",
                "The isolated worker must be ready before a model can load.",
                status_code=409,
                details={"state": worker_status.state.value},
            )
        try:
            artifact_path = request.app.state.model_artifact_manager.resolve_artifact_path(resolution.model_id)
            model_manifest = next(
                (candidate for candidate in request.app.state.model_registry.manifests() if candidate.id == resolution.model_id),
                None,
            )
            base_model_path = None
            if model_manifest and model_manifest.base_model_id:
                base_model_path = request.app.state.model_artifact_manager.resolve_artifact_path(model_manifest.base_model_id)
            return request.app.state.worker_supervisor.load_model(
                resolution.model_id,
                resolution.model_adapter_id,
                resolution.execution_mode,
                str(artifact_path) if artifact_path else None,
                model_manifest.model_format if model_manifest else "diffusers",
                model_manifest.pipeline_family if model_manifest else "auto",
                str(base_model_path) if base_model_path else None,
            )
        except RuntimeError as exc:
            raise AppError("MODEL_LOAD_FAILED", str(exc), status_code=409) from exc

    @application.post("/api/v1/runtime/model/unload", response_model=ModelLifecycleResponse)
    async def runtime_model_unload(request: Request) -> ModelLifecycleResponse:
        try:
            return request.app.state.worker_supervisor.unload_model()
        except RuntimeError as exc:
            raise AppError("MODEL_UNLOAD_FAILED", str(exc), status_code=409) from exc

    @application.get("/api/v1/runtime/worker", response_model=WorkerStatusResponse)
    async def runtime_worker_status(request: Request) -> WorkerStatusResponse:
        return request.app.state.worker_supervisor.status()

    @application.post("/api/v1/runtime/worker/start", response_model=WorkerStatusResponse)
    async def runtime_worker_start(
        request: Request,
        payload: WorkerStartRequest,
    ) -> WorkerStatusResponse:
        registry = request.app.state.runtime_registry.snapshot()
        selected = next(
            (entry for entry in registry.runtimes if entry.manifest.id == payload.runtime_id),
            None,
        )
        if selected is None:
            raise AppError(
                "UNKNOWN_RUNTIME",
                f"Runtime '{payload.runtime_id}' is not registered.",
                status_code=404,
            )
        if selected.status != "available":
            raise AppError(
                "RUNTIME_UNAVAILABLE",
                selected.message,
                status_code=409,
            )
        return request.app.state.worker_supervisor.start(payload.runtime_id)

    @application.post("/api/v1/runtime/worker/restart", response_model=WorkerStatusResponse)
    async def runtime_worker_restart(request: Request) -> WorkerStatusResponse:
        return request.app.state.worker_supervisor.restart()

    @application.post("/api/v1/runtime/worker/stop", response_model=WorkerStatusResponse)
    async def runtime_worker_stop(request: Request) -> WorkerStatusResponse:
        return request.app.state.worker_supervisor.stop()

    @application.get("/api/v1/catalog", response_model=CatalogResponse)
    async def catalog(request: Request) -> CatalogResponse:
        return request.app.state.service.get_catalog()
    @application.post(
        "/api/v1/catalog/resolve",
        response_model=PresetResolutionResponse,
    )
    async def resolve_catalog_presets(payload: PresetResolveRequest) -> PresetResolutionResponse:
        try:
            resolved = resolve_preset_ids(payload.preset_ids)
        except ValueError as exc:
            raise AppError("UNKNOWN_PRESET", str(exc), status_code=422) from exc
        return PresetResolutionResponse(
            requested_preset_ids=payload.preset_ids,
            resolved_preset_ids=[preset.id for preset in resolved],
            presets=resolved,
        )
    @application.get("/api/v1/templates", response_model=list[UserTemplateResponse])
    async def list_user_templates(request: Request, character_id: str | None = None) -> list[UserTemplateResponse]:
        return request.app.state.service.list_user_templates(character_id)

    @application.post("/api/v1/templates", response_model=UserTemplateResponse, status_code=status.HTTP_201_CREATED)
    async def create_user_template(request: Request, payload: UserTemplateCreateRequest) -> UserTemplateResponse:
        return request.app.state.service.create_user_template(payload)

    @application.patch("/api/v1/templates/{template_id}", response_model=UserTemplateResponse)
    async def update_user_template(request: Request, template_id: str, payload: UserTemplateUpdateRequest) -> UserTemplateResponse:
        return request.app.state.service.update_user_template(template_id, payload)

    @application.get("/api/v1/user-presets", response_model=list[UserPresetResponse])
    async def list_user_presets(request: Request) -> list[UserPresetResponse]:
        return request.app.state.service.list_user_presets()

    @application.post("/api/v1/user-presets", response_model=UserPresetResponse, status_code=status.HTTP_201_CREATED)
    async def create_user_preset(request: Request, payload: UserPresetCreateRequest) -> UserPresetResponse:
        return request.app.state.service.create_user_preset(payload)

    @application.get("/api/v1/collections", response_model=list[CollectionResponse])
    async def list_collections(request: Request) -> list[CollectionResponse]:
        return request.app.state.service.list_collections()

    @application.post("/api/v1/collections", response_model=CollectionResponse, status_code=status.HTTP_201_CREATED)
    async def create_collection(request: Request, payload: CollectionCreateRequest) -> CollectionResponse:
        return request.app.state.service.create_collection(payload)

    @application.post("/api/v1/jobs/{job_id}/save-template", response_model=UserTemplateResponse, status_code=status.HTTP_201_CREATED)
    async def save_job_as_template(request: Request, job_id: str, payload: SaveJobTemplateRequest) -> UserTemplateResponse:
        return request.app.state.service.save_job_as_template(job_id, payload)

    @application.post(
        "/api/v1/characters",
        response_model=CharacterResponse,
        status_code=status.HTTP_201_CREATED,
    )
    async def create_character(request: Request, payload: CharacterCreateRequest) -> CharacterResponse:
        return request.app.state.service.create_character(payload)

    @application.get("/api/v1/characters", response_model=list[CharacterResponse])
    async def list_characters(request: Request) -> list[CharacterResponse]:
        return request.app.state.service.list_characters()

    @application.get(
        "/api/v1/characters/{character_id}/revisions",
        response_model=list[CharacterRevisionResponse],
    )
    async def list_revisions(
        request: Request,
        character_id: str,
    ) -> list[CharacterRevisionResponse]:
        return request.app.state.service.list_revisions(character_id)

    @application.post(
        "/api/v1/characters/{character_id}/revisions/{revision_id}/restore",
        response_model=CharacterRevisionResponse,
    )
    async def restore_revision(
        request: Request,
        character_id: str,
        revision_id: str,
    ) -> CharacterRevisionResponse:
        return request.app.state.service.restore_revision(character_id, revision_id)
    @application.post(
        "/api/v1/characters/{character_id}/outfits",
        response_model=OutfitResponse,
        status_code=status.HTTP_201_CREATED,
    )
    async def create_outfit(
        request: Request,
        character_id: str,
        payload: OutfitCreateRequest,
    ) -> OutfitResponse:
        return request.app.state.service.create_outfit(character_id, payload)

    @application.get(
        "/api/v1/characters/{character_id}/outfits",
        response_model=list[OutfitResponse],
    )
    async def list_outfits(
        request: Request,
        character_id: str,
    ) -> list[OutfitResponse]:
        return request.app.state.service.list_outfits(character_id)

    @application.get("/api/v1/characters/{character_id}/outfits/{outfit_id}/reference")
    async def get_outfit_reference(request: Request, character_id: str, outfit_id: str) -> FileResponse:
        reference_path, media_type = request.app.state.service.get_outfit_reference(character_id, outfit_id)
        return FileResponse(reference_path, media_type=media_type, filename=reference_path.name)

    @application.post(
        "/api/v1/characters/{character_id}/looks",
        response_model=LookResponse,
        status_code=status.HTTP_201_CREATED,
    )
    async def create_look(
        request: Request,
        character_id: str,
        payload: LookCreateRequest,
    ) -> LookResponse:
        return request.app.state.service.create_look(character_id, payload)

    @application.get(
        "/api/v1/characters/{character_id}/looks",
        response_model=list[LookResponse],
    )
    async def list_looks(
        request: Request,
        character_id: str,
    ) -> list[LookResponse]:
        return request.app.state.service.list_looks(character_id)
    @application.post(
        "/api/v1/characters/{character_id}/references",
        response_model=ReferenceResponse,
        status_code=status.HTTP_201_CREATED,
    )
    async def create_reference(
        request: Request,
        character_id: str,
        payload: ReferenceCreateRequest,
    ) -> ReferenceResponse:
        return request.app.state.service.create_reference(character_id, payload)

    @application.get(
        "/api/v1/characters/{character_id}/references",
        response_model=list[ReferenceResponse],
    )
    async def list_references(
        request: Request,
        character_id: str,
    ) -> list[ReferenceResponse]:
        return request.app.state.service.list_references(character_id)

    @application.post(
        "/api/v1/characters/{character_id}/references/{reference_id}/canonical",
        response_model=ReferenceResponse,
    )
    async def set_canonical_reference(
        request: Request,
        character_id: str,
        reference_id: str,
    ) -> ReferenceResponse:
        return request.app.state.service.set_canonical_reference(character_id, reference_id)

    @application.post(
        "/api/v1/characters/{character_id}/references/{reference_id}/review",
        response_model=ReferenceResponse,
    )
    async def review_reference(
        request: Request,
        character_id: str,
        reference_id: str,
        payload: ReferenceReviewRequest,
    ) -> ReferenceResponse:
        return request.app.state.service.review_reference(character_id, reference_id, payload.status)

    @application.get("/api/v1/characters/{character_id}/references/{reference_id}/thumbnail")
    async def get_reference_thumbnail(request: Request, character_id: str, reference_id: str) -> FileResponse:
        thumbnail_path, media_type = request.app.state.service.get_reference_thumbnail(character_id, reference_id)
        return FileResponse(thumbnail_path, media_type=media_type, filename=thumbnail_path.name)

    @application.post(
        "/api/v1/generations",
        response_model=GenerationJobResponse,
        status_code=status.HTTP_202_ACCEPTED,
    )
    async def submit_generation(
        request: Request,
        payload: GenerationRequest,
    ) -> GenerationJobResponse:
        if payload.lora_path:
            if not payload.model_id:
                raise AppError(
                    "LORA_MODEL_REQUIRED",
                    "Choose a generation model before selecting a LoRA file.",
                    status_code=422,
                )
            try:
                request.app.state.model_artifact_manager.validate_lora_path(payload.model_id, payload.lora_path)
            except ModelArtifactError as exc:
                raise AppError(exc.code, exc.message, status_code=exc.status_code) from exc
        if payload.model_id:
            resolution = request.app.state.capability_resolver.resolve(
                CapabilityResolveRequest(model_id=payload.model_id, task="portrait")
            )
            if not resolution.capable:
                raise AppError(
                    "MODEL_OVERRIDE_UNAVAILABLE",
                    "The requested generation model failed capability preflight.",
                    status_code=409,
                    details={"model_id": payload.model_id, "reasons": "; ".join(resolution.reasons)},
                )
        return await request.app.state.service.submit_generation(payload)

    @application.get("/api/v1/library", response_model=list[GenerationJobResponse])
    async def list_library(
        request: Request,
        limit: int = Query(default=100, ge=1, le=500),
        offset: int = Query(default=0, ge=0),
    ) -> list[GenerationJobResponse]:
        return request.app.state.service.list_library(limit=limit, offset=offset)

    @application.get("/api/v1/jobs", response_model=list[GenerationJobResponse])
    async def list_jobs(
        request: Request,
        limit: int = Query(default=100, ge=1, le=500),
        offset: int = Query(default=0, ge=0),
    ) -> list[GenerationJobResponse]:
        return request.app.state.service.list_jobs(limit=limit, offset=offset)

    @application.get("/api/v1/jobs/{job_id}", response_model=GenerationJobResponse)
    async def get_job(request: Request, job_id: str) -> GenerationJobResponse:
        return request.app.state.service.get_job(job_id)

    @application.post("/api/v1/jobs/{job_id}/retry", response_model=GenerationJobResponse, status_code=status.HTTP_202_ACCEPTED)
    async def retry_job(request: Request, job_id: str) -> GenerationJobResponse:
        return await request.app.state.service.retry_job(job_id)

    @application.post("/api/v1/jobs/{job_id}/review", response_model=GenerationJobResponse)
    async def review_job(
        request: Request,
        job_id: str,
        payload: AssetReviewRequest,
    ) -> GenerationJobResponse:
        return request.app.state.service.review_asset(job_id, payload)

    @application.post("/api/v1/jobs/{job_id}/promote-to-reference", response_model=ReferenceResponse)
    async def promote_job(
        request: Request,
        job_id: str,
        payload: PromoteReferenceRequest,
    ) -> ReferenceResponse:
        return request.app.state.service.promote_to_reference(job_id, payload)

    @application.post("/api/v1/jobs/{job_id}/cancel", response_model=GenerationJobResponse)
    async def cancel_job(request: Request, job_id: str) -> GenerationJobResponse:
        return await request.app.state.service.cancel_job(job_id)

    @application.get("/api/v1/jobs/{job_id}/preview")
    async def get_job_preview(request: Request, job_id: str) -> FileResponse:
        job = request.app.state.service.get_job(job_id)
        if job.asset is None:
            raise AppError(
                "ASSET_NOT_READY",
                "This job does not have a generated preview yet.",
                status_code=409,
            )
        preview_path = Path(job.asset.preview_path)
        if not preview_path.is_file():
            raise AppError(
                "ASSET_MISSING",
                "The generated preview file is missing from local storage.",
                status_code=410,
            )
        media_type = mimetypes.guess_type(preview_path.name)[0] or "application/octet-stream"
        return FileResponse(preview_path, media_type=media_type, filename=preview_path.name)

    @application.websocket("/api/v1/ws/jobs/{job_id}")
    async def job_events(websocket: WebSocket, job_id: str) -> None:
        supplied = websocket.query_params.get("session_token", "")
        if not supplied or not secrets.compare_digest(supplied, websocket.app.state.session_token):
            await websocket.close(code=4401, reason="Session required")
            return
        service: CharacterStudioService = websocket.app.state.service
        try:
            snapshot = service.get_job(job_id)
        except AppError as exc:
            await websocket.close(code=4404, reason=exc.message)
            return

        await websocket.accept()
        async with service.events.subscribe(job_id) as queue:
            await websocket.send_json(snapshot.model_dump(mode="json"))
            if snapshot.status in TERMINAL_STATUSES:
                return
            try:
                while True:
                    event = await queue.get()
                    snapshot = service.get_job(job_id)
                    payload = snapshot.model_dump(mode="json")
                    payload.update(
                        status=event.status.value,
                        progress=event.progress,
                        message=event.message,
                    )
                    await websocket.send_json(payload)
                    if event.status in TERMINAL_STATUSES:
                        return
            except WebSocketDisconnect:
                return

    log_event(logger, logging.INFO, "backend_app_created", allowed_origins=len(allowed_origins))
    return application


app = create_app()

