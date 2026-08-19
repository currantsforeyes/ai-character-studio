export type HealthResponse = {
  status: "ok";
  service: string;
  phase: "phase-0";
  worker: "not_configured";
  timestamp: string;
};

export type HardwareGpu = {
  name: string;
  memory_total_mb: number | null;
  memory_free_mb: number | null;
  driver_version: string | null;
  cuda_version: string | null;
};

export type HardwareResponse = {
  platform: string;
  platform_release: string | null;
  python_version: string;
  cpu_name: string;
  cpu_count: number;
  memory_total_mb: number | null;
  gpu_available: boolean;
  gpus: HardwareGpu[];
  nvidia_smi_available: boolean;
  cuda_available: boolean;
  cuda_version: string | null;
  nvcc_available: boolean;
  nvcc_version: string | null;
  torch_available: boolean;
  torch_cuda_available: boolean | null;
  recommended_execution: "cpu" | "cuda" | "unknown";
  detected_at: string;
};

export type RuntimeManifest = {
  id: string;
  name: string;
  version: string;
  kind: "mock" | "native" | "external";
  provider_id: string;
  description: string;
  execution_modes: ("cpu" | "cuda")[];
  capabilities: string[];
  requires_cuda: boolean;
  requires_torch_cuda: boolean;
  is_builtin: boolean;
};

export type RuntimeEntry = {
  manifest: RuntimeManifest;
  status: "available" | "unavailable" | "not_configured";
  message: string;
};

export type RuntimeRegistry = {
  runtimes: RuntimeEntry[];
  default_runtime_id: string | null;
  hardware: HardwareResponse;
  detected_at: string;
};

export type ModelAdapterManifest = {
  id: string;
  name: string;
  version: string;
  family: string;
  runtime_id: string;
  description: string;
  capabilities: string[];
  is_builtin: boolean;
};

export type ModelAdapterEntry = {
  manifest: ModelAdapterManifest;
  status: "available" | "unavailable" | "not_configured";
  message: string;
};

export type ModelAdapterRegistry = {
  adapters: ModelAdapterEntry[];
  default_adapter_id: string | null;
  runtime_registry: RuntimeRegistry;
  detected_at: string;
};

export type IdentityAdapterManifest = {
  id: string;
  name: string;
  version: string;
  family: string;
  runtime_id: string;
  description: string;
  capabilities: string[];
  supported_strengths: ("balanced" | "strong")[];
  requires_approved_references: boolean;
  is_builtin: boolean;
};

export type IdentityAdapterEntry = {
  manifest: IdentityAdapterManifest;
  status: "available" | "unavailable" | "not_configured";
  message: string;
};

export type IdentityAdapterRegistry = {
  adapters: IdentityAdapterEntry[];
  default_adapter_id: string | null;
  runtime_registry: RuntimeRegistry;
  detected_at: string;
};

export type CapabilityResolution = {
  capable: boolean;
  model_id: string | null;
  runtime_id: string | null;
  model_adapter_id: string | null;
  identity_adapter_id: string | null;
  execution_mode: "cpu" | "cuda" | "unknown";
  reasons: string[];
  warnings: string[];
  memory_preflight: GpuMemoryPreflight;
  resolved_at: string;
};

export type GpuMemoryPreflight = {
  execution_mode: "cpu" | "cuda" | "unknown";
  gpu_name: string | null;
  total_memory_mb: number | null;
  available_memory_mb: number | null;
  required_memory_mb: number | null;
  reserve_memory_mb: number;
  passed: boolean;
  message: string;
};
export type ModelManifest = {
  id: string;
  name: string;
  version: string;
  family: string;
  description: string;
  runtime_id: string;
  adapter_id: string;
  artifact_kind: "none" | "checkpoint" | "directory" | "external";
  source: "builtin" | "local" | "shared" | "external";
  capabilities: string[];
  supported_tasks: string[];
  precision_modes: ("none" | "fp16" | "fp32" | "bf16")[];
  model_format: "diffusers" | "gguf";
  pipeline_family: "auto" | "sdxl" | "flux" | "flux_kontext";
  quantization: string | null;
  base_model_id: string | null;
  minimum_vram_mb: number | null;
  requires_cuda: boolean;
  artifact_path: string | null;
  download_repo_id: string | null;
  download_filename: string | null;
  download_revision: string | null;
  is_builtin: boolean;
};

