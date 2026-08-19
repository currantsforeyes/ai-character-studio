"""Minimal isolated worker process used for lifecycle validation."""

from __future__ import annotations

import argparse
import contextlib
import io
import logging
import os
import json
import queue
import signal
import sys
import threading
import time
from pathlib import Path
from typing import Iterator, Sequence

from .logging_config import get_logger, log_event
from .runtime_paths import default_model_cache_root


logger = get_logger("worker")

IP_ADAPTER_WEIGHT_NAME = "ip-adapter-plus_sdxl_vit-h.safetensors"


def _native_identity_layout() -> tuple[Path, Path, Path] | None:
    """Return the configured SDXL IP-Adapter layout when it is complete."""
    configured = os.environ.get("CHARACTER_STUDIO_NATIVE_IDENTITY_ADAPTER_PATH", "").strip()
    root = (
        Path(configured).expanduser().resolve()
        if configured
        else default_model_cache_root() / "ip-adapter-plus-sdxl"
    )
    weights = root / "sdxl_models" / IP_ADAPTER_WEIGHT_NAME
    image_encoder = root / "image_encoder"
    if (
        weights.is_file()
        and (image_encoder / "config.json").is_file()
        and any((image_encoder / name).is_file() for name in ("model.safetensors", "pytorch_model.bin"))
    ):
        return root, weights, image_encoder
    return None

@contextlib.contextmanager

def _native_identity_adapter(
    pipeline: object,
    identity_root: Path | None,
    enabled: bool,
) -> Iterator[None]:
    """Load SDXL identity conditioning only for jobs that supply references."""
    if not enabled:
        yield
        return
    if identity_root is None:
        raise RuntimeError("Native identity references require the configured SDXL IP-Adapter.")

    load_adapter = getattr(pipeline, "load_ip_adapter", None)
    unload_adapter = getattr(pipeline, "unload_ip_adapter", None)
    if not callable(load_adapter) or not callable(unload_adapter):
        raise RuntimeError("The loaded pipeline does not support SDXL IP-Adapter conditioning.")

    load_adapter(
        str(identity_root),
        subfolder="sdxl_models",
        weight_name=IP_ADAPTER_WEIGHT_NAME,
        # A trailing slash prevents Diffusers from treating this
        # sibling folder as sdxl_models/image_encoder.
        image_encoder_folder="image_encoder/",
        local_files_only=True,
    )
    image_encoder = getattr(pipeline, "image_encoder", None)
    if image_encoder is not None:
        image_encoder.to("cuda")
    try:
        yield
    finally:
        unload_adapter()



def _build_generation_kwargs(
    command: dict[str, object],
    generator: object,
    pipeline_family: str,
) -> dict[str, object]:
    """Translate a validated worker command into Diffusers call arguments."""
    kwargs: dict[str, object] = {
        "prompt": str(command.get("prompt") or ""),
        "generator": generator,
        "width": int(command.get("width") or 768),
        "height": int(command.get("height") or 768),
        "num_inference_steps": int(command.get("steps") or 20),
    }
    if pipeline_family == "flux_kontext":
        kwargs["guidance_scale"] = 2.5
    elif pipeline_family == "flux":
        kwargs["guidance_scale"] = 0.0
    else:
        kwargs["negative_prompt"] = str(command.get("negative_prompt") or "")
    return kwargs


def _conditioning_source_paths(
    command: dict[str, object],
    pipeline_family: str,
) -> tuple[list[Path], list[Path]]:
    """Resolve identity and Kontext image inputs without opening them."""
    raw_identity_paths = command.get("identity_reference_paths") or []
    identity_paths = [
        Path(str(value)).expanduser().resolve()
        for value in raw_identity_paths
        if str(value).strip()
    ]
    outfit_value = str(command.get("outfit_reference_path") or "").strip()
    outfit_path = Path(outfit_value).expanduser().resolve() if outfit_value else None
    if pipeline_family == "flux_kontext":
        context_paths = identity_paths[:1]
        if not context_paths and outfit_path is not None:
            context_paths = [outfit_path]
        return [], context_paths
    return identity_paths, []


def _open_rgb_images(paths: list[Path]) -> list[object]:
    """Open local conditioning images and close partial results on failure."""
    from PIL import Image

    images: list[object] = []
    try:
        for path in paths:
            if not path.is_file():
                raise RuntimeError(f"Conditioning image does not exist: {path}")
            with Image.open(path) as source:
                images.append(source.convert("RGB"))
    except Exception:
        for image in images:
            image.close()
        raise
    return images


def _is_cuda_oom(error: BaseException) -> bool:
    message = str(error).lower()
    return "out of memory" in message or "cuda error: out of memory" in message


