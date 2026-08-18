"""Provider boundary and deterministic mock generation implementation."""

import asyncio
import hashlib
import html
import json
import logging
from pathlib import Path
from typing import Protocol

from .repositories import AssetRecord, CharacterRecord
from .schemas import GenerationRequest, IdentityConditioning
from .logging_config import get_logger, log_event


logger = get_logger("providers")


class GenerationProvider(Protocol):
    provider_id: str

    async def generate(
        self,
        request: GenerationRequest,
        character: CharacterRecord,
        job_id: str,
        output_root: Path,
        identity_conditioning: IdentityConditioning | None = None,
    ) -> AssetRecord: ...


class MockGenerationProvider:
    provider_id = "mock"

    async def generate(
        self,
        request: GenerationRequest,
        character: CharacterRecord,
        job_id: str,
        output_root: Path,
        identity_conditioning: IdentityConditioning | None = None,
    ) -> AssetRecord:
        output_root.mkdir(parents=True, exist_ok=True)
        preview_root = output_root / "previews"
        manifest_root = output_root / "manifests"
        preview_root.mkdir(exist_ok=True)
        manifest_root.mkdir(exist_ok=True)

        identity_payload = (
            identity_conditioning.model_dump(mode="json", exclude={"reference_paths"})
            if identity_conditioning is not None
            else None
        )
        seed = request.seed
        if seed is None:
            digest = hashlib.sha256(
                (
                    f"{character.id}|{request.template}|{request.prompt}|"
                    f"{json.dumps(identity_payload, sort_keys=True)}"
                ).encode("utf-8")
            ).hexdigest()
            seed = int(digest[:8], 16)

        safe_name = html.escape(character.name)
        safe_prompt = html.escape(request.prompt)
        preview_path = preview_root / f"{job_id}.svg"
        identity_line = (
            f"Identity bound · {identity_conditioning.strength} · "
            f"{len(identity_conditioning.reference_ids)} selected reference"
            f"{'s' if len(identity_conditioning.reference_ids) != 1 else ''}"
            if identity_conditioning is not None
            else "No identity reference bound"
        )
        safe_identity_line = html.escape(identity_line)
        preview_path.write_text(
            "<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n"
            "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"1024\" height=\"1024\" viewBox=\"0 0 1024 1024\">\n"
            "  <defs><linearGradient id=\"bg\" x1=\"0\" y1=\"0\" x2=\"1\" y2=\"1\"><stop stop-color=\"#19152f\"/><stop offset=\"1\" stop-color=\"#db6f9b\"/></linearGradient></defs>\n"
            "  <rect width=\"1024\" height=\"1024\" fill=\"url(#bg)\"/>\n"
            "  <circle cx=\"512\" cy=\"400\" r=\"170\" fill=\"#f6c7ae\"/>\n"
            "  <path d=\"M300 390 Q512 120 724 390 L680 250 Q512 100 344 250 Z\" fill=\"#302441\"/>\n"
            "  <path d=\"M280 1000 Q300 610 512 600 Q724 610 744 1000 Z\" fill=\"#4e7cc7\"/>\n"
            f"  <text x=\"512\" y=\"820\" text-anchor=\"middle\" fill=\"white\" font-family=\"Segoe UI, sans-serif\" font-size=\"38\">{safe_name}</text>\n"
            f"  <text x=\"512\" y=\"875\" text-anchor=\"middle\" fill=\"#f9e8f0\" font-family=\"Segoe UI, sans-serif\" font-size=\"22\">Mock portrait · seed {seed}</text>\n"
            f"  <text x=\"512\" y=\"910\" text-anchor=\"middle\" fill=\"#f9e8f0\" font-family=\"Segoe UI, sans-serif\" font-size=\"18\">{safe_identity_line}</text>\n"
            f"  <text x=\"512\" y=\"945\" text-anchor=\"middle\" fill=\"#f9e8f0\" font-family=\"Segoe UI, sans-serif\" font-size=\"18\">{safe_prompt[:120]}</text>\n"
            "</svg>\n",
            encoding="utf-8",
        )

        manifest_path = manifest_root / f"{job_id}.json"
        manifest_path.write_text(
            json.dumps(
                {
                    "asset_id": job_id,
                    "provider": self.provider_id,
                    "character_id": character.id,
                    "character_name": character.name,
                    "prompt": request.prompt,
                    "template": request.template,
                    "outfit": {
                        "id": request.outfit_id,
                        "reference_path": request.outfit_reference_path,
                        "role": "wardrobe reference only; identity comes from character references",
                    },
                    "seed": seed,
                    "identity": identity_payload,
                    "generation": {
                        "steps": request.steps,
                        "sampler": request.sampler,
                        "size_profile": request.size_profile,
                        "lora_path": request.lora_path,
                        "lora_scale": request.lora_scale,
                    },
                    "preview_path": str(preview_path),
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )

        return AssetRecord(job_id, str(preview_path), str(manifest_path), seed)


class WorkerGenerationProvider:
    """Route generation to the loaded native worker, otherwise preserve mock previews."""

    provider_id = "worker-router"

    def __init__(self, supervisor: "WorkerSupervisor", mock_provider: GenerationProvider | None = None) -> None:
        self.supervisor = supervisor
        self.mock_provider = mock_provider or MockGenerationProvider()
        self._native_generation_lock = asyncio.Lock()

    @staticmethod
    def _needs_recovery(error: str) -> bool:
        lowered = error.lower()
        return any(
            marker in lowered
            for marker in (
                "out of memory",
                "worker exited",
                "command channel is unavailable",
                "timed out waiting for native image generation",
                "native worker",
            )
        )

    async def generate(
        self,
        request: GenerationRequest,
        character: CharacterRecord,
        job_id: str,
        output_root: Path,
        identity_conditioning: IdentityConditioning | None = None,
    ) -> AssetRecord:
        if request.model_id == "mock-portrait-v1":
            return await self.mock_provider.generate(
                request,
                character,
                job_id,
                output_root,
                identity_conditioning,
            )

        # The isolated native worker owns one model pipeline and accepts one
        # generation at a time. Keep the lifecycle check and command submission
        # inside the same async lock so back-to-back jobs queue predictably.
        async with self._native_generation_lock:
            lifecycle = self.supervisor.model_status()
            if request.model_id and lifecycle.model_id != request.model_id:
                raise RuntimeError("Requested model override does not match the model loaded in the worker.")
            if lifecycle.adapter_id != "torch-diffusion-adapter":
                return await self.mock_provider.generate(
                    request,
                    character,
                    job_id,
                    output_root,
                    identity_conditioning,
                )
            if identity_conditioning is not None and identity_conditioning.adapter_id != "native-identity-placeholder":
                raise RuntimeError(
                    "Native identity conditioning is not configured for the SDXL path yet. "
                    "Use the mock runtime for metadata-only identity binding."
                )
            if lifecycle.state.value != "loaded":
                raise RuntimeError("The native model must be loaded in the worker before generation.")
            try:
                return await asyncio.to_thread(
                    self.supervisor.generate_image,
                    request,
                    character,
                    job_id,
                    output_root,
                    identity_conditioning,
                )
            except asyncio.CancelledError:
                # Cancelling an asyncio task does not stop work already running
                # in to_thread. Restart the worker to terminate GPU execution.
                try:
                    await asyncio.to_thread(self.supervisor.cancel_generation, job_id)
                except Exception as cancellation_error:
                    log_event(
                        logger,
                        logging.ERROR,
                        "native_job_cancellation_failed",
                        job_id=job_id,
                        error=str(cancellation_error),
                    )
                raise
            except RuntimeError as exc:
                if self._needs_recovery(str(exc)):
                    try:
                        await asyncio.to_thread(self.supervisor.recover_native_model)
                    except Exception as recovery_error:
                        raise RuntimeError(f"{exc}; native worker recovery failed: {recovery_error}") from exc
                raise