export type ModelArtifactManifest = {
  model_id: string;
  artifact_kind: "checkpoint" | "directory" | "external";
  source_path: string;
  managed_path: string;
  storage_mode: "managed_copy" | "external_reference";
  size_bytes: number;
  file_count: number;
  sha256: string;
  expected_sha256: string | null;
  status: "imported" | "verified" | "missing" | "mismatch" | "disabled";
  imported_at: string;
  verified_at: string | null;
  message: string;
};

export type ModelDownloadResponse = {
  model_id: string;
  repo_id: string | null;
  state: "idle" | "downloading" | "complete" | "failed";
  progress: number;
  message: string;
  artifact: ModelArtifactManifest | null;
};

export type LoraFile = {
  name: string;
  path: string;
  size_bytes: number;
};

export type LoraCatalog = {
  model_id: string;
  model_name: string;
  supported: boolean;
  root_path: string;
  folder_path: string;
  files: LoraFile[];
  message: string;
};

export type ModelEntry = {
  manifest: ModelManifest;
  status: "available" | "unavailable" | "not_configured";
  message: string;
};

export type ModelRegistry = {
  models: ModelEntry[];
  default_model_id: string | null;
  runtime_registry: RuntimeRegistry;
  adapter_registry: ModelAdapterRegistry;
  detected_at: string;
};

export type WorkerState = "offline" | "starting" | "ready" | "busy" | "restarting" | "failed" | "stopping";

export type ModelLifecycleState = "unloaded" | "loading" | "loaded" | "unloading" | "failed";

export type ModelLifecycle = {
  state: ModelLifecycleState;
  model_id: string | null;
  runtime_id: string | null;
  adapter_id: string | null;
  execution_mode: "cpu" | "cuda" | "unknown";
  message: string;
  loaded_at: string | null;
  updated_at: string;
};

export type WorkerStatus = {
  state: WorkerState;
  runtime_id: string | null;
  pid: number | null;
  message: string;
  started_at: string | null;
  last_heartbeat: string | null;
  model: ModelLifecycle;
};

export type TemplateManifest = {
  id: string;
  name: string;
  description: string;
  category: string;
  tags: string[];
  supported_inputs: string[];
  example_path: string | null;
  thumbnail_path: string | null;
  is_builtin: boolean;
  favourite: boolean;
  recently_used: number;
};

export type PresetManifest = {
  id: string;
  name: string;
  description: string;
  category: string;
  conflict_group: string | null;
  tags: string[];
  settings: Record<string, string>;
  is_builtin: boolean;
  favourite: boolean;
  recently_used: number;
};

export type ProductionRecipeManifest = {
  id: string;
  name: string;
  description: string;
  category: string;
  template_id: string;
  supported_inputs: string[];
  default_aspect_ratio: "1:1" | "3:4" | "4:3" | "16:9" | "9:16";
  default_quality_profile: "fast" | "high";
  preset_ids: string[];
  tags: string[];
  is_builtin: boolean;
};
export type Catalog = {
  templates: TemplateManifest[];
  presets: PresetManifest[];
  recipes: ProductionRecipeManifest[];
};

export type Character = {
  id: string;
  name: string;
  description: string;
  created_at: string;
  references_count: number;
  thumbnail_reference_id: string | null;
};

export type CharacterRevision = {
  id: string;
  character_id: string;
  revision_number: number;
  canonical_reference_id: string | null;
  canonical_reference_label: string | null;
  created_at: string;
  is_current: boolean;
};

