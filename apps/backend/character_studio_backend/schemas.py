"""HTTP and application contracts for the first mock generation slice."""

from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field


class ModelLifecycleState(StrEnum):
    UNLOADED = "unloaded"
    LOADING = "loading"
    LOADED = "loaded"
    UNLOADING = "unloading"
    FAILED = "failed"


class ModelLifecycleResponse(BaseModel):
    state: ModelLifecycleState
    model_id: str | None = None
    runtime_id: str | None = None
    adapter_id: str | None = None
    execution_mode: Literal["cpu", "cuda", "unknown"] = "unknown"
    message: str
    loaded_at: datetime | None = None
    updated_at: datetime

class WorkerState(StrEnum):
    OFFLINE = "offline"
    STARTING = "starting"
    READY = "ready"
    BUSY = "busy"
    RESTARTING = "restarting"
    FAILED = "failed"
    STOPPING = "stopping"


class WorkerStatusResponse(BaseModel):
    state: WorkerState
    runtime_id: str | None = None
    pid: int | None = None
    message: str
    started_at: datetime | None = None
    last_heartbeat: datetime | None = None
    model: ModelLifecycleResponse


class ModelLoadRequest(BaseModel):
    model_id: str | None = Field(default=None, min_length=1, max_length=120)
    execution_mode: Literal["auto", "cpu", "cuda"] = "auto"

class WorkerStartRequest(BaseModel):
    runtime_id: str = Field(default="mock-runtime", min_length=1, max_length=120)


class HealthResponse(BaseModel):
    status: Literal["ok"]
    service: str
    phase: Literal["phase-0"]
    worker: WorkerState
    timestamp: datetime


class GpuInfo(BaseModel):
    name: str
    memory_total_mb: int | None = None
    memory_free_mb: int | None = None
    driver_version: str | None = None
    cuda_version: str | None = None


class SessionResponse(BaseModel):
    token: str


class HardwareResponse(BaseModel):
    platform: str
    platform_release: str | None = None
    python_version: str
    cpu_name: str
    cpu_count: int
    memory_total_mb: int | None = None
    gpu_available: bool
    gpus: list[GpuInfo]
    nvidia_smi_available: bool
    cuda_available: bool
    cuda_version: str | None = None
    nvcc_available: bool
    nvcc_version: str | None = None
    torch_available: bool
    torch_cuda_available: bool | None = None
    recommended_execution: Literal["cpu", "cuda", "unknown"]
    detected_at: datetime


class RuntimeManifest(BaseModel):
    id: str
    name: str
    version: str
    kind: Literal["mock", "native", "external"]
    provider_id: str
    description: str
    execution_modes: list[Literal["cpu", "cuda"]]
    capabilities: list[str]
    requires_cuda: bool = False
    requires_torch_cuda: bool = False
    is_builtin: bool = True


class RuntimeEntry(BaseModel):
    manifest: RuntimeManifest
    status: Literal["available", "unavailable", "not_configured"]
    message: str


class RuntimeRegistryResponse(BaseModel):
    runtimes: list[RuntimeEntry]
    default_runtime_id: str | None
    hardware: HardwareResponse
    detected_at: datetime


class IdentityConditioning(BaseModel):
    adapter_id: str
    character_id: str
    revision_id: str | None = None
    reference_ids: list[str]
    reference_paths: list[str] = Field(default_factory=list, max_length=12)
    strength: Literal["balanced", "strong"]
    message: str


class IdentityAdapterManifest(BaseModel):
    id: str
    name: str
    version: str
    family: str
    runtime_id: str
    description: str
    capabilities: list[str]
    supported_strengths: list[Literal["balanced", "strong"]]
    requires_approved_references: bool = True
    is_builtin: bool = True


class IdentityAdapterEntry(BaseModel):
    manifest: IdentityAdapterManifest
    status: Literal["available", "unavailable", "not_configured"]
    message: str


class IdentityAdapterRegistryResponse(BaseModel):
    adapters: list[IdentityAdapterEntry]
    default_adapter_id: str | None
    runtime_registry: RuntimeRegistryResponse
    detected_at: datetime


class ModelAdapterManifest(BaseModel):
    id: str
    name: str
    version: str
    family: str
    runtime_id: str
    description: str
    capabilities: list[str]
    is_builtin: bool = True