def _clear_cuda_cache() -> None:
    try:
        import torch
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
            torch.cuda.ipc_collect()
    except (ImportError, RuntimeError):
        pass


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Character Studio isolated worker")
    parser.add_argument("--runtime-id", default="mock-runtime")
    args = parser.parse_args(argv)
    log_event(logger, logging.INFO, "worker_process_started", runtime_id=args.runtime_id)

    stopping = False
    commands: queue.Queue[dict[str, object]] = queue.Queue()

    def request_stop(*_: object) -> None:
        nonlocal stopping
        stopping = True

    def read_command() -> None:
        buffer = b""
        while b"\n" not in buffer:
            try:
                chunk = os.read(sys.stdin.fileno(), 4096)
            except OSError:
                return
            if not chunk:
                return
            buffer += chunk
        raw_line, _ = buffer.split(b"\n", 1)
        try:
            payload = json.loads(raw_line.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return
        if isinstance(payload, dict):
            commands.put(payload)

    def start_command_reader() -> None:
        threading.Thread(target=read_command, daemon=True, name="character-studio-worker-command").start()

    def emit(event: str, **payload: object) -> None:
        print(json.dumps({"event": event, **payload}), flush=True)

    signal.signal(signal.SIGTERM, request_stop)
    if hasattr(signal, "SIGBREAK"):
        signal.signal(signal.SIGBREAK, request_stop)

    start_command_reader()
    loaded_model_id: str | None = None
    loaded_adapter_id: str | None = None
    loaded_execution_mode = "unknown"
    loaded_pipeline_family = "auto"
    native_pipeline = None
    native_scheduler_type = None
    native_scheduler_config = None
    native_identity_root: Path | None = None
    loaded_lora = False
    last_heartbeat = 0.0
    emit("ready", runtime_id=args.runtime_id)
    emit("heartbeat", runtime_id=args.runtime_id, timestamp=time.time())
    last_heartbeat = time.time()

    while not stopping:
        try:
            command = commands.get(timeout=0.1)
        except queue.Empty:
            command = None

        if command is not None:
            command_name = command.get("command")
            if command_name == "load_model":
                model_id = str(command.get("model_id") or "")
                adapter_id = str(command.get("adapter_id") or "")
                execution_mode = str(command.get("execution_mode") or "unknown")
                artifact_path = str(command.get("artifact_path") or "")
                if not model_id or not adapter_id:
                    emit("model_failed", message="Model load requires a model and adapter identifier.")
                    continue
                emit(
                    "model_loading",
                    model_id=model_id,
                    adapter_id=adapter_id,
                    execution_mode=execution_mode,
                    message="Worker is preparing the model lifecycle.",
                )
                try:
                    native_identity_root = None
                    loaded_lora = False
                    if adapter_id == "torch-diffusion-adapter":
                        if not artifact_path:
                            raise RuntimeError("A verified native artifact path is required.")
                        import torch
                        model_format = str(command.get("model_format") or "diffusers")
                        pipeline_family = str(command.get("pipeline_family") or "auto")
                        loaded_pipeline_family = pipeline_family
                        base_model_path = str(command.get("base_model_path") or "")
                        compute_dtype = torch.bfloat16 if model_id in {"z-image-turbo", "flux-schnell"} or model_format == "gguf" or pipeline_family in {"flux", "flux_kontext"} else torch.float16
                        if pipeline_family == "flux_kontext":
                            from diffusers import FluxKontextPipeline
                            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                                native_pipeline = FluxKontextPipeline.from_pretrained(
                                    artifact_path,
                                    torch_dtype=torch.bfloat16,
                                    local_files_only=True,
                                )
                        elif model_format == "gguf":
                            artifact_file = Path(artifact_path).expanduser().resolve()
                            if not artifact_file.is_file() or artifact_file.suffix.lower() != ".gguf":
                                raise RuntimeError("A verified GGUF checkpoint file is required for this model.")
                            if not base_model_path:
                                raise RuntimeError("This GGUF model requires its verified base Diffusers pipeline.")
                            base_directory = Path(base_model_path).expanduser().resolve()
                            transformer_config = base_directory / "transformer"
                            if not transformer_config.is_dir():
                                transformer_config = base_directory
                            if not transformer_config.is_dir():
                                raise RuntimeError(f"GGUF base model directory does not exist: {base_directory}")
                            from diffusers import FluxPipeline, FluxTransformer2DModel, GGUFQuantizationConfig
                            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                                transformer = FluxTransformer2DModel.from_single_file(
                                    str(artifact_file),
                                    config=str(transformer_config),
                                    quantization_config=GGUFQuantizationConfig(compute_dtype=torch.bfloat16),
                                    torch_dtype=torch.bfloat16,
                                )
                                native_pipeline = FluxPipeline.from_pretrained(
                                    str(base_directory),
                                    transformer=transformer,
                                    torch_dtype=torch.bfloat16,
                                    local_files_only=True,
                                )
                        else:
                            from diffusers import DiffusionPipeline
                            load_kwargs = {
                                "torch_dtype": compute_dtype,
                                "use_safetensors": True,
                                "local_files_only": True,
                            }
                            if model_id not in {"z-image-turbo", "flux-schnell"}:
                                load_kwargs["variant"] = "fp16"
                            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                                native_pipeline = DiffusionPipeline.from_pretrained(
                                    artifact_path,
                                    **load_kwargs,
                                )
                        if model_id == "native-image-placeholder":
                            identity_layout = _native_identity_layout()
                            if identity_layout is not None:
                                native_identity_root = identity_layout[0]
                        if hasattr(native_pipeline, "enable_model_cpu_offload"):
                            native_pipeline.enable_model_cpu_offload()
                        else:
                            native_pipeline.to("cuda")
                        if hasattr(native_pipeline, "set_progress_bar_config"):
                            native_pipeline.set_progress_bar_config(disable=True)
                        native_scheduler_type = type(native_pipeline.scheduler)
                        native_scheduler_config = dict(native_pipeline.scheduler.config)
                    if stopping:
                        continue
                    loaded_model_id = model_id
                    loaded_adapter_id = adapter_id
                    loaded_execution_mode = execution_mode
                    emit(
                        "model_loaded",
                        model_id=model_id,
                        adapter_id=adapter_id,
                        execution_mode=execution_mode,
                        message=(
                            "Native Flux Kontext pipeline loaded from the verified local artifact." if adapter_id == "torch-diffusion-adapter" and pipeline_family == "flux_kontext" else
                            "Native GGUF transformer loaded into the verified Flux pipeline." if adapter_id == "torch-diffusion-adapter" and model_format == "gguf" else
                            "Native Diffusers pipeline loaded from the verified local artifact." if adapter_id == "torch-diffusion-adapter" else
                            "Model lifecycle is active."
                        ),
                    )
                except Exception as exc:
                    log_event(logger, logging.ERROR, "worker_model_load_failed", model_id=model_id, error=str(exc))
                    native_pipeline = None
                    native_scheduler_type = None
                    native_scheduler_config = None
                    native_identity_root = None
                    loaded_lora = False
                    emit("model_failed", message=f"Native model load failed: {exc}")
            elif command_name == "generate":
                if native_pipeline is None:
                    emit("generation_failed", message="No native Diffusers pipeline is loaded.")
                    continue
                log_event(logger, logging.INFO, "worker_generation_started", job_id=command.get("job_id"), model_id=loaded_model_id)
                emit("generation_started", message="Native worker is generating an image.")
                try:
                    import torch
                    torch.backends.cudnn.benchmark = False
                    torch.backends.cudnn.deterministic = True
                    seed = int(command.get("seed") or 0)
                    generator = torch.Generator(device="cuda").manual_seed(seed)
                    generation_kwargs = _build_generation_kwargs(command, generator, loaded_pipeline_family)
                    sampler = str(command.get("sampler") or "auto")
                    if sampler == "auto" and native_scheduler_type is not None and native_scheduler_config is not None:
                        native_pipeline.scheduler = native_scheduler_type.from_config(native_scheduler_config)
                    elif sampler != "auto":
                        from diffusers import DDIMScheduler, DPMSolverMultistepScheduler, EulerDiscreteScheduler
                        scheduler_types = {
                            "euler": EulerDiscreteScheduler,
                            "ddim": DDIMScheduler,
                            "dpmpp_2m": DPMSolverMultistepScheduler,
                        }
                        scheduler_type = scheduler_types.get(sampler)
                        if scheduler_type is None:
                            raise RuntimeError(f"Unsupported sampler '{sampler}'.")
                        native_pipeline.scheduler = scheduler_type.from_config(native_pipeline.scheduler.config)

                    lora_path = str(command.get("lora_path") or "").strip()
                    if loaded_lora:
                        native_pipeline.unload_lora_weights()
                        loaded_lora = False
                    if lora_path:
                        if not hasattr(native_pipeline, "load_lora_weights"):
                            raise RuntimeError("The loaded pipeline does not support LoRA weights.")
                        native_pipeline.load_lora_weights(lora_path, adapter_name="character-studio-lora")
                        if hasattr(native_pipeline, "set_adapters"):
                            native_pipeline.set_adapters(
                                "character-studio-lora",
                                adapter_weights=float(command.get("lora_scale") or 0.8),
                            )
                        loaded_lora = True

                    identity_paths, context_paths = _conditioning_source_paths(command, loaded_pipeline_family)
                    if identity_paths and native_identity_root is None:
                        raise RuntimeError("Native identity references require the configured SDXL IP-Adapter.")
                    if loaded_pipeline_family == "flux_kontext" and not context_paths:
                        raise RuntimeError("FLUX Kontext generation requires a character or outfit reference image.")

                    identity_images = _open_rgb_images(identity_paths)
                    context_images = _open_rgb_images(context_paths)
                    try:
                        with _native_identity_adapter(native_pipeline, native_identity_root, bool(identity_images)):
                            if identity_images:
                                if hasattr(native_pipeline, "set_ip_adapter_scale"):
                                    identity_scale = 0.9 if command.get("identity_strength") == "strong" else 0.7
                                    native_pipeline.set_ip_adapter_scale(identity_scale)
                                generation_kwargs["ip_adapter_image"] = (
                                    identity_images[0] if len(identity_images) == 1 else identity_images
                                )
                            if context_images:
                                generation_kwargs["image"] = context_images[0]
                            result = native_pipeline(**generation_kwargs)
                    finally:
                        for identity_image in identity_images:
                            identity_image.close()
                        for context_image in context_images:
                            context_image.close()
                    preview_path = Path(str(command["preview_path"]))
                    manifest_path = Path(str(command["manifest_path"]))
                    preview_path.parent.mkdir(parents=True, exist_ok=True)
                    manifest_path.parent.mkdir(parents=True, exist_ok=True)
                    result.images[0].save(preview_path)
                    manifest_path.write_text(
                        json.dumps(
                            {
                                "asset_id": str(command.get("job_id") or ""),
                                "provider": "torch-diffusion",
                                "character_id": str(command.get("character_id") or ""),
                                "character_name": str(command.get("character_name") or ""),
                                "template": str(command.get("template") or ""),
                                "identity": (
                                    {
                                        "adapter_id": command.get("identity_adapter_id"),
                                        "character_id": str(command.get("character_id") or ""),
                                        "revision_id": command.get("identity_revision_id"),
                                        "reference_ids": command.get("identity_reference_ids") or [],
                                        "strength": command.get("identity_strength"),
                                    }
                                    if command.get("identity_adapter_id") else None
                                ),
                                "generation": {
                                    "steps": int(command.get("steps") or 20),
                                    "sampler": str(command.get("sampler") or "auto"),
                                    "size_profile": str(command.get("size_profile") or "auto"),
                                    "lora_path": str(command.get("lora_path") or "") or None,
                                    "lora_scale": float(command.get("lora_scale") or 0.8),
                                },
                                "seed": seed,
                                "steps": int(command.get("steps") or 20),
                                "preview_path": str(preview_path),
                            },
                            indent=2,
                        ) + "\n",
                        encoding="utf-8",
                    )
                    emit(
                        "generation_complete",
                        preview_path=str(preview_path),
                        manifest_path=str(manifest_path),
                        seed=seed,
                    )
                except Exception as exc:
                    oom = _is_cuda_oom(exc)
                    if oom:
                        native_pipeline = None
                        native_scheduler_type = None
                        native_scheduler_config = None
                        native_identity_root = None
                    loaded_lora = False
                    _clear_cuda_cache()
                    emit(
                        "generation_failed",
                        message=f"Native image generation failed: {exc}",
                        recoverable=True,
                        oom=oom,
                    )
            elif command_name == "unload_model":
                emit(
                    "model_unloading",
                    model_id=loaded_model_id,
                    adapter_id=loaded_adapter_id,
                    execution_mode=loaded_execution_mode,
                    message="Worker is releasing the model lifecycle.",
                )
                native_pipeline = None
                native_scheduler_type = None
                native_scheduler_config = None
                native_identity_root = None
                loaded_lora = False
                try:
                    import torch
                    if torch.cuda.is_available():
                        torch.cuda.empty_cache()
                except ImportError:
                    pass
                loaded_model_id = None
                loaded_adapter_id = None
                loaded_execution_mode = "unknown"
                emit("model_unloaded", message="Model lifecycle is unloaded.")

            if not stopping:
                start_command_reader()

        now = time.time()
        if now - last_heartbeat >= 1.0:
            emit("heartbeat", runtime_id=args.runtime_id, timestamp=now)
            last_heartbeat = now


if __name__ == "__main__":
    main()
