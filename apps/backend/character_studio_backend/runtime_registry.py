"""Provider-neutral runtime manifests and deterministic local registry."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Iterable

from .hardware import HardwareDetector
from .schemas import (
    HardwareResponse,
    RuntimeEntry,
    RuntimeManifest,
    RuntimeRegistryResponse,
)


BUILT_IN_RUNTIME_MANIFESTS = (
    RuntimeManifest(
        id="mock-runtime",
        name="Mock Runtime",
        version="0.1.0",
        kind="mock",
        provider_id="mock",
        description="Deterministic local previews for testing the full workflow.",
        execution_modes=["cpu"],
        capabilities=["deterministic_preview", "svg_output", "job_lifecycle"],
        requires_cuda=False,
        requires_torch_cuda=False,
        is_builtin=True,
    ),
    RuntimeManifest(
        id="torch-cuda",
        name="PyTorch CUDA Runtime",
        version="0.1.0",
        kind="native",
        provider_id="torch",
        description="Reserved native runtime path for a verified PyTorch CUDA worker.",
        execution_modes=["cuda"],
        capabilities=["gpu_inference", "model_loading"],
        requires_cuda=True,
        requires_torch_cuda=True,
        is_builtin=True,
    ),
)


class RuntimeRegistry:
    """Resolve known runtime manifests against current local capabilities."""

    def __init__(
        self,
        hardware_detector: HardwareDetector | None = None,
        manifests: Iterable[RuntimeManifest] = BUILT_IN_RUNTIME_MANIFESTS,
    ) -> None:
        self._hardware_detector = hardware_detector or HardwareDetector()
        self._manifests: dict[str, RuntimeManifest] = {}
        for manifest in manifests:
            self.register(manifest)

    def register(self, manifest: RuntimeManifest) -> None:
        if manifest.id in self._manifests:
            raise ValueError(f"Runtime manifest '{manifest.id}' is already registered.")
        self._manifests[manifest.id] = manifest.model_copy(deep=True)

    def list_manifests(self) -> list[RuntimeManifest]:
        return [manifest.model_copy(deep=True) for manifest in self._manifests.values()]

    def snapshot(self) -> RuntimeRegistryResponse:
        hardware = self._hardware_detector.detect()
        entries = [self._evaluate(manifest, hardware) for manifest in self._manifests.values()]
        default_runtime_id = next(
            (entry.manifest.id for entry in entries if entry.status == "available"),
            None,
        )
        return RuntimeRegistryResponse(
            runtimes=entries,
            default_runtime_id=default_runtime_id,
            hardware=hardware,
            detected_at=datetime.now(timezone.utc),
        )

    @staticmethod
    def _evaluate(manifest: RuntimeManifest, hardware: HardwareResponse) -> RuntimeEntry:
        if manifest.requires_torch_cuda:
            if not hardware.torch_available:
                return RuntimeEntry(
                    manifest=manifest,
                    status="not_configured",
                    message="PyTorch is not installed in the active environment.",
                )
            if hardware.torch_cuda_available is not True:
                return RuntimeEntry(
                    manifest=manifest,
                    status="unavailable",
                    message="PyTorch is installed, but CUDA is not available to it.",
                )
        elif manifest.requires_cuda and not hardware.cuda_available:
            return RuntimeEntry(
                manifest=manifest,
                status="unavailable",
                message="No usable CUDA capability was detected.",
            )

        return RuntimeEntry(
            manifest=manifest,
            status="available",
            message="Manifest requirements are satisfied; worker integration is not configured yet."
            if manifest.kind != "mock"
            else "Available for deterministic local previews.",
        )