class ModelAdapterEntry(BaseModel):
    manifest: ModelAdapterManifest
    status: Literal["available", "unavailable", "not_configured"]
    message: str


class ModelAdapterRegistryResponse(BaseModel):
    adapters: list[ModelAdapterEntry]
    default_adapter_id: str | None
    runtime_registry: RuntimeRegistryResponse
    detected_at: datetime


class ModelManifest(BaseModel):
    id: str
    name: str
    version: str
    family: str
    description: str
    runtime_id: str
    adapter_id: str
    artifact_kind: Literal["none", "checkpoint", "directory", "external"]
    source: Literal["builtin", "local", "shared", "external"]
    capabilities: list[str]
    supported_tasks: list[str]
    precision_modes: list[Literal["none", "fp16", "fp32", "bf16"]]
    model_format: Literal["diffusers", "gguf"] = "diffusers"
    pipeline_family: Literal["auto", "sdxl", "flux", "flux_kontext"] = "auto"
    quantization: str | None = None
    base_model_id: str | None = None
    minimum_vram_mb: int | None = Field(default=None, ge=0)
    requires_cuda: bool = False
    artifact_path: str | None = None
    download_repo_id: str | None = None
    download_filename: str | None = None
    download_revision: str | None = None
    is_builtin: bool = True


class ModelArtifactManifest(BaseModel):
    model_id: str
    artifact_kind: Literal["checkpoint", "directory", "external"]
    source_path: str
    managed_path: str
    storage_mode: Literal["managed_copy", "external_reference"] = "managed_copy"
    size_bytes: int = Field(ge=0)
    file_count: int = Field(ge=1)
    sha256: str
    expected_sha256: str | None = None
    status: Literal["imported", "verified", "missing", "mismatch", "disabled"]
    imported_at: datetime
    verified_at: datetime | None = None
    message: str


class ModelDownloadResponse(BaseModel):
    model_id: str
    repo_id: str | None = None
    state: Literal["idle", "downloading", "complete", "failed"]
    progress: int = Field(default=0, ge=0, le=100)
    message: str
    artifact: ModelArtifactManifest | None = None


class LoraFile(BaseModel):
    name: str
    path: str
    size_bytes: int = Field(ge=0)


class LoraCatalogResponse(BaseModel):
    model_id: str
    model_name: str
    supported: bool
    root_path: str
    folder_path: str
    files: list[LoraFile]
    message: str


class ModelArtifactImportRequest(BaseModel):
    source_path: str = Field(min_length=1, max_length=2048)
    expected_sha256: str | None = Field(default=None, min_length=64, max_length=64)

class ModelArtifactActionRequest(BaseModel):
    confirm: bool = False


class ModelArtifactActionResponse(BaseModel):
    model_id: str
    action: Literal["disabled", "uninstalled"]
    message: str

class ModelEntry(BaseModel):
    manifest: ModelManifest
    status: Literal["available", "unavailable", "not_configured"]
    message: str


class ModelRegistryResponse(BaseModel):
    models: list[ModelEntry]
    default_model_id: str | None
    runtime_registry: RuntimeRegistryResponse
    adapter_registry: ModelAdapterRegistryResponse
    detected_at: datetime


class GpuMemoryPreflightResponse(BaseModel):
    execution_mode: Literal["cpu", "cuda", "unknown"]
    gpu_name: str | None = None
    total_memory_mb: int | None = None
    available_memory_mb: int | None = None
    required_memory_mb: int | None = None
    reserve_memory_mb: int = Field(ge=0)
    passed: bool
    message: str


class CapabilityResolveRequest(BaseModel):
    model_id: str | None = None
    task: str = Field(default="portrait", min_length=1, max_length=120)
    identity_adapter_id: str | None = None
    require_identity: bool = False
    approved_reference_count: int = Field(default=0, ge=0)
    execution_mode: Literal["auto", "cpu", "cuda"] = "auto"


class CapabilityResolutionResponse(BaseModel):
    capable: bool
    model_id: str | None = None
    runtime_id: str | None = None
    model_adapter_id: str | None = None
    identity_adapter_id: str | None = None
    execution_mode: Literal["cpu", "cuda", "unknown"]
    reasons: list[str]
    warnings: list[str]
    memory_preflight: GpuMemoryPreflightResponse
    resolved_at: datetime


