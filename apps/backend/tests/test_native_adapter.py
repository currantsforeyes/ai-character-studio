import asyncio
from pathlib import Path
import threading
import time

import pytest

from character_studio_backend.model_registry import BUILT_IN_MODEL_MANIFESTS
from character_studio_backend.model_adapters import (
    TorchDiffusionAdapter,
)


def test_torch_diffusion_adapter_contract_is_explicitly_gated() -> None:
    adapter = TorchDiffusionAdapter()
    native_model = BUILT_IN_MODEL_MANIFESTS[1]

    assert adapter.supports(native_model) is True
    available, message = adapter.availability()
    assert isinstance(available, bool)
    assert message


def test_torch_diffusion_adapter_does_not_claim_generation_without_worker_pipeline() -> None:
    adapter = TorchDiffusionAdapter()

    with pytest.raises(RuntimeError, match="Native generation is not enabled"):
        asyncio.run(adapter.generate(None, None, BUILT_IN_MODEL_MANIFESTS[1], "test-job", Path(".")))

def test_gguf_checkpoint_import_and_verification(tmp_path: Path) -> None:
    from character_studio_backend.model_artifacts import ModelArtifactManager
    from character_studio_backend.model_registry import ModelRegistry
    from character_studio_backend.runtime_registry import RuntimeRegistry

    source = tmp_path / "flux1-schnell-Q4_K_S.gguf"
    source.write_bytes(b"gguf-test")
    manager = ModelArtifactManager(tmp_path / "data", ModelRegistry(RuntimeRegistry()))
    imported = manager.import_artifact("flux-schnell-gguf-q4-k-s", str(source))

    assert imported.artifact_kind == "checkpoint"
    assert imported.status == "imported"
    verified = manager.verify_artifact("flux-schnell-gguf-q4-k-s")
    assert verified.status == "verified"
    assert manager.resolve_artifact_path("flux-schnell-gguf-q4-k-s").is_file()


def test_gguf_download_fetches_one_selected_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import sys
    from types import SimpleNamespace

    from character_studio_backend.model_artifacts import ModelArtifactManager
    from character_studio_backend.model_registry import ModelRegistry
    from character_studio_backend.runtime_registry import RuntimeRegistry

    calls = {}
    def fake_download(**kwargs):
        calls.update(kwargs)
        target = Path(kwargs["local_dir"]) / kwargs["filename"]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"downloaded-gguf")
        return str(target)
    monkeypatch.setitem(sys.modules, "huggingface_hub", SimpleNamespace(hf_hub_download=fake_download, snapshot_download=None))
    manager = ModelArtifactManager(tmp_path / "data", ModelRegistry(RuntimeRegistry()))
    manager._download_worker("flux-schnell-gguf-q4-k-s")
    status = manager.download_status("flux-schnell-gguf-q4-k-s")

    assert calls["filename"] == "flux1-schnell-Q4_K_S.gguf"
    assert status.state == "complete"
    assert status.artifact is not None
    assert status.artifact.status == "verified"

def test_external_diffusers_directory_reference_is_verified_without_copy(tmp_path: Path) -> None:
    from character_studio_backend.model_artifacts import ModelArtifactManager
    from character_studio_backend.model_registry import ModelRegistry
    from character_studio_backend.runtime_registry import RuntimeRegistry

    source = tmp_path / "sdxl"
    source.mkdir()
    (source / "model_index.json").write_text("{}", encoding="utf-8")
    manager = ModelArtifactManager(tmp_path / "data", ModelRegistry(RuntimeRegistry()))
    imported = manager.reference_artifact("native-image-placeholder", str(source))

    assert imported.storage_mode == "external_reference"
    assert imported.status == "verified"
    verified = manager.verify_artifact("native-image-placeholder")
    assert verified.status == "verified"
    assert manager.resolve_artifact_path("native-image-placeholder") == source
