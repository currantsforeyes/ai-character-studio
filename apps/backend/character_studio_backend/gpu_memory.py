"""Read-only GPU memory accounting and model preflight checks."""

from __future__ import annotations

from .schemas import GpuMemoryPreflightResponse, HardwareResponse, ModelManifest


class GpuMemoryManager:
    """Evaluate memory requirements without allocating GPU tensors or loading models."""

    reserve_memory_mb = 512

    def preflight(
        self,
        model: ModelManifest,
        execution_mode: str,
        hardware: HardwareResponse,
    ) -> GpuMemoryPreflightResponse:
        required_memory_mb = model.minimum_vram_mb
        if execution_mode == "cpu":
            return GpuMemoryPreflightResponse(
                execution_mode="cpu",
                required_memory_mb=required_memory_mb,
                reserve_memory_mb=self.reserve_memory_mb,
                passed=True,
                message="CPU execution does not require GPU memory.",
            )

        if execution_mode != "cuda":
            return GpuMemoryPreflightResponse(
                execution_mode="unknown",
                required_memory_mb=required_memory_mb,
                reserve_memory_mb=self.reserve_memory_mb,
                passed=False,
                message="GPU preflight cannot run until an execution mode is resolved.",
            )

        if not hardware.gpus:
            return GpuMemoryPreflightResponse(
                execution_mode="cuda",
                required_memory_mb=required_memory_mb,
                reserve_memory_mb=self.reserve_memory_mb,
                passed=False,
                message="CUDA execution was requested, but no GPU was detected.",
            )

        selected_gpu = max(
            hardware.gpus,
            key=lambda gpu: gpu.memory_free_mb or gpu.memory_total_mb or 0,
        )
        total_memory_mb = selected_gpu.memory_total_mb
        available_memory_mb = selected_gpu.memory_free_mb or total_memory_mb
        if available_memory_mb is None:
            return GpuMemoryPreflightResponse(
                execution_mode="cuda",
                gpu_name=selected_gpu.name,
                required_memory_mb=required_memory_mb,
                reserve_memory_mb=self.reserve_memory_mb,
                passed=False,
                message="GPU memory could not be measured safely.",
            )

        effective_available_mb = max(0, available_memory_mb - self.reserve_memory_mb)
        if required_memory_mb is not None and effective_available_mb < required_memory_mb:
            return GpuMemoryPreflightResponse(
                execution_mode="cuda",
                gpu_name=selected_gpu.name,
                total_memory_mb=total_memory_mb,
                available_memory_mb=available_memory_mb,
                required_memory_mb=required_memory_mb,
                reserve_memory_mb=self.reserve_memory_mb,
                passed=False,
                message=(
                    f"GPU memory preflight failed: {effective_available_mb} MB usable after reserve, "
                    f"{required_memory_mb} MB required."
                ),
            )

        return GpuMemoryPreflightResponse(
            execution_mode="cuda",
            gpu_name=selected_gpu.name,
            total_memory_mb=total_memory_mb,
            available_memory_mb=available_memory_mb,
            required_memory_mb=required_memory_mb,
            reserve_memory_mb=self.reserve_memory_mb,
            passed=True,
            message="GPU memory preflight passed without allocating or loading the model.",
        )