class TemplateManifest(BaseModel):
    id: str
    name: str
    description: str
    category: str
    supported_inputs: list[str]
    example_path: str | None = None
    thumbnail_path: str | None = None
    is_builtin: bool = True
    favourite: bool = False
    recently_used: int = 0


class PresetManifest(BaseModel):
    id: str
    name: str
    description: str
    category: str
    conflict_group: str | None = None
    settings: dict[str, str]
    is_builtin: bool = True
    favourite: bool = False
    recently_used: int = 0


class PresetResolveRequest(BaseModel):
    preset_ids: list[str] = Field(default_factory=list, max_length=30)


class PresetResolutionResponse(BaseModel):
    requested_preset_ids: list[str]
    resolved_preset_ids: list[str]
    presets: list[PresetManifest]

class ProductionRecipeManifest(BaseModel):
    id: str
    name: str
    description: str
    category: str
    template_id: str
    supported_inputs: list[str] = Field(default_factory=list)
    default_aspect_ratio: Literal["1:1", "3:4", "4:3", "16:9", "9:16"] = "1:1"
    default_quality_profile: Literal["fast", "high"] = "fast"
    preset_ids: list[str] = Field(default_factory=list)
    is_builtin: bool = True

class CatalogResponse(BaseModel):
    templates: list[TemplateManifest]
    presets: list[PresetManifest]
    recipes: list[ProductionRecipeManifest] = Field(default_factory=list)


class UserTemplateCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=2000)
    scope: Literal["global", "character"] = "global"
    character_id: str | None = None
    template: str = Field(default="character_portrait", min_length=1, max_length=120)
    prompt: str = Field(min_length=1, max_length=4000)
    preset_ids: list[str] = Field(default_factory=list, max_length=30)


class UserTemplateUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    scope: Literal["global", "character"] | None = None
    character_id: str | None = None
    template: str | None = Field(default=None, min_length=1, max_length=120)
    prompt: str | None = Field(default=None, min_length=1, max_length=4000)
    preset_ids: list[str] | None = Field(default=None, max_length=30)


class SaveJobTemplateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=2000)
    scope: Literal["global", "character"] = "global"
    character_id: str | None = None

class UserTemplateResponse(BaseModel):
    id: str
    name: str
    description: str
    scope: Literal["global", "character"]
    character_id: str | None
    template: str
    prompt: str
    preset_ids: list[str]
    is_builtin: bool = False
    created_at: datetime
    updated_at: datetime


class UserPresetCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=2000)
    category: str = Field(default="Custom", min_length=1, max_length=80)
    conflict_group: str | None = Field(default=None, max_length=80)
    tags: list[str] = Field(default_factory=list, max_length=30)
    settings: dict[str, str] = Field(default_factory=dict, max_length=30)


class UserPresetResponse(PresetManifest):
    is_builtin: bool = False
    created_at: datetime
    updated_at: datetime


class CollectionCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=2000)
    character_id: str | None = None
    template_ids: list[str] = Field(default_factory=list, max_length=100)
    preset_ids: list[str] = Field(default_factory=list, max_length=100)


class CollectionResponse(BaseModel):
    id: str
    name: str
    description: str
    character_id: str | None
    template_ids: list[str]
    preset_ids: list[str]
    created_at: datetime
    updated_at: datetime

class CharacterCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=2000)


class CharacterResponse(BaseModel):
    id: str
    name: str
    description: str
    created_at: datetime
    references_count: int
    thumbnail_reference_id: str | None = None


class CharacterRevisionResponse(BaseModel):
    id: str
    character_id: str
    revision_number: int
    canonical_reference_id: str | None
    canonical_reference_label: str | None
    created_at: datetime
    is_current: bool

class LookCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=2000)
    hair: str = Field(default="", max_length=1000)
    makeup: str = Field(default="", max_length=1000)
    styling_notes: str = Field(default="", max_length=2000)
    prompt_fragments: list[str] = Field(default_factory=list, max_length=30)
    negative_constraints: list[str] = Field(default_factory=list, max_length=30)
    default_outfit_id: str | None = None


class LookResponse(BaseModel):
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


class OutfitCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=2000)
    prompt_fragments: list[str] = Field(default_factory=list, max_length=30)
    negative_constraints: list[str] = Field(default_factory=list, max_length=30)
    tags: list[str] = Field(default_factory=list, max_length=30)
    reference_data: str | None = None