def test_native_generation_failure_triggers_worker_recovery(tmp_path: Path) -> None:
    from datetime import datetime, timezone
    from unittest.mock import Mock

    from character_studio_backend.providers import WorkerGenerationProvider
    from character_studio_backend.repositories import CharacterRecord
    from character_studio_backend.schemas import (
        GenerationRequest,
        ModelLifecycleResponse,
        ModelLifecycleState,
    )

    supervisor = Mock()
    supervisor.model_status.return_value = ModelLifecycleResponse(
        state=ModelLifecycleState.LOADED,
        model_id="native-image-placeholder",
        runtime_id="torch-cuda",
        adapter_id="torch-diffusion-adapter",
        execution_mode="cuda",
        message="loaded",
        updated_at=datetime.now(timezone.utc),
    )
    supervisor.generate_image.side_effect = RuntimeError(
        "Native image generation failed: CUDA out of memory."
    )
    supervisor.recover_native_model.return_value = supervisor.model_status.return_value
    provider = WorkerGenerationProvider(supervisor)
    request = GenerationRequest(
        character_id="character-1",
        prompt="portrait",
        seed=123,
    )
    character = CharacterRecord(
        id="character-1",
        name="Test Character",
        description="",
        created_at=datetime.now(timezone.utc),
    )

    with pytest.raises(RuntimeError, match="out of memory"):
        asyncio.run(provider.generate(request, character, "job-1", tmp_path))

    supervisor.recover_native_model.assert_called_once()

