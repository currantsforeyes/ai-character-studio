"""Identity adapter protocol and registry for reference-conditioned generation."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Iterable, Literal, Protocol

from .repositories import CharacterRecord, ReferenceRecord
from .runtime_paths import default_model_cache_root
from .runtime_registry import RuntimeRegistry
from .schemas import (
    IdentityAdapterEntry,
    IdentityAdapterManifest,
    IdentityAdapterRegistryResponse,
    IdentityConditioning,
)



def _native_identity_path() -> Path:
    """Resolve the configured adapter or this project's canonical model-cache folder."""
    configured = os.environ.get("CHARACTER_STUDIO_NATIVE_IDENTITY_ADAPTER_PATH", "").strip()
    if configured:
        return Path(configured).expanduser().resolve()
    return default_model_cache_root() / "ip-adapter-plus-sdxl"
class IdentityAdapter(Protocol):
    """Protocol for adapters that turn selected references into identity conditioning."""

    manifest: IdentityAdapterManifest

    def supports(
        self,
        character: CharacterRecord,
        references: list[ReferenceRecord],
        strength: Literal["balanced", "strong"],
    ) -> bool: ...

    def prepare_conditioning(
        self,
        character: CharacterRecord,
        references: list[ReferenceRecord],
        strength: Literal["balanced", "strong"],
        revision_id: str | None = None,
    ) -> IdentityConditioning: ...


REFERENCE_METADATA_MANIFEST = IdentityAdapterManifest(
    id="reference-metadata-adapter",
    name="Reference Metadata Adapter",
    version="0.1.0",
    family="reference_metadata",
    runtime_id="mock-runtime",
    description="Records the selected reference and identity strength metadata.",
    capabilities=["reference_selection", "strength_mapping", "manifest_binding"],
    supported_strengths=["balanced", "strong"],
    requires_approved_references=False,
    is_builtin=True,
)

NATIVE_IDENTITY_MANIFEST = IdentityAdapterManifest(
    id="native-identity-placeholder",
    name="Native Identity Adapter",
    version="0.1.0",
    family="native_identity",
    runtime_id="torch-cuda",
    description="Uses the selected local reference image with the native SDXL IP-Adapter.",
    capabilities=["reference_embedding", "identity_conditioning", "cuda_inference"],
    supported_strengths=["balanced", "strong"],
    requires_approved_references=False,
    is_builtin=True,
)

BUILT_IN_IDENTITY_ADAPTER_MANIFESTS = (
    REFERENCE_METADATA_MANIFEST,
    NATIVE_IDENTITY_MANIFEST,
)


class ReferenceMetadataAdapter:
    manifest = REFERENCE_METADATA_MANIFEST

    def supports(
        self,
        character: CharacterRecord,
        references: list[ReferenceRecord],
        strength: Literal["balanced", "strong"],
    ) -> bool:
        return (
            bool(references)
            and strength in self.manifest.supported_strengths
            and all(reference.character_id == character.id for reference in references)
        )

    def prepare_conditioning(
        self,
        character: CharacterRecord,
        references: list[ReferenceRecord],
        strength: Literal["balanced", "strong"],
        revision_id: str | None = None,
    ) -> IdentityConditioning:
        if not self.supports(character, references, strength):
            raise ValueError("Identity conditioning requires a reference owned by the character.")
        return IdentityConditioning(
            adapter_id=self.manifest.id,
            character_id=character.id,
            revision_id=revision_id,
            reference_ids=[reference.id for reference in references],
            reference_paths=[reference.source_path for reference in references],
            strength=strength,
            message="The selected reference is bound as explicit identity context; no model inference was run.",
        )


def native_identity_readiness_message() -> str:
    """Describe the configured native identity artifact without loading weights."""
    path = _native_identity_path()
    if not path.exists():
        return f"Native identity adapter path does not exist: {path}"
    if not path.is_dir():
        return "Native identity adapter path must be a directory containing the adapter files."
    weights = sorted(path.glob("*.safetensors"))
    adapter_subfolder = path / "sdxl_models"
    if adapter_subfolder.is_dir():
        weights.extend(sorted(adapter_subfolder.glob("*.safetensors")))
    if not weights:
        return f"Native identity adapter directory contains no .safetensors weights: {path}"
    image_encoder = path / "image_encoder"
    if not image_encoder.is_dir():
        image_encoder = adapter_subfolder / "image_encoder"
    if not (image_encoder / "config.json").is_file():
        return f"Native identity image encoder config.json is missing under: {path}"
    if not any((image_encoder / name).is_file() for name in ("model.safetensors", "pytorch_model.bin")):
        return f"Native identity image encoder weights are missing under: {image_encoder}"
    return (
        f"Native identity weights detected at {path}; native worker binding is available for explicit native jobs. "
        "A Diffusers pipeline with IP-Adapter support and a selected local reference image is required."
    )