class OutfitResponse(BaseModel):
    id: str
    character_id: str
    name: str
    description: str
    prompt_fragments: list[str]
    negative_constraints: list[str]
    tags: list[str]
    reference_thumbnail_path: str | None = None
    reference_media_type: str | None = None
    created_at: datetime


class ReferenceCreateRequest(BaseModel):
    source_path: str = Field(default="", max_length=4096)
    label: str = Field(default="Identity reference", min_length=1, max_length=160)
    thumbnail_data: str | None = None


class ReferenceApprovalStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"

class ReferenceResponse(BaseModel):
    id: str
    character_id: str
    source_path: str
    label: str
    approved: bool
    created_at: datetime
    approval_status: ReferenceApprovalStatus
    thumbnail_path: str | None = None
    media_type: str | None = None


class ReferenceReviewRequest(BaseModel):
    status: ReferenceApprovalStatus

class GenerationRequest(BaseModel):
    character_id: str
    model_id: str | None = Field(default=None, min_length=1, max_length=120)
    prompt: str = Field(min_length=1, max_length=4000)
    template: str = Field(default="character_portrait", min_length=1, max_length=120)
    recipe_id: str | None = Field(default=None, max_length=120)
    seed: int | None = Field(default=None, ge=0, le=2_147_483_647)
    preset_ids: list[str] = Field(default_factory=list, max_length=30)
    look_id: str | None = None
    outfit_id: str | None = None
    reference_id: str | None = None
    outfit_reference_path: str | None = None
    identity_strength: Literal["balanced", "strong"] = "balanced"
    identity_adapter_id: str | None = None
    identity_revision_id: str | None = None
    identity_reference_ids: list[str] = Field(default_factory=list, max_length=12)
    identity_reference_paths: list[str] = Field(default_factory=list, max_length=12)
    aspect_ratio: Literal["1:1", "3:4", "4:3", "16:9", "9:16"] = "1:1"
    quality_profile: Literal["fast", "high"] = "fast"
    steps: int | None = Field(default=None, ge=1, le=100)
    sampler: Literal["auto", "euler", "ddim", "dpmpp_2m"] = "auto"
    size_profile: Literal["auto", "768", "1024"] = "auto"
    lora_path: str | None = Field(default=None, max_length=4096)
    lora_scale: float = Field(default=0.8, ge=0.0, le=2.0)

class JobStatus(StrEnum):
    QUEUED = "queued"
    PREPARING = "preparing"
    GENERATING = "generating"
    POST_PROCESSING = "post_processing"
    COMPLETE = "complete"
    FAILED = "failed"
    CANCELLED = "cancelled"
    INTERRUPTED = "interrupted"


class ReviewStatus(StrEnum):
    PENDING = "pending"
    KEPT = "kept"
    REJECTED = "rejected"

class AssetResponse(BaseModel):
    id: str
    preview_path: str
    manifest_path: str
    seed: int
    review_status: ReviewStatus



class AssetReviewRequest(BaseModel):
    status: ReviewStatus


class PromoteReferenceRequest(BaseModel):
    confirm_canonical: bool = False

class GenerationJobResponse(BaseModel):
    id: str
    character_id: str
    model_id: str | None
    prompt: str
    template: str
    recipe_id: str | None
    seed: int | None
    preset_ids: list[str]
    look_id: str | None
    outfit_id: str | None
    reference_id: str | None
    outfit_reference_path: str | None
    identity_strength: Literal["balanced", "strong"]
    identity_adapter_id: str | None
    identity_revision_id: str | None
    identity_reference_ids: list[str]
    aspect_ratio: Literal["1:1", "3:4", "4:3", "16:9", "9:16"]
    quality_profile: Literal["fast", "high"]
    steps: int | None
    sampler: Literal["auto", "euler", "ddim", "dpmpp_2m"]
    size_profile: Literal["auto", "768", "1024"]
    lora_path: str | None
    lora_scale: float
    status: JobStatus
    progress: int = Field(ge=0, le=100)
    message: str
    created_at: datetime
    updated_at: datetime
    asset: AssetResponse | None = None
    error: str | None = None


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: dict[str, str] = Field(default_factory=dict)


class ErrorResponse(BaseModel):
    error: ErrorDetail



class StorageAuditResponse(BaseModel):
    data_root: str
    checked_at: datetime
    healthy: bool
    missing_files: list[str]
    orphan_files: list[str]
