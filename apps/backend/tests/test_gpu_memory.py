from character_studio_backend.gpu_memory import GpuMemoryManager
from character_studio_backend.schemas import GpuInfo, HardwareResponse, ModelManifest


def make_model(minimum_vram_mb: int | None) -> ModelManifest:
    return ModelManifest(
        id="test-model",
        name="Test model",
        version="1.0.0",
        family="test",
        description="A test model manifest.",
        runtime_id="test-runtime",
        adapter_id="test-adapter",
        artifact_kind="checkpoint",
        source="local",
        capabilities=["portrait"],
        supported_tasks=["portrait"],
        precision_modes=["fp16"],
        minimum_vram_mb=minimum_vram_mb,
        requires_cuda=True,
        artifact_path="models/test.safetensors",
        is_builtin=False,
    )


def make_hardware(free_memory_mb: int | None) -> HardwareResponse:
    return HardwareResponse(
        platform="test",
        platform_release=None,
        python_version="3.12",
        cpu_name="test-cpu",
        cpu_count=8,
        memory_total_mb=32768,
        gpu_available=True,
        gpus=[
            GpuInfo(
                name="Test GPU",
                memory_total_mb=8192,
                memory_free_mb=free_memory_mb,
                driver_version="test-driver",
                cuda_version="12.0",
            )
        ],
        nvidia_smi_available=True,
        cuda_available=True,
        cuda_version="12.0",
        nvcc_available=True,
        nvcc_version="12.0",
        torch_available=True,
        torch_cuda_available=True,
        recommended_execution="cuda",
        detected_at="2026-08-15T00:00:00Z",
    )


def test_gpu_memory_preflight_reserves_memory_without_allocating() -> None:
    result = GpuMemoryManager().preflight(make_model(4096), "cuda", make_hardware(5000))

    assert result.passed is True
    assert result.available_memory_mb == 5000
    assert result.required_memory_mb == 4096
    assert result.reserve_memory_mb == 512


def test_gpu_memory_preflight_blocks_when_reserve_leaves_insufficient_memory() -> None:
    result = GpuMemoryManager().preflight(make_model(4096), "cuda", make_hardware(4500))

    assert result.passed is False
    assert "usable after reserve" in result.message


def test_cpu_preflight_does_not_require_gpu_memory() -> None:
    result = GpuMemoryManager().preflight(make_model(4096), "cpu", make_hardware(None))

    assert result.passed is True
    assert result.execution_mode == "cpu"