class NativeIdentityAdapter:
    """Optional IP-Adapter binding descriptor for the native SDXL worker."""

    manifest = NATIVE_IDENTITY_MANIFEST

    @staticmethod
    def _artifact_path() -> Path | None:
        path = _native_identity_path()
        return path if path.exists() else None

    @staticmethod
    def _reference_file_path(reference: ReferenceRecord) -> Path | None:
        for candidate in (reference.source_path, reference.thumbnail_path):
            if candidate:
                path = Path(candidate).expanduser().resolve()
                if path.is_file():
                    return path
        return None

    def readiness_message(self) -> str:
        return native_identity_readiness_message()

    def ready(self) -> bool:
        return self.readiness_message().startswith("Native identity weights detected at ")

    def supports(
        self,
        character: CharacterRecord,
        references: list[ReferenceRecord],
        strength: Literal["balanced", "strong"],
    ) -> bool:
        return (
            self.ready()
            and bool(references)
            and strength in self.manifest.supported_strengths
            and all(
                reference.character_id == character.id
                and self._reference_file_path(reference) is not None
                for reference in references
            )
        )

    def prepare_conditioning(
        self,
        character: CharacterRecord,
        references: list[ReferenceRecord],
        strength: Literal["balanced", "strong"],
        revision_id: str | None = None,
    ) -> IdentityConditioning:
        if not self.supports(character, references, strength):
            raise ValueError(
                "Native identity conditioning requires configured adapter weights and an accessible local reference file."
            )
        return IdentityConditioning(
            adapter_id=self.manifest.id,
            character_id=character.id,
            revision_id=revision_id,
            reference_ids=[reference.id for reference in references],
            reference_paths=[str(self._reference_file_path(reference)) for reference in references if self._reference_file_path(reference) is not None],
            strength=strength,
            message="Native IP-Adapter conditioning is prepared for the isolated worker.",
        )

class IdentityAdapterRegistry:
    """Resolve identity adapter manifests against runtime capabilities."""

    def __init__(
        self,
        runtime_registry: RuntimeRegistry,
        adapters: Iterable[IdentityAdapter] | None = None,
        manifests: Iterable[IdentityAdapterManifest] = BUILT_IN_IDENTITY_ADAPTER_MANIFESTS,
    ) -> None:
        self.runtime_registry = runtime_registry
        self._manifests: dict[str, IdentityAdapterManifest] = {}
        self._implementations: dict[str, IdentityAdapter] = {}
        for manifest in manifests:
            self.register_manifest(manifest)
        for adapter in adapters or (ReferenceMetadataAdapter(), NativeIdentityAdapter()):
            self.register(adapter)

    def register_manifest(self, manifest: IdentityAdapterManifest) -> None:
        if manifest.id in self._manifests:
            raise ValueError(f"Identity adapter manifest '{manifest.id}' is already registered.")
        self._manifests[manifest.id] = manifest.model_copy(deep=True)

    def register(self, adapter: IdentityAdapter) -> None:
        if adapter.manifest.id not in self._manifests:
            self.register_manifest(adapter.manifest)
        if adapter.manifest.id in self._implementations:
            raise ValueError(f"Identity adapter '{adapter.manifest.id}' is already registered.")
        self._implementations[adapter.manifest.id] = adapter

    def snapshot(self) -> IdentityAdapterRegistryResponse:
        runtime_snapshot = self.runtime_registry.snapshot()
        runtime_by_id = {entry.manifest.id: entry for entry in runtime_snapshot.runtimes}
        entries: list[IdentityAdapterEntry] = []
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
            elif hasattr(self._implementations[manifest.id], "ready") and not self._implementations[manifest.id].ready():
                status = "not_configured"
                message = self._implementations[manifest.id].readiness_message()
            else:
                status = "available"
                message = "Identity adapter protocol is registered and runtime requirements are satisfied."
            entries.append(IdentityAdapterEntry(manifest=manifest, status=status, message=message))

        default_adapter_id = next(
            (entry.manifest.id for entry in entries if entry.status == "available"),
            None,
        )
        return IdentityAdapterRegistryResponse(
            adapters=entries,
            default_adapter_id=default_adapter_id,
            runtime_registry=runtime_snapshot,
            detected_at=runtime_snapshot.detected_at,
        )