export type Outfit = {
  id: string;
  character_id: string;
  name: string;
  description: string;
  prompt_fragments: string[];
  negative_constraints: string[];
  tags: string[];
  reference_thumbnail_path: string | null;
  reference_media_type: string | null;
  created_at: string;
};

export type Look = {
  id: string;
  character_id: string;
  name: string;
  description: string;
  hair: string;
  makeup: string;
  styling_notes: string;
  prompt_fragments: string[];
  negative_constraints: string[];
  default_outfit_id: string | null;
  created_at: string;
};

export type Reference = {
  id: string;
  character_id: string;
  source_path: string;
  label: string;
  approved: boolean;
  approval_status: "pending" | "approved" | "rejected";
  thumbnail_path: string | null;
  media_type: string | null;
  created_at: string;
};

export type Asset = {
  id: string;
  preview_path: string;
  manifest_path: string;
  seed: number;
  review_status: "pending" | "kept" | "rejected";
};

export type GenerationJob = {
  id: string;
  character_id: string;
  model_id: string | null;
  prompt: string;
  template: string;
  recipe_id: string | null;
  preset_ids: string[];
  look_id: string | null;
  outfit_id: string | null;
  outfit_reference_path: string | null;
  reference_id: string | null;
  identity_strength: "balanced" | "strong";
  aspect_ratio: "1:1" | "3:4" | "4:3" | "16:9" | "9:16";
  quality_profile: "fast" | "high";
  steps: number | null;
  sampler: "auto" | "euler" | "ddim" | "dpmpp_2m";
  size_profile: "auto" | "768" | "1024";
  lora_path: string | null;
  lora_scale: number;
  seed: number | null;
  status: "queued" | "preparing" | "generating" | "post_processing" | "complete" | "failed" | "cancelled" | "interrupted";
  progress: number;
  message: string;
  created_at: string;
  updated_at: string;
  asset: Asset | null;
  error: string | null;
};

export type UserTemplate = {
  id: string;
  name: string;
  description: string;
  scope: "global" | "character";
  character_id: string | null;
  template: string;
  prompt: string;
  preset_ids: string[];
  is_builtin: boolean;
  created_at: string;
  updated_at: string;
};

export type UserPreset = PresetManifest & {
  created_at: string;
  updated_at: string;
};

export type Collection = {
  id: string;
  name: string;
  description: string;
  character_id: string | null;
  template_ids: string[];
  preset_ids: string[];
  created_at: string;
  updated_at: string;
};
let sessionToken: string | null = null;
let sessionTokenPromise: Promise<string> | null = null;

async function getSessionToken(): Promise<string> {
  if (sessionToken) return sessionToken;
  if (!sessionTokenPromise) {
    sessionTokenPromise = fetch(backendUrl + "/api/v1/session")
      .then(async (response) => {
        if (!response.ok) throw new Error("Unable to start a local Character Studio session.");
        const payload = (await response.json()) as { token?: string };
        if (!payload.token) throw new Error("The backend did not return a local session token.");
        sessionToken = payload.token;
        return payload.token;
      })
      .finally(() => {
        sessionTokenPromise = null;
      });
  }
  return sessionTokenPromise;
}

function resetSessionToken(): void {
  sessionToken = null;
  sessionTokenPromise = null;
}

export const backendUrl =
  import.meta.env.VITE_BACKEND_URL ?? "http://127.0.0.1:8787";

async function request<T>(path: string, init?: RequestInit, canRefreshSession = true): Promise<T> {
  const token = await getSessionToken();
  const response = await fetch(backendUrl + path, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      "X-Character-Studio-Session": token,
      ...(init?.headers ?? {}),
    },
  });

  if (response.status === 401 && canRefreshSession) {
    resetSessionToken();
    return request<T>(path, init, false);
  }

  if (!response.ok) {
    const payload = (await response.json().catch(() => null)) as
      | { error?: { message?: string } }
      | null;
    throw new Error(payload?.error?.message ?? "Backend returned HTTP " + response.status);
  }

  return (await response.json()) as T;
}