def test_native_identity_readiness_accepts_official_sdxl_layout(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    adapter_root = tmp_path / "ip-adapter-plus-sdxl"
    (adapter_root / "sdxl_models").mkdir(parents=True)
    (adapter_root / "image_encoder").mkdir()
    (adapter_root / "sdxl_models" / "ip-adapter-plus_sdxl_vit-h.safetensors").write_bytes(b"adapter")
    (adapter_root / "image_encoder" / "config.json").write_text("{}", encoding="utf-8")
    (adapter_root / "image_encoder" / "model.safetensors").write_bytes(b"encoder")
    monkeypatch.setenv("CHARACTER_STUDIO_NATIVE_IDENTITY_ADAPTER_PATH", str(adapter_root))

    from character_studio_backend.identity_adapters import native_identity_readiness_message

    assert native_identity_readiness_message().startswith("Native identity weights detected at ")


def test_native_generations_are_serialized(tmp_path: Path) -> None:
    from datetime import datetime, timezone

    from character_studio_backend.providers import WorkerGenerationProvider
    from character_studio_backend.repositories import AssetRecord, CharacterRecord
    from character_studio_backend.schemas import GenerationRequest, ModelLifecycleResponse, ModelLifecycleState

    lifecycle = ModelLifecycleResponse(
        state=ModelLifecycleState.LOADED,
        model_id="native-image-placeholder",
        runtime_id="torch-cuda",
        adapter_id="torch-diffusion-adapter",
        execution_mode="cuda",
        message="loaded",
        updated_at=datetime.now(timezone.utc),
    )

    class RecordingSupervisor:
        def __init__(self) -> None:
            self.active = 0
            self.maximum_active = 0
            self.lock = threading.Lock()

        def model_status(self):
            return lifecycle

        def generate_image(self, request, character, job_id, output_root, identity_conditioning):
            with self.lock:
                self.active += 1
                self.maximum_active = max(self.maximum_active, self.active)
            time.sleep(0.05)
            with self.lock:
                self.active -= 1
            return AssetRecord(job_id, str(output_root / f"{job_id}.png"), str(output_root / f"{job_id}.json"), 1)

    supervisor = RecordingSupervisor()
    provider = WorkerGenerationProvider(supervisor)
    request = GenerationRequest(character_id="character-1", model_id="native-image-placeholder", prompt="portrait")
    character = CharacterRecord("character-1", "Test", "", datetime.now(timezone.utc))

    async def run_both() -> None:
        await asyncio.gather(
            provider.generate(request, character, "job-1", tmp_path),
            provider.generate(request, character, "job-2", tmp_path),
        )

    asyncio.run(run_both())
    assert supervisor.maximum_active == 1


def test_native_cancellation_reaches_supervisor(tmp_path: Path) -> None:
    from datetime import datetime, timezone

    from character_studio_backend.providers import WorkerGenerationProvider
    from character_studio_backend.repositories import CharacterRecord
    from character_studio_backend.schemas import GenerationRequest, ModelLifecycleResponse, ModelLifecycleState

    lifecycle = ModelLifecycleResponse(
        state=ModelLifecycleState.LOADED,
        model_id="native-image-placeholder",
        runtime_id="torch-cuda",
        adapter_id="torch-diffusion-adapter",
        execution_mode="cuda",
        message="loaded",
        updated_at=datetime.now(timezone.utc),
    )

    class CancellableSupervisor:
        def __init__(self) -> None:
            self.started = threading.Event()
            self.stopped = threading.Event()
            self.cancelled_job_id = None

        def model_status(self):
            return lifecycle

        def generate_image(self, request, character, job_id, output_root, identity_conditioning):
            self.started.set()
            self.stopped.wait(2)
            raise RuntimeError("generation stopped")

        def cancel_generation(self, job_id):
            self.cancelled_job_id = job_id
            self.stopped.set()
            return lifecycle

    supervisor = CancellableSupervisor()
    provider = WorkerGenerationProvider(supervisor)
    request = GenerationRequest(character_id="character-1", model_id="native-image-placeholder", prompt="portrait")
    character = CharacterRecord("character-1", "Test", "", datetime.now(timezone.utc))

    async def run_and_cancel() -> None:
        task = asyncio.create_task(provider.generate(request, character, "job-1", tmp_path))
        started = await asyncio.to_thread(supervisor.started.wait, 1)
        assert started
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    asyncio.run(run_and_cancel())
    assert supervisor.cancelled_job_id == "job-1"


def test_native_generation_kwargs_are_complete_for_each_pipeline_family() -> None:
    from character_studio_backend.worker import _build_generation_kwargs

    generator = object()
    command = {
        "prompt": "portrait",
        "negative_prompt": "blurry",
        "width": 1024,
        "height": 768,
        "steps": 30,
    }

    sdxl = _build_generation_kwargs(command, generator, "sdxl")
    assert sdxl == {
        "prompt": "portrait",
        "negative_prompt": "blurry",
        "generator": generator,
        "width": 1024,
        "height": 768,
        "num_inference_steps": 30,
    }

    flux = _build_generation_kwargs(command, generator, "flux")
    assert flux["guidance_scale"] == 0.0
    assert "negative_prompt" not in flux

    kontext = _build_generation_kwargs(command, generator, "flux_kontext")
    assert kontext["guidance_scale"] == 2.5
    assert "negative_prompt" not in kontext


def test_conditioning_paths_route_identity_and_kontext_inputs(tmp_path: Path) -> None:
    from character_studio_backend.worker import _conditioning_source_paths

    identity = tmp_path / "identity.png"
    outfit = tmp_path / "outfit.png"
    command = {
        "identity_reference_paths": [str(identity)],
        "outfit_reference_path": str(outfit),
    }

    identity_paths, context_paths = _conditioning_source_paths(command, "sdxl")
    assert identity_paths == [identity.resolve()]
    assert context_paths == []

    identity_paths, context_paths = _conditioning_source_paths(command, "flux_kontext")
    assert identity_paths == []
    assert context_paths == [identity.resolve()]

    identity_paths, context_paths = _conditioning_source_paths({"outfit_reference_path": str(outfit)}, "flux_kontext")
    assert identity_paths == []
    assert context_paths == [outfit.resolve()]


def test_native_identity_adapter_is_demand_driven_and_released(tmp_path: Path) -> None:
    from character_studio_backend.worker import _native_identity_adapter

    class Encoder:
        def __init__(self) -> None:
            self.devices: list[str] = []

        def to(self, device: str) -> None:
            self.devices.append(device)

    class Pipeline:
        def __init__(self) -> None:
            self.image_encoder = Encoder()
            self.load_calls: list[tuple[str, dict[str, object]]] = []
            self.unload_calls = 0

        def load_ip_adapter(self, root: str, **kwargs: object) -> None:
            self.load_calls.append((root, kwargs))

        def unload_ip_adapter(self) -> None:
            self.unload_calls += 1

    pipeline = Pipeline()
    with _native_identity_adapter(pipeline, tmp_path, enabled=False):
        assert pipeline.load_calls == []
    assert pipeline.unload_calls == 0

    with _native_identity_adapter(pipeline, tmp_path, enabled=True):
        assert pipeline.load_calls[0][0] == str(tmp_path)
        assert pipeline.load_calls[0][1]["weight_name"] == "ip-adapter-plus_sdxl_vit-h.safetensors"
        assert pipeline.image_encoder.devices == ["cuda"]
        assert pipeline.unload_calls == 0
    assert pipeline.unload_calls == 1
