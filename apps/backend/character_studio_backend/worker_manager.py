"""Subprocess supervisor for the isolated local worker."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

from .logging_config import get_logger, log_event
from .repositories import AssetRecord, CharacterRecord
from .schemas import (
    IdentityConditioning,
    GenerationRequest,
    ModelLifecycleResponse,
    ModelLifecycleState,
    WorkerState,
    WorkerStatusResponse,
)


logger = get_logger("worker_manager")

class WorkerSupervisor:
    model_operation_timeout_seconds = 600.0
    worker_start_timeout_seconds = 30.0

    def __init__(self, project_root: Path | None = None) -> None:
        self.project_root = project_root or Path(__file__).resolve().parents[3]
        self.backend_root = Path(__file__).resolve().parents[1]
        self._lock = threading.RLock()
        self._process: subprocess.Popen[str] | None = None
        self._reader: threading.Thread | None = None
        self._generation = 0
        self._state = WorkerState.OFFLINE
        self._runtime_id: str | None = None
        self._message = "Worker has not been started."
        self._started_at: datetime | None = None
        self._last_heartbeat: datetime | None = None
        self._model = self._empty_model("No model is loaded.")
        self._model_event: threading.Event | None = None
        self._generation_event: threading.Event | None = None
        self._generation_result: dict[str, object] | None = None
        self._generation_error: str | None = None
        self._active_generation_job_id: str | None = None
        self._loaded_model_spec: dict[str, str | None] | None = None

    @staticmethod
    def _now() -> datetime:
        return datetime.now(timezone.utc)

    def _empty_model(self, message: str) -> ModelLifecycleResponse:
        return ModelLifecycleResponse(
            state=ModelLifecycleState.UNLOADED,
            message=message,
            updated_at=self._now(),
        )

    def _model_status_locked(self) -> ModelLifecycleResponse:
        return self._model.model_copy(deep=True)

    def model_status(self) -> ModelLifecycleResponse:
        with self._lock:
            self._refresh_process_state()
            return self._model_status_locked()

    def status(self) -> WorkerStatusResponse:
        with self._lock:
            self._refresh_process_state()
            return WorkerStatusResponse(
                state=self._state,
                runtime_id=self._runtime_id,
                pid=self._process.pid if self._process and self._process.poll() is None else None,
                message=self._message,
                started_at=self._started_at,
                last_heartbeat=self._last_heartbeat,
                model=self._model_status_locked(),
            )

    def start(self, runtime_id: str = "mock-runtime") -> WorkerStatusResponse:
        with self._lock:
            self._refresh_process_state()
            if self._process and self._process.poll() is None:
                return self.status()
            self._reset_model_locked("No model is loaded.")
            self._state = WorkerState.STARTING
            self._runtime_id = runtime_id
            self._message = "Starting isolated worker."
            self._started_at = self._now()
            self._last_heartbeat = None
            self._generation += 1
            generation = self._generation
            environment = os.environ.copy()
            current_python_path = environment.get("PYTHONPATH", "")
            environment["PYTHONPATH"] = (
                str(self.backend_root)
                if not current_python_path
                else str(self.backend_root) + os.pathsep + current_python_path
            )
            try:
                self._process = subprocess.Popen(
                    [
                        sys.executable,
                        "-m",
                        "character_studio_backend.worker",
                        "--runtime-id",
                        runtime_id,
                    ],
                    cwd=self.project_root,
                    env=environment,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=None,
                    text=True,
                    bufsize=1,
                )
            except OSError as exc:
                self._process = None
                self._state = WorkerState.FAILED
                self._message = f"Could not start isolated worker: {exc}"
                log_event(logger, logging.ERROR, "worker_start_failed", runtime_id=runtime_id, error=str(exc))
                return self.status()

            self._reader = threading.Thread(
                target=self._read_events,
                args=(self._process, generation),
                daemon=True,
                name="character-studio-worker-events",
            )
            self._reader.start()
            log_event(logger, logging.INFO, "worker_started", runtime_id=runtime_id, pid=self._process.pid)
            return self.status()

    def restart(self, runtime_id: str | None = None) -> WorkerStatusResponse:
        with self._lock:
            selected_runtime = runtime_id or self._runtime_id or "mock-runtime"
            self._state = WorkerState.RESTARTING
            self._message = "Restarting isolated worker."
            self._stop_process_locked()
        return self.start(selected_runtime)

    def stop(self) -> WorkerStatusResponse:
        with self._lock:
            if not self._process or self._process.poll() is not None:
                self._state = WorkerState.OFFLINE
                self._message = "Worker is offline."
                self._reset_model_locked("Worker is offline; no model is loaded.")
                return self.status()
            self._state = WorkerState.STOPPING
            self._message = "Stopping isolated worker."
            self._stop_process_locked()
            self._state = WorkerState.OFFLINE
            log_event(logger, logging.INFO, "worker_stopped")
            self._message = "Worker is offline."
            self._reset_model_locked("Worker is offline; no model is loaded.")
            return self.status()

    def load_model(
        self,
        model_id: str,
        adapter_id: str,
        execution_mode: str,
        artifact_path: str | None = None,
        model_format: str = "diffusers",
        pipeline_family: str = "auto",
        base_model_path: str | None = None,
    ) -> ModelLifecycleResponse:
        with self._lock:
            self._refresh_process_state()
            if self._state != WorkerState.READY:
                raise RuntimeError("The isolated worker must be ready before a model can load.")
            if self._model.state in {ModelLifecycleState.LOADING, ModelLifecycleState.UNLOADING}:
                raise RuntimeError("Another model lifecycle operation is already in progress.")
            if (
                self._model.state == ModelLifecycleState.LOADED
                and self._model.model_id == model_id
                and self._model.execution_mode == execution_mode
            ):
                self._loaded_model_spec = {
                    "model_id": model_id,
                    "adapter_id": adapter_id,
                    "execution_mode": execution_mode,
                    "artifact_path": artifact_path,
                    "model_format": model_format,
                    "pipeline_family": pipeline_family,
                    "base_model_path": base_model_path,
                }
                return self._model_status_locked()
            self._loaded_model_spec = {
                "model_id": model_id,
                "adapter_id": adapter_id,
                "execution_mode": execution_mode,
                "artifact_path": artifact_path,
                "model_format": model_format,
                "pipeline_family": pipeline_family,
                "base_model_path": base_model_path,
            }
            self._model = ModelLifecycleResponse(
                state=ModelLifecycleState.LOADING,
                model_id=model_id,
                runtime_id=self._runtime_id,
                adapter_id=adapter_id,
                execution_mode=execution_mode,
                message="Worker is preparing the model lifecycle.",
                updated_at=self._now(),
            )
            event = threading.Event()
            self._model_event = event
            if not self._send_command_locked(
                {
                    "command": "load_model",
                    "model_id": model_id,
                    "adapter_id": adapter_id,
                    "execution_mode": execution_mode,
                    "artifact_path": artifact_path,
                    "model_format": model_format,
                    "pipeline_family": pipeline_family,
                    "base_model_path": base_model_path,
                }
            ):
                self._model = self._model.model_copy(
                    update={
                        "state": ModelLifecycleState.FAILED,
                        "message": "The worker command channel is unavailable.",
                        "updated_at": self._now(),
                    }
                )
                event.set()
        event.wait(self.model_operation_timeout_seconds)
        with self._lock:
            if self._model.state == ModelLifecycleState.LOADING:
                self._model = self._model.model_copy(
                    update={
                        "state": ModelLifecycleState.FAILED,
                        "message": "Timed out waiting for the worker to load the model.",
                        "updated_at": self._now(),
                    }
                )
            return self._model_status_locked()

    def generate_image(
        self,
        request: GenerationRequest,
        character: CharacterRecord,
        job_id: str,
        output_root: Path,
        identity_conditioning: IdentityConditioning | None = None,
    ) -> AssetRecord:
        with self._lock:
            self._refresh_process_state()
            if self._state != WorkerState.READY:
                raise RuntimeError("The isolated worker must be ready before generation.")
            if self._model.state != ModelLifecycleState.LOADED:
                raise RuntimeError("A loaded native model is required before generation.")
            if self._model.adapter_id != "torch-diffusion-adapter":
                raise RuntimeError("The loaded worker model is not a native diffusion adapter.")
            preview_root = output_root / "previews"
            manifest_root = output_root / "manifests"
            preview_root.mkdir(parents=True, exist_ok=True)
            manifest_root.mkdir(parents=True, exist_ok=True)
            seed = request.seed
            if seed is None:
                digest = hashlib.sha256(
                    f"{character.id}|{request.template}|{request.prompt}|{request.steps}|{request.sampler}|{request.size_profile}|{request.lora_path}|{request.lora_scale}".encode("utf-8")
                ).hexdigest()
                seed = int(digest[:8], 16)
            base_size = 768 if request.size_profile in {"auto", "768"} else 1024
            dimensions = {
                "1:1": (base_size, base_size),
                "3:4": (round(base_size * 0.75), base_size),
                "4:3": (base_size, round(base_size * 0.75)),
                "16:9": (base_size, round(base_size * 0.5625)),
                "9:16": (round(base_size * 0.5625), base_size),
            }
            width, height = dimensions[request.aspect_ratio]
            preview_path = preview_root / f"{job_id}.png"
            manifest_path = manifest_root / f"{job_id}.json"
            self._state = WorkerState.BUSY
            self._message = "Native worker is generating an image."
            self._active_generation_job_id = job_id
            self._generation_event = threading.Event()
            self._generation_result = None
            self._generation_error = None
            payload = {
                "command": "generate",
                "job_id": job_id,
                "prompt": f"{request.prompt}. Character: {character.name}. {character.description}".strip(),
                "negative_prompt": "blurry, distorted, malformed, low quality",
                "seed": seed,
                "width": width,
                "height": height,
                "steps": request.steps or (20 if request.quality_profile == "fast" else 30),
                "sampler": request.sampler,
                "size_profile": request.size_profile,
                "lora_path": request.lora_path,
                "lora_scale": request.lora_scale,
                "preview_path": str(preview_path),
                "manifest_path": str(manifest_path),
                "character_id": character.id,
                "character_name": character.name,
                "template": request.template,
                "identity_adapter_id": identity_conditioning.adapter_id if identity_conditioning else None,
                "identity_revision_id": identity_conditioning.revision_id if identity_conditioning else None,
                "identity_reference_ids": identity_conditioning.reference_ids if identity_conditioning else [],
                "identity_strength": identity_conditioning.strength if identity_conditioning else None,
                "identity_reference_paths": identity_conditioning.reference_paths if identity_conditioning else [],
                "outfit_id": request.outfit_id,
                "outfit_reference_path": request.outfit_reference_path,
            }
            if not self._send_command_locked(payload):
                self._generation_event = None
                raise RuntimeError("The worker command channel is unavailable.")
            event = self._generation_event
        if event is None or not event.wait(600):
            raise RuntimeError("Timed out waiting for native image generation.")
        with self._lock:
            error = self._generation_error
            result = dict(self._generation_result or {})
            if self._active_generation_job_id == job_id:
                self._active_generation_job_id = None
            self._generation_event = None
            self._generation_result = None
            self._generation_error = None
        if error:
            raise RuntimeError(error)
        if not result.get("preview_path") or not result.get("manifest_path"):
            raise RuntimeError("Native worker completed without an output asset.")
        return AssetRecord(
            job_id,
            str(result["preview_path"]),
            str(result["manifest_path"]),
            int(result["seed"]),
        )

    def recover_native_model(self) -> ModelLifecycleResponse:
        """Restart the worker and reload the last native model specification."""
        with self._lock:
            spec = dict(self._loaded_model_spec or {})
            runtime_id = self._runtime_id or "torch-cuda"
            if spec.get("adapter_id") != "torch-diffusion-adapter":
                raise RuntimeError("No native model is available to recover.")
            self._state = WorkerState.RESTARTING
            self._message = "Recovering the native worker and reloading the model."
            self._stop_process_locked()
        status = self.start(runtime_id)
        deadline = time.monotonic() + self.worker_start_timeout_seconds
        while status.state == WorkerState.STARTING and time.monotonic() < deadline:
            time.sleep(0.05)
            status = self.status()
        if status.state != WorkerState.READY:
            raise RuntimeError(status.message)
        return self.load_model(
            str(spec["model_id"]),
            str(spec["adapter_id"]),
            str(spec["execution_mode"]),
            spec.get("artifact_path"),
            str(spec.get("model_format") or "diffusers"),
            str(spec.get("pipeline_family") or "auto"),
            spec.get("base_model_path"),
        )

    def cancel_generation(self, job_id: str) -> ModelLifecycleResponse:
        """Terminate the active native job and restore its loaded model."""
        with self._lock:
            if self._active_generation_job_id != job_id:
                return self._model_status_locked()
        return self.recover_native_model()

    def unload_model(self) -> ModelLifecycleResponse:
        with self._lock:
            self._refresh_process_state()
            if self._model.state == ModelLifecycleState.UNLOADED:
                return self._model_status_locked()
            if self._state != WorkerState.READY:
                raise RuntimeError("The isolated worker must be ready before a model can unload.")
            if self._model.state in {ModelLifecycleState.LOADING, ModelLifecycleState.UNLOADING}:
                raise RuntimeError("Another model lifecycle operation is already in progress.")
            self._model = self._model.model_copy(
                update={
                    "state": ModelLifecycleState.UNLOADING,
                    "message": "Worker is releasing the model lifecycle.",
                    "updated_at": self._now(),
                }
            )
            event = threading.Event()
            self._model_event = event
            if not self._send_command_locked({"command": "unload_model"}):
                self._model = self._model.model_copy(
                    update={
                        "state": ModelLifecycleState.FAILED,
                        "message": "The worker command channel is unavailable.",
                        "updated_at": self._now(),
                    }
                )
                event.set()
        event.wait(self.model_operation_timeout_seconds)
        with self._lock:
            if self._model.state == ModelLifecycleState.UNLOADING:
                self._model = self._model.model_copy(
                    update={
                        "state": ModelLifecycleState.FAILED,
                        "message": "Timed out waiting for the worker to unload the model.",
                        "updated_at": self._now(),
                    }
                )
            return self._model_status_locked()

    def _send_command_locked(self, payload: dict[str, object]) -> bool:
        if not self._process or self._process.poll() is not None or self._process.stdin is None:
            return False
        try:
            self._process.stdin.write(json.dumps(payload) + "\n")
            self._process.stdin.flush()
        except (BrokenPipeError, OSError):
            return False
        return True

    def _reset_model_locked(self, message: str) -> None:
        self._model = self._empty_model(message)
        self._loaded_model_spec = None
        if self._generation_event is not None:
            self._generation_error = "Worker model lifecycle was reset during generation."
            self._generation_event.set()
            self._generation_event = None
        self._active_generation_job_id = None
        if self._model_event is not None:
            self._model_event.set()
        self._model_event = None

    def _stop_process_locked(self) -> None:
        process = self._process
        self._process = None
        self._generation += 1
        self._reset_model_locked("Worker process stopped; no model is loaded.")
        if not process or process.poll() is not None:
            return
        try:
            if process.stdin is not None:
                process.stdin.close()
            process.terminate()
            process.wait(timeout=3)
        except (OSError, subprocess.TimeoutExpired):
            try:
                process.kill()
                process.wait(timeout=3)
            except (OSError, subprocess.TimeoutExpired):
                pass

    def _read_events(self, process: subprocess.Popen[str], generation: int) -> None:
        if process.stdout is None:
            return
        for line in process.stdout:
            event_start = line.find('{"event"')
            if event_start < 0:
                continue
            try:
                payload, _ = json.JSONDecoder().raw_decode(line[event_start:])
            except json.JSONDecodeError:
                continue
            with self._lock:
                if generation != self._generation or process is not self._process:
                    return
                event = payload.get("event")
                if event in {"ready", "model_loading", "model_loaded", "model_unloaded", "generation_started", "generation_complete", "generation_failed", "model_failed"}:
                    log_event(logger, logging.INFO if event not in {"generation_failed", "model_failed"} else logging.WARNING, "worker_protocol_event", protocol_event=event, model_id=payload.get("model_id"), job_id=payload.get("job_id"))
                if event == "ready":
                    self._state = WorkerState.READY
                    self._message = "Isolated worker is ready."
                elif event == "heartbeat":
                    self._last_heartbeat = self._now()
                elif event == "model_loading":
                    self._model = self._model.model_copy(
                        update={
                            "state": ModelLifecycleState.LOADING,
                            "model_id": payload.get("model_id"),
                            "adapter_id": payload.get("adapter_id"),
                            "execution_mode": payload.get("execution_mode", "unknown"),
                            "message": payload.get("message", "Worker is preparing the model lifecycle."),
                            "updated_at": self._now(),
                        }
                    )
                elif event == "model_loaded":
                    self._model = self._model.model_copy(
                        update={
                            "state": ModelLifecycleState.LOADED,
                            "model_id": payload.get("model_id"),
                            "adapter_id": payload.get("adapter_id"),
                            "execution_mode": payload.get("execution_mode", "unknown"),
                            "message": payload.get("message", "Model lifecycle is active."),
                            "loaded_at": self._now(),
                            "updated_at": self._now(),
                        }
                    )
                    if self._model_event is not None:
                        self._model_event.set()
                elif event == "model_unloading":
                    self._model = self._model.model_copy(
                        update={
                            "state": ModelLifecycleState.UNLOADING,
                            "message": payload.get("message", "Worker is releasing the model lifecycle."),
                            "updated_at": self._now(),
                        }
                    )
                elif event == "model_unloaded":
                    self._model = self._empty_model(payload.get("message", "Model lifecycle is unloaded."))
                    self._loaded_model_spec = None
                    if self._model_event is not None:
                        self._model_event.set()
                elif event == "generation_started":
                    self._state = WorkerState.BUSY
                    self._message = payload.get("message", "Native worker is generating an image.")
                elif event == "generation_complete":
                    self._state = WorkerState.READY
                    self._message = "Native worker completed image generation."
                    self._generation_result = {
                        "preview_path": payload.get("preview_path"),
                        "manifest_path": payload.get("manifest_path"),
                        "seed": payload.get("seed"),
                    }
                    if self._generation_event is not None:
                        self._generation_event.set()
                elif event == "generation_failed":
                    self._state = WorkerState.READY
                    self._message = "Native worker image generation failed."
                    self._generation_error = payload.get("message", "Native generation failed.")
                    if self._generation_event is not None:
                        self._generation_event.set()
                elif event == "model_failed":
                    self._model = self._model.model_copy(
                        update={
                            "state": ModelLifecycleState.FAILED,
                            "message": payload.get("message", "Worker model lifecycle failed."),
                            "updated_at": self._now(),
                        }
                    )
                    if self._model_event is not None:
                        self._model_event.set()
        with self._lock:
            if generation == self._generation and process is self._process and self._state not in {
                WorkerState.STOPPING,
                WorkerState.OFFLINE,
            }:
                self._state = WorkerState.FAILED
                self._message = "Isolated worker exited unexpectedly."
                if self._model.state != ModelLifecycleState.UNLOADED:
                    self._model = self._model.model_copy(
                        update={
                            "state": ModelLifecycleState.FAILED,
                            "message": "Worker exited while managing the model lifecycle.",
                            "updated_at": self._now(),
                        }
                    )
                if self._generation_event is not None:
                    self._generation_error = "Worker exited unexpectedly during native image generation."
                    self._generation_event.set()
                if self._model_event is not None:
                    self._model_event.set()

    def _refresh_process_state(self) -> None:
        if not self._process:
            return
        if self._process.poll() is None:
            return
        if self._state not in {WorkerState.OFFLINE, WorkerState.STOPPING}:
            self._state = WorkerState.FAILED
            self._message = "Isolated worker exited unexpectedly."
            if self._model.state != ModelLifecycleState.UNLOADED:
                self._model = self._model.model_copy(
                    update={
                        "state": ModelLifecycleState.FAILED,
                        "message": "Worker exited while managing the model lifecycle.",
                        "updated_at": self._now(),
                    }
                )
            if self._generation_event is not None:
                self._generation_error = "Worker exited unexpectedly during native image generation."
                self._generation_event.set()
            if self._model_event is not None:
                self._model_event.set()