export async function fetchHealth(signal?: AbortSignal): Promise<HealthResponse> {
  const response = await fetch(backendUrl + "/api/v1/health", { signal });
  if (!response.ok) {
    throw new Error("Backend returned HTTP " + response.status);
  }
  return (await response.json()) as HealthResponse;
}

export async function fetchHardware(signal?: AbortSignal): Promise<HardwareResponse> {
  const response = await fetch(backendUrl + "/api/v1/runtime/hardware", { signal });
  if (!response.ok) {
    throw new Error("Backend returned HTTP " + response.status);
  }
  return (await response.json()) as HardwareResponse;
}

export function fetchRuntimeRegistry(): Promise<RuntimeRegistry> {
  return request<RuntimeRegistry>("/api/v1/runtime/registry");
}

export function fetchModelArtifact(modelId: string): Promise<ModelArtifactManifest> {
  return request<ModelArtifactManifest>("/api/v1/models/" + encodeURIComponent(modelId) + "/artifact");
}

export function fetchLoraCatalog(modelId: string): Promise<LoraCatalog> {
  return request<LoraCatalog>("/api/v1/models/" + encodeURIComponent(modelId) + "/loras");
}

export function fetchModelDownload(modelId: string): Promise<ModelDownloadResponse> {
  return request<ModelDownloadResponse>("/api/v1/models/" + encodeURIComponent(modelId) + "/download");
}

export function startModelDownload(modelId: string): Promise<ModelDownloadResponse> {
  return request<ModelDownloadResponse>("/api/v1/models/" + encodeURIComponent(modelId) + "/download", {
    method: "POST",
  });
}

export function importModelArtifact(
  modelId: string,
  sourcePath: string,
  expectedSha256: string | null = null,
): Promise<ModelArtifactManifest> {
  return request<ModelArtifactManifest>("/api/v1/models/" + encodeURIComponent(modelId) + "/artifact/import", {
    method: "POST",
    body: JSON.stringify({ source_path: sourcePath, expected_sha256: expectedSha256 }),
  });
}

export function referenceModelArtifact(
  modelId: string,
  sourcePath: string,
  expectedSha256: string | null = null,
): Promise<ModelArtifactManifest> {
  return request<ModelArtifactManifest>("/api/v1/models/" + encodeURIComponent(modelId) + "/artifact/reference", {
    method: "POST",
    body: JSON.stringify({ source_path: sourcePath, expected_sha256: expectedSha256 }),
  });
}

export function verifyModelArtifact(modelId: string): Promise<ModelArtifactManifest> {
  return request<ModelArtifactManifest>("/api/v1/models/" + encodeURIComponent(modelId) + "/artifact/verify", {
    method: "POST",
  });
}

export function repairModelArtifact(modelId: string): Promise<ModelArtifactManifest> {
  return request<ModelArtifactManifest>("/api/v1/models/" + encodeURIComponent(modelId) + "/artifact/repair", {
    method: "POST",
  });
}

export function disableModelArtifact(modelId: string): Promise<ModelArtifactManifest> {
  return request<ModelArtifactManifest>("/api/v1/models/" + encodeURIComponent(modelId) + "/artifact/disable", {
    method: "POST",
    body: JSON.stringify({ confirm: true }),
  });
}

export type ModelArtifactActionResponse = {
  model_id: string;
  action: "disabled" | "uninstalled";
  message: string;
};

export function uninstallModelArtifact(modelId: string): Promise<ModelArtifactActionResponse> {
  return request<ModelArtifactActionResponse>("/api/v1/models/" + encodeURIComponent(modelId) + "/artifact", {
    method: "DELETE",
    body: JSON.stringify({ confirm: true }),
  });
}
export function fetchModelRegistry(): Promise<ModelRegistry> {
  return request<ModelRegistry>("/api/v1/models");
}

