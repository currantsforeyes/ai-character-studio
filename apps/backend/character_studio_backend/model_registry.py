"""Provider-neutral model manifests and deterministic compatibility evaluation."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Iterable

from .model_adapters import ModelAdapterRegistry
from .runtime_registry import RuntimeRegistry
from .schemas import ModelEntry, ModelManifest, ModelRegistryResponse


BUILT_IN_MODEL_MANIFESTS = (
    ModelManifest(
        id="mock-portrait-v1",
        name="Mock Portrait Preview",
        version="0.1.0",
        family="mock",
        description="Deterministic SVG preview model used to validate the end-to-end workflow.",
        runtime_id="mock-runtime",
        adapter_id="mock-adapter",
        artifact_kind="none",
        source="builtin",
        capabilities=["deterministic_preview", "portrait"],
        supported_tasks=["portrait", "character_sheet"],
        precision_modes=["none"],
        minimum_vram_mb=None,
        requires_cuda=False,
        artifact_path=None,
        is_builtin=True,
    ),
    ModelManifest(
        id="native-image-placeholder",
        name="SDXL Native Image",
        version="0.1.0",
        family="diffusion",
        description="Local SDXL diffusion model used for real text-to-image generation.",
        runtime_id="torch-cuda",
        adapter_id="torch-diffusion-adapter",
        artifact_kind="directory",
        source="local",
        capabilities=["text_to_image", "portrait", "scene"],
        supported_tasks=["portrait", "scene", "character_sheet"],
        precision_modes=["fp16", "bf16"],
        minimum_vram_mb=4096,
        requires_cuda=True,
        artifact_path=None,
        download_repo_id="stabilityai/stable-diffusion-xl-base-1.0",
        is_builtin=True,
    ),
    ModelManifest(
        id="z-image-turbo",
        name="Z-Image Turbo",
        version="1.0",
        family="diffusion",
        description="Fast local diffusion model for rapid text-to-image generation.",
        runtime_id="torch-cuda",
        adapter_id="torch-diffusion-adapter",
        artifact_kind="directory",
        source="local",
        capabilities=["text_to_image", "portrait", "scene", "fast_inference"],
        supported_tasks=["portrait", "scene", "character_sheet"],
        precision_modes=["bf16", "fp16"],
        minimum_vram_mb=4096,
        requires_cuda=True,
        artifact_path=None,
        download_repo_id="Tongyi-MAI/Z-Image-Turbo",
        is_builtin=True,
    ),
    ModelManifest(
        id="flux-schnell",
        pipeline_family="flux",
        name="FLUX.1 schnell",
        version="1.0",
        family="diffusion",
        description="Black Forest Labs FLUX.1 schnell for fast local text-to-image generation.",
        runtime_id="torch-cuda",
        adapter_id="torch-diffusion-adapter",
        artifact_kind="directory",
        source="local",
        capabilities=["text_to_image", "scene", "fast_inference"],
        supported_tasks=["portrait", "scene", "character_sheet"],
        precision_modes=["bf16", "fp16"],
        minimum_vram_mb=8192,
        requires_cuda=True,
        artifact_path=None,
        download_repo_id="black-forest-labs/FLUX.1-schnell",
        is_builtin=True,
    ),
    ModelManifest(
        id="flux-kontext",
        name="FLUX.1 Kontext",
        version="1.0",
        family="diffusion",
        description="Image-to-image and reference-guided editing with FLUX.1 Kontext Dev.",
        runtime_id="torch-cuda",
        adapter_id="torch-diffusion-adapter",
        artifact_kind="directory",
        source="local",
        capabilities=["text_to_image", "image_to_image", "reference_edit", "relighting", "style_transfer"],
        supported_tasks=["portrait", "scene", "character_sheet", "image_edit"],
        precision_modes=["bf16", "fp16"],
        model_format="diffusers",
        pipeline_family="flux_kontext",
        minimum_vram_mb=12288,
        requires_cuda=True,
        artifact_path=None,
        download_repo_id="black-forest-labs/FLUX.1-Kontext-dev",
        is_builtin=True,
    ),
) + tuple(
    ModelManifest(
        id=f"flux-schnell-gguf-{quant_id}",
        name=f"FLUX.1 schnell GGUF · {quant_label}",
        version="1.0",
        family="diffusion",
        description=f"Quantized FLUX.1 schnell transformer in GGUF format ({quant_label}; approximately {size_label}). Requires the local FLUX.1 schnell base pipeline.",
        runtime_id="torch-cuda",
        adapter_id="torch-diffusion-adapter",
        artifact_kind="checkpoint",
        source="local",
        capabilities=["text_to_image", "portrait", "scene", "fast_inference", "quantized", "gguf"],
        supported_tasks=["portrait", "scene", "character_sheet"],
        precision_modes=["bf16"],
        model_format="gguf",
        pipeline_family="flux",
        quantization=quant_label,
        base_model_id="flux-schnell",
        minimum_vram_mb=minimum_vram_mb,
        requires_cuda=True,
        artifact_path=None,
        download_repo_id="city96/FLUX.1-schnell-gguf",
        download_filename=filename,
        is_builtin=True,
    )
    for quant_id, quant_label, filename, size_label, minimum_vram_mb in (
        ("q2-k", "Q2_K · smallest", "flux1-schnell-Q2_K.gguf", "4.01 GB", 6144),
        ("q3-k-s", "Q3_K_S · budget", "flux1-schnell-Q3_K_S.gguf", "5.21 GB", 8192),
        ("q4-k-s", "Q4_K_S · balanced", "flux1-schnell-Q4_K_S.gguf", "6.78 GB", 8192),
        ("q5-k-s", "Q5_K_S · quality", "flux1-schnell-Q5_K_S.gguf", "8.26 GB", 12288),
        ("q8-0", "Q8_0 · highest fidelity", "flux1-schnell-Q8_0.gguf", "12.7 GB", 16384),
    )
)

class ModelRegistry:
    """Resolve registered model manifests without loading model artifacts."""

    def __init__(
        self,
        runtime_registry: RuntimeRegistry,
        adapter_registry: ModelAdapterRegistry | None = None,
        manifests: Iterable[ModelManifest] = BUILT_IN_MODEL_MANIFESTS,
    ) -> None:
        self.runtime_registry = runtime_registry
        self.adapter_registry = adapter_registry or ModelAdapterRegistry(runtime_registry)
        self._manifests: dict[str, ModelManifest] = {}
        for manifest in manifests:
            self.register(manifest)

    def register(self, manifest: ModelManifest) -> None:
        if manifest.id in self._manifests:
            raise ValueError(f"Model manifest '{manifest.id}' is already registered.")
        self._manifests[manifest.id] = manifest.model_copy(deep=True)

    def manifests(self) -> list[ModelManifest]:
        return [manifest.model_copy(deep=True) for manifest in self._manifests.values()]

    def update_artifact(self, model_id: str, artifact_path: str) -> ModelManifest:
        manifest = self._manifests.get(model_id)
        if manifest is None:
            raise KeyError(f"Model manifest '{model_id}' is not registered.")
        updated = manifest.model_copy(update={"artifact_path": artifact_path})
        self._manifests[model_id] = updated
        return updated.model_copy(deep=True)

    def clear_artifact(self, model_id: str) -> ModelManifest:
        manifest = self._manifests.get(model_id)
        if manifest is None:
            raise KeyError(f"Model manifest '{model_id}' is not registered.")
        updated = manifest.model_copy(update={"artifact_path": None})
        self._manifests[model_id] = updated
        return updated.model_copy(deep=True)
    def snapshot(self) -> ModelRegistryResponse:
        runtime_snapshot = self.runtime_registry.snapshot()
        adapter_snapshot = self.adapter_registry.snapshot()
        runtime_by_id = {entry.manifest.id: entry for entry in runtime_snapshot.runtimes}
        adapter_by_id = {entry.manifest.id: entry for entry in adapter_snapshot.adapters}
        gpu_memory_values = [
            gpu.memory_total_mb
            for gpu in runtime_snapshot.hardware.gpus
            if gpu.memory_total_mb is not None
        ]
        gpu_memory_mb = max(gpu_memory_values, default=None)
        entries = [
            self._evaluate(manifest, runtime_by_id, adapter_by_id, gpu_memory_mb, self._manifests)
            for manifest in self._manifests.values()
        ]
        default_model_id = next(
            (entry.manifest.id for entry in entries if entry.status == "available"),
            None,
        )
        return ModelRegistryResponse(
            models=entries,
            default_model_id=default_model_id,
            runtime_registry=runtime_snapshot,
            adapter_registry=adapter_snapshot,
            detected_at=datetime.now(timezone.utc),
        )

    @staticmethod
    def _evaluate(
        manifest: ModelManifest,
        runtime_by_id: dict[str, object],
        adapter_by_id: dict[str, object],
        memory_total_mb: int | None,
        manifests: dict[str, ModelManifest],
    ) -> ModelEntry:
        adapter = adapter_by_id.get(manifest.adapter_id)
        if adapter is None:
            return ModelEntry(
                manifest=manifest,
                status="unavailable",
                message=f"Required adapter '{manifest.adapter_id}' is not registered.",
            )
        if adapter.status == "not_configured":
            return ModelEntry(
                manifest=manifest,
                status="not_configured",
                message=adapter.message,
            )
        if adapter.status != "available":
            return ModelEntry(
                manifest=manifest,
                status="unavailable",
                message=adapter.message,
            )

        runtime = runtime_by_id.get(manifest.runtime_id)
        if runtime is None:
            return ModelEntry(
                manifest=manifest,
                status="unavailable",
                message=f"Required runtime '{manifest.runtime_id}' is not registered.",
            )

        if runtime.status == "not_configured":
            return ModelEntry(
                manifest=manifest,
                status="not_configured",
                message=runtime.message,
            )
        if runtime.status != "available":
            return ModelEntry(
                manifest=manifest,
                status="unavailable",
                message=runtime.message,
            )
        if manifest.minimum_vram_mb is not None and memory_total_mb is not None and memory_total_mb < manifest.minimum_vram_mb:
            return ModelEntry(
                manifest=manifest,
                status="unavailable",
                message=f"Detected system memory is below the {manifest.minimum_vram_mb} MB minimum estimate.",
            )
        if manifest.artifact_kind != "none" and not manifest.artifact_path:
            return ModelEntry(
                manifest=manifest,
                status="not_configured",
                message="Model artifact has not been imported or verified.",
            )
        if manifest.base_model_id:
            base_model = manifests.get(manifest.base_model_id)
            if base_model is None or not base_model.artifact_path:
                return ModelEntry(
                    manifest=manifest,
                    status="not_configured",
                    message=f"GGUF model requires the verified base model '{manifest.base_model_id}'.",
                )
        return ModelEntry(
            manifest=manifest,
            status="available",
            message="Manifest requirements are satisfied; worker-owned model lifecycle is available.",
        )
