"""Deterministic preflight resolution across models, runtimes and adapters."""

from __future__ import annotations

from datetime import datetime, timezone

from .gpu_memory import GpuMemoryManager
from .identity_adapters import IdentityAdapterRegistry
from .model_registry import ModelRegistry
from .schemas import (
    CapabilityResolveRequest,
    CapabilityResolutionResponse,
    GpuMemoryPreflightResponse,
)


class CapabilityResolver:
    """Resolve a capability plan without starting a worker or loading a model."""

    def __init__(
        self,
        model_registry: ModelRegistry,
        identity_adapter_registry: IdentityAdapterRegistry,
        gpu_memory_manager: GpuMemoryManager | None = None,
    ) -> None:
        self.model_registry = model_registry
        self.identity_adapter_registry = identity_adapter_registry
        self.gpu_memory_manager = gpu_memory_manager or GpuMemoryManager()

    def resolve(
        self,
        request: CapabilityResolveRequest | None = None,
    ) -> CapabilityResolutionResponse:
        request = request or CapabilityResolveRequest()
        model_snapshot = self.model_registry.snapshot()
        identity_snapshot = self.identity_adapter_registry.snapshot()
        reasons: list[str] = []
        warnings: list[str] = []

        model_entry = next(
            (
                entry
                for entry in model_snapshot.models
                if entry.manifest.id == (request.model_id or model_snapshot.default_model_id)
            ),
            None,
        )
        if model_entry is None:
            reasons.append("No registered model matches the requested capability plan.")
            return self._fallback_response(reasons, warnings)

        model = model_entry.manifest
        runtime_entry = next(
            (entry for entry in model_snapshot.runtime_registry.runtimes if entry.manifest.id == model.runtime_id),
            None,
        )
        if model_entry.status != "available":
            reasons.append(f"Model '{model.id}' is {model_entry.status}: {model_entry.message}")
        if request.task not in model.supported_tasks:
            reasons.append(f"Model '{model.id}' does not support task '{request.task}'.")

        resolved_execution = "unknown"
        if runtime_entry is None:
            reasons.append(f"Runtime '{model.runtime_id}' is not registered.")
        elif runtime_entry.status != "available":
            reasons.append(f"Runtime '{model.runtime_id}' is {runtime_entry.status}: {runtime_entry.message}")
        else:
            modes = runtime_entry.manifest.execution_modes
            if request.execution_mode == "auto":
                recommended = model_snapshot.runtime_registry.hardware.recommended_execution
                resolved_execution = recommended if recommended in modes else modes[0]
            elif request.execution_mode in modes:
                resolved_execution = request.execution_mode
            else:
                reasons.append(
                    f"Runtime '{model.runtime_id}' does not support {request.execution_mode} execution."
                )

        resolved_identity_id: str | None = None
        if request.require_identity or request.identity_adapter_id:
            resolved_identity_id = (
                request.identity_adapter_id
                or ("native-identity-placeholder" if model.id == "native-image-placeholder" else identity_snapshot.default_adapter_id)
            )
            identity_entry = next(
                (entry for entry in identity_snapshot.adapters if entry.manifest.id == resolved_identity_id),
                None,
            )
            if identity_entry is None:
                reasons.append("No registered identity adapter matches the requested capability plan.")
            else:
                if identity_entry.status != "available":
                    reasons.append(
                        f"Identity adapter '{identity_entry.manifest.id}' is {identity_entry.status}: "
                        f"{identity_entry.message}"
                    )


        memory_preflight = self.gpu_memory_manager.preflight(
            model,
            resolved_execution,
            model_snapshot.runtime_registry.hardware,
        )
        if not memory_preflight.passed:
            reasons.append(memory_preflight.message)

        if model.artifact_kind == "none":
            warnings.append("This plan uses the deterministic mock path; no native model inference will run.")
        if request.require_identity and resolved_identity_id:
            warnings.append("Identity conditioning remains explicit and does not mutate canonical identity.")

        return CapabilityResolutionResponse(
            capable=not reasons,
            model_id=model.id,
            runtime_id=model.runtime_id,
            model_adapter_id=model.adapter_id,
            identity_adapter_id=resolved_identity_id,
            execution_mode=resolved_execution,
            reasons=reasons,
            warnings=warnings,
            memory_preflight=memory_preflight,
            resolved_at=datetime.now(timezone.utc),
        )

    @staticmethod
    def _fallback_response(
        reasons: list[str],
        warnings: list[str],
    ) -> CapabilityResolutionResponse:
        return CapabilityResolutionResponse(
            capable=False,
            execution_mode="unknown",
            reasons=reasons,
            warnings=warnings,
            memory_preflight=GpuMemoryPreflightResponse(
                execution_mode="unknown",
                reserve_memory_mb=GpuMemoryManager.reserve_memory_mb,
                passed=False,
                message="Memory preflight was not run because no model could be resolved.",
            ),
            resolved_at=datetime.now(timezone.utc),
        )