export function fetchModelAdapters(): Promise<ModelAdapterRegistry> {
  return request<ModelAdapterRegistry>("/api/v1/models/adapters");
}

export function fetchIdentityAdapters(): Promise<IdentityAdapterRegistry> {
  return request<IdentityAdapterRegistry>("/api/v1/identity/adapters");
}

export function fetchCapabilities(): Promise<CapabilityResolution> {
  return request<CapabilityResolution>("/api/v1/runtime/capabilities");
}

export function resolveCapabilities(modelId: string | null = null): Promise<CapabilityResolution> {
  return request<CapabilityResolution>("/api/v1/runtime/capabilities/resolve", {
    method: "POST",
    body: JSON.stringify({ model_id: modelId, task: "portrait" }),
  });
}

export function fetchModelLifecycle(): Promise<ModelLifecycle> {
  return request<ModelLifecycle>("/api/v1/runtime/model");
}

export function loadModel(
  modelId: string | null,
  executionMode: "auto" | "cpu" | "cuda" = "auto",
): Promise<ModelLifecycle> {
  return request<ModelLifecycle>("/api/v1/runtime/model/load", {
    method: "POST",
    body: JSON.stringify({ model_id: modelId, execution_mode: executionMode }),
  });
}

export function unloadModel(): Promise<ModelLifecycle> {
  return request<ModelLifecycle>("/api/v1/runtime/model/unload", { method: "POST" });
}

export function fetchWorkerStatus(): Promise<WorkerStatus> {
  return request<WorkerStatus>("/api/v1/runtime/worker");
}

export function startWorker(runtimeId: string): Promise<WorkerStatus> {
  return request<WorkerStatus>("/api/v1/runtime/worker/start", {
    method: "POST",
    body: JSON.stringify({ runtime_id: runtimeId }),
  });
}

export function restartWorker(): Promise<WorkerStatus> {
  return request<WorkerStatus>("/api/v1/runtime/worker/restart", { method: "POST" });
}

export function stopWorker(): Promise<WorkerStatus> {
  return request<WorkerStatus>("/api/v1/runtime/worker/stop", { method: "POST" });
}

export function listCatalog(): Promise<Catalog> {
  return request<Catalog>("/api/v1/catalog");
}

export function listCharacters(): Promise<Character[]> {
  return request<Character[]>("/api/v1/characters");
}

export function createCharacter(name: string, description: string): Promise<Character> {
  return request<Character>("/api/v1/characters", {
    method: "POST",
    body: JSON.stringify({ name, description }),
  });
}

export function listOutfits(characterId: string): Promise<Outfit[]> {
  return request<Outfit[]>("/api/v1/characters/" + characterId + "/outfits");
}

export function createOutfit(
  characterId: string,
  name: string,
  description: string,
  referenceData: string | null = null,
): Promise<Outfit> {
  return request<Outfit>("/api/v1/characters/" + characterId + "/outfits", {
    method: "POST",
    body: JSON.stringify({ name, description, prompt_fragments: [], negative_constraints: [], tags: [], reference_data: referenceData }),
  });
}

export function listLooks(characterId: string): Promise<Look[]> {
  return request<Look[]>("/api/v1/characters/" + characterId + "/looks");
}

export function createLook(
  characterId: string,
  name: string,
  description: string,
  hair: string,
  makeup: string,
  stylingNotes: string,
  defaultOutfitId: string | null,
): Promise<Look> {
  return request<Look>("/api/v1/characters/" + characterId + "/looks", {
    method: "POST",
    body: JSON.stringify({
      name,
      description,
      hair,
      makeup,
      styling_notes: stylingNotes,
      prompt_fragments: [],
      negative_constraints: [],
      default_outfit_id: defaultOutfitId,
    }),
  });
}
export function listRevisions(characterId: string): Promise<CharacterRevision[]> {
  return request<CharacterRevision[]>("/api/v1/characters/" + characterId + "/revisions");
}

