"""Model adapter protocol and registry for provider-specific execution paths."""

from __future__ import annotations

import importlib.util

from pathlib import Path
from typing import Iterable, Protocol

from .providers import MockGenerationProvider
from .repositories import AssetRecord, CharacterRecord
from .runtime_registry import RuntimeRegistry
from .schemas import (
    GenerationRequest,
    ModelAdapterManifest,
    ModelAdapterEntry,
    ModelAdapterRegistryResponse,
    ModelManifest,
)


class ModelAdapter(Protocol):
    """Protocol implemented by model-family-specific execution adapters."""

    manifest: ModelAdapterManifest

    def supports(self, model: ModelManifest) -> bool: ...

    async def generate(
        self,
        request: GenerationRequest,
        character: CharacterRecord,
        model: ModelManifest,
        job_id: str,
        output_root: Path,
    ) -> AssetRecord: ...


MOCK_ADAPTER_MANIFEST = ModelAdapterManifest(
    id="mock-adapter",
    name="Mock Model Adapter",
    version="0.1.0",
    family="mock",
    runtime_id="mock-runtime",
    description="Adapter for deterministic local preview generation.",
    capabilities=["deterministic_preview", "svg_output"],
    is_builtin=True,
)

TORCH_ADAPTER_MANIFEST = ModelAdapterManifest(
    id="torch-diffusion-adapter",
    name="PyTorch Diffusion Adapter",
    version="0.1.0",
    family="diffusion",
    runtime_id="torch-cuda",
    description="Dependency-aware adapter boundary for a verified native diffusion model.",
    capabilities=["text_to_image", "model_loading", "cuda_inference"],
    is_builtin=True,
)

class TorchDiffusionAdapter:
    """Readiness boundary for an explicitly approved PyTorch/Diffusers path."""

    manifest = TORCH_ADAPTER_MANIFEST

    @staticmethod
    def availability() -> tuple[bool, str]:
        missing = [
            package
            for package in ("torch", "diffusers")
            if importlib.util.find_spec(package) is None
        ]
        if missing:
            return False, "Native adapter dependencies are not installed: " + ", ".join(missing) + "."
        return True, "PyTorch/Diffusers adapter dependencies are installed; runtime and artifact checks still apply."

    def supports(self, model: ModelManifest) -> bool:
        return (
            model.adapter_id == self.manifest.id
            and model.family == "diffusion"
            and model.artifact_kind in {"checkpoint", "directory"}
        )

    async def generate(
        self,
        request: GenerationRequest,
        character: CharacterRecord,
        model: ModelManifest,
        job_id: str,
        output_root: Path,
    ) -> AssetRecord:
        raise RuntimeError(
            "Native generation is not enabled until the approved worker runtime "
            "loads a verified PyTorch/Diffusers pipeline."
        )

BUILT_IN_ADAPTER_MANIFESTS = (MOCK_ADAPTER_MANIFEST, TORCH_ADAPTER_MANIFEST)


class MockModelAdapter:
    manifest = MOCK_ADAPTER_MANIFEST

    def __init__(self) -> None:
        self._provider = MockGenerationProvider()

    def supports(self, model: ModelManifest) -> bool:
        return model.adapter_id == self.manifest.id and model.family == self.manifest.family

    async def generate(
        self,
        request: GenerationRequest,
        character: CharacterRecord,
        model: ModelManifest,
        job_id: str,
        output_root: Path,
    ) -> AssetRecord:
        if not self.supports(model):
            raise ValueError(f"Adapter '{self.manifest.id}' does not support model '{model.id}'.")
        return await self._provider.generate(request, character, job_id, output_root)


class ModelAdapterRegistry:
    """Resolve registered adapter implementations against runtime capabilities."""

    def __init__(
        self,
        runtime_registry: RuntimeRegistry,
        adapters: Iterable[ModelAdapter] | None = None,
        manifests: Iterable[ModelAdapterManifest] = BUILT_IN_ADAPTER_MANIFESTS,
    ) -> None:
        self.runtime_registry = runtime_registry
        self._manifests: dict[str, ModelAdapterManifest] = {}
        self._implementations: dict[str, ModelAdapter] = {}
        for manifest in manifests:
            self.register_manifest(manifest)
        for adapter in adapters or (MockModelAdapter(), TorchDiffusionAdapter()):
            self.register(adapter)

    def register_manifest(self, manifest: ModelAdapterManifest) -> None:
        if manifest.id in self._manifests:
            raise ValueError(f"Model adapter manifest '{manifest.id}' is already registered.")
        self._manifests[manifest.id] = manifest.model_copy(deep=True)

    def register(self, adapter: ModelAdapter) -> None:
        if adapter.manifest.id not in self._manifests:
            self.register_manifest(adapter.manifest)
        if adapter.manifest.id in self._implementations:
            raise ValueError(f"Model adapter '{adapter.manifest.id}' is already registered.")
        self._implementations[adapter.manifest.id] = adapter

    @staticmethod
    def _adapter_availability(adapter: ModelAdapter) -> tuple[bool, str | None]:
        checker = getattr(adapter, "availability", None)
        if checker is None:
            return True, None
        available, message = checker()
        return available, message

    def snapshot(self) -> ModelAdapterRegistryResponse:
        runtime_snapshot = self.runtime_registry.snapshot()
        runtime_by_id = {entry.manifest.id: entry for entry in runtime_snapshot.runtimes}
        entries: list[ModelAdapterEntry] = []
        for manifest in self._manifests.values():
            runtime = runtime_by_id.get(manifest.runtime_id)
            if runtime is None:
                status = "unavailable"
                message = f"Required runtime '{manifest.runtime_id}' is not registered."
            elif runtime.status != "available":
                status = runtime.status
                message = runtime.message
            elif manifest.id not in self._implementations:
                status = "not_configured"
                message = "Protocol manifest is registered, but no implementation is installed yet."
            else:
                adapter_available, adapter_message = self._adapter_availability(self._implementations[manifest.id])
                if not adapter_available:
                    status = "not_configured"
                    message = adapter_message or "Adapter dependencies are not available."
                else:
                    status = "available"
                    message = adapter_message or "Adapter protocol is registered and runtime requirements are satisfied."
            entries.append(ModelAdapterEntry(manifest=manifest, status=status, message=message))

        default_adapter_id = next(
            (entry.manifest.id for entry in entries if entry.status == "available"),
            None,
        )
        return ModelAdapterRegistryResponse(
            adapters=entries,
            default_adapter_id=default_adapter_id,
            runtime_registry=runtime_snapshot,
            detected_at=runtime_snapshot.detected_at,
        )