export function restoreRevision(characterId: string, revisionId: string): Promise<CharacterRevision> {
  return request<CharacterRevision>(
    "/api/v1/characters/" + characterId + "/revisions/" + revisionId + "/restore",
    { method: "POST" },
  );
}
export function createReference(
  characterId: string,
  sourcePath: string,
  label: string,
  thumbnailData: string | null = null,
): Promise<Reference> {
  return request<Reference>("/api/v1/characters/" + characterId + "/references", {
    method: "POST",
    body: JSON.stringify({ source_path: sourcePath, label, thumbnail_data: thumbnailData }),
  });
}

export function listReferences(characterId: string): Promise<Reference[]> {
  return request<Reference[]>("/api/v1/characters/" + characterId + "/references");
}

export function setCanonicalReference(characterId: string, referenceId: string): Promise<Reference> {
  return request<Reference>(
    "/api/v1/characters/" + characterId + "/references/" + referenceId + "/canonical",
    { method: "POST" },
  );
}

export function reviewReference(characterId: string, referenceId: string, reviewStatus: "pending" | "approved" | "rejected"): Promise<Reference> {
  return request<Reference>(
    "/api/v1/characters/" + characterId + "/references/" + referenceId + "/review",
    { method: "POST", body: JSON.stringify({ status: reviewStatus }) },
  );
}

export function outfitReferenceUrl(characterId: string, outfitId: string): string {
  return backendUrl + "/api/v1/characters/" + characterId + "/outfits/" + outfitId + "/reference";
}

export function referenceThumbnailUrl(characterId: string, referenceId: string): string {
  return backendUrl + "/api/v1/characters/" + characterId + "/references/" + referenceId + "/thumbnail?v=2";
}

export function submitGeneration(
  characterId: string,
  prompt: string,
  seed: number | null,
  template = "character_portrait",
  recipeId: string | null = null,
  presetIds: string[] = [],
  lookId: string | null = null,
  outfitId: string | null = null,
  referenceId: string | null = null,
  identityStrength: "balanced" | "strong" = "balanced",
  aspectRatio: "1:1" | "3:4" | "4:3" | "16:9" | "9:16" = "1:1",
  qualityProfile: "fast" | "high" = "fast",
  steps: number | null = null,
  sampler: "auto" | "euler" | "ddim" | "dpmpp_2m" = "auto",
  sizeProfile: "auto" | "768" | "1024" = "auto",
  loraPath: string | null = null,
  loraScale = 0.8,
  modelId: string | null = null,
): Promise<GenerationJob> {
  return request<GenerationJob>("/api/v1/generations", {
    method: "POST",
    body: JSON.stringify({
      character_id: characterId,
      model_id: modelId,
      prompt,
      template,
      recipe_id: recipeId,
      preset_ids: presetIds,
      look_id: lookId,
      outfit_id: outfitId,
      reference_id: referenceId,
      identity_strength: identityStrength,
      aspect_ratio: aspectRatio,
      quality_profile: qualityProfile,
      steps,
      sampler,
      size_profile: sizeProfile,
      lora_path: loraPath,
      lora_scale: loraScale,
      seed,
    }),
  });
}

export function listUserTemplates(characterId?: string): Promise<UserTemplate[]> {
  const query = characterId ? "?character_id=" + encodeURIComponent(characterId) : "";
  return request<UserTemplate[]>("/api/v1/templates" + query);
}

export function saveJobAsTemplate(
  jobId: string,
  name: string,
  scope: "global" | "character",
  characterId: string | null,
  description = "",
): Promise<UserTemplate> {
  return request<UserTemplate>("/api/v1/jobs/" + jobId + "/save-template", {
    method: "POST",
    body: JSON.stringify({ name, description, scope, character_id: characterId }),
  });
}

export function updateUserTemplate(
  templateId: string,
  payload: Partial<Pick<UserTemplate, "name" | "description" | "scope" | "character_id" | "template" | "prompt" | "preset_ids">>,
): Promise<UserTemplate> {
  return request<UserTemplate>("/api/v1/templates/" + templateId, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function listUserPresets(): Promise<UserPreset[]> {
  return request<UserPreset[]>("/api/v1/user-presets");
}

export function createUserPreset(
  name: string,
  presetIds: string[],
  catalog: Catalog,
): Promise<UserPreset> {
  const settings = Object.fromEntries(
    catalog.presets
      .filter((preset) => presetIds.includes(preset.id))
      .flatMap((preset) => Object.entries(preset.settings)),
  );
  return request<UserPreset>("/api/v1/user-presets", {
    method: "POST",
    body: JSON.stringify({
      name,
      description: "Saved creative settings from the Create workspace.",
      category: "Creative stack",
      tags: ["saved", "creative"],
      settings,
    }),
  });
}

export function listCollections(): Promise<Collection[]> {
  return request<Collection[]>("/api/v1/collections");
}

export function createCollection(
  name: string,
  description: string,
  characterId: string | null,
  templateIds: string[],
  presetIds: string[],
): Promise<Collection> {
  return request<Collection>("/api/v1/collections", {
    method: "POST",
    body: JSON.stringify({ name, description, character_id: characterId, template_ids: templateIds, preset_ids: presetIds }),
  });
}
export function listJobs(limit = 100, offset = 0): Promise<GenerationJob[]> {
  return request<GenerationJob[]>("/api/v1/jobs?limit=" + limit + "&offset=" + offset);
}

export function cancelJob(jobId: string): Promise<GenerationJob> {
  return request<GenerationJob>("/api/v1/jobs/" + jobId + "/cancel", {
    method: "POST",
  });
}

export function retryJob(jobId: string): Promise<GenerationJob> {
  return request<GenerationJob>("/api/v1/jobs/" + jobId + "/retry", {
    method: "POST",
  });
}

export function listLibrary(limit = 100, offset = 0): Promise<GenerationJob[]> {
  return request<GenerationJob[]>("/api/v1/library?limit=" + limit + "&offset=" + offset);
}

export function reviewJob(
  jobId: string,
  reviewStatus: "kept" | "rejected",
): Promise<GenerationJob> {
  return request<GenerationJob>("/api/v1/jobs/" + jobId + "/review", {
    method: "POST",
    body: JSON.stringify({ status: reviewStatus }),
  });
}

export function promoteJobToReference(jobId: string, confirmCanonical: boolean): Promise<Reference> {
  return request<Reference>("/api/v1/jobs/" + jobId + "/promote-to-reference", {
    method: "POST",
    body: JSON.stringify({ confirm_canonical: confirmCanonical }),
  });
}

export function jobPreviewUrl(jobId: string): string {
  return backendUrl + "/api/v1/jobs/" + jobId + "/preview";
}

export function connectJobEvents(
  jobId: string,
  onEvent: (job: GenerationJob) => void,
  onError: () => void,
): () => void {
  let socket: WebSocket | null = null;
  let closed = false;
  void getSessionToken()
    .then((token) => {
      if (closed) return;
      const websocketBase = backendUrl.replace(/^http/, "ws");
      socket = new WebSocket(
        websocketBase + "/api/v1/ws/jobs/" + jobId + "?session_token=" + encodeURIComponent(token),
      );
      socket.addEventListener("message", (event) => {
        onEvent(JSON.parse(event.data) as GenerationJob);
      });
      socket.addEventListener("error", onError);
    })
    .catch(onError);

  return () => {
    closed = true;
    socket?.close();
  };
}
