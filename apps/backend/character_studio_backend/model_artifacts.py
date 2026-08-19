"""Local model artifact import and verification workflow."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock, Thread

from .model_registry import ModelRegistry
from .runtime_paths import default_model_cache_root
from .schemas import LoraCatalogResponse, LoraFile, ModelArtifactManifest, ModelDownloadResponse, ModelManifest


class ModelArtifactError(Exception):
    def __init__(self, code: str, message: str, *, status_code: int = 409) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


class ModelArtifactManager:
    """Manage local artifacts without downloading or loading model weights."""

    model_id_pattern = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")

    def __init__(self, data_root: Path, model_registry: ModelRegistry) -> None:
        self.data_root = data_root
        self.model_registry = model_registry
        self.models_root = data_root / "models"
        self.models_root.mkdir(parents=True, exist_ok=True)
        self.download_root = default_model_cache_root(data_root)
        self.download_root.mkdir(parents=True, exist_ok=True)
        self.lora_root = self.download_root / "loras"
        self.lora_root.mkdir(parents=True, exist_ok=True)
        self._download_lock = Lock()
        self._download_status: dict[str, ModelDownloadResponse] = {}
        self._restore_verified_artifacts()

    def _lora_folders(self, model_id: str) -> list[Path]:
        canonical = self.lora_root / model_id
        folders = [canonical]
        if model_id == "native-image-placeholder":
            legacy = self.lora_root / "sdxl"
            if legacy.exists() and legacy != canonical:
                folders.append(legacy)
        return folders

    @staticmethod
    def _compatible_lora_file(path: Path) -> bool:
        return path.is_file() and path.suffix.lower() in {".safetensors", ".bin"}

    def lora_catalog(self, model_id: str) -> LoraCatalogResponse:
        model = self._model(model_id)
        folders = self._lora_folders(model_id)
        folders[0].mkdir(parents=True, exist_ok=True)
        supported = model.adapter_id == "torch-diffusion-adapter" and model.family == "diffusion"
        files = []
        if supported:
            files = [
                LoraFile(name=item.name, path=str(item.resolve()), size_bytes=item.stat().st_size)
                for folder in folders
                for item in sorted(folder.iterdir(), key=lambda item: item.name.lower())
                if self._compatible_lora_file(item)
            ]
        message = (
            f"Choose a LoRA from model-cache\\loras\\{model_id}."
            + (" Existing files in model-cache\\loras\\sdxl are also included." if model_id == "native-image-placeholder" and len(folders) > 1 else "")
            if supported
            else "This model does not support LoRA selection."
        )
        return LoraCatalogResponse(
            model_id=model.id,
            model_name=model.name,
            supported=supported,
            root_path=str(self.lora_root.resolve()),
            folder_path=str(folders[0].resolve()),
            files=files,
            message=message,
        )

    def validate_lora_path(self, model_id: str, lora_path: str) -> Path:
        catalog = self.lora_catalog(model_id)
        if not catalog.supported:
            raise ModelArtifactError(
                "LORA_UNSUPPORTED_MODEL",
                f"Model '{model_id}' does not support LoRA weights.",
                status_code=422,
            )
        candidate = Path(lora_path).expanduser().resolve()
        allowed_folders = [folder.resolve() for folder in self._lora_folders(model_id)]
        if not self._compatible_lora_file(candidate) or candidate.parent not in allowed_folders:
            raise ModelArtifactError(
                "LORA_FILE_NOT_FOUND",
                f"Choose a compatible LoRA file from model-cache\\loras\\{model_id}.",
                status_code=422,
            )
        return candidate
    def download_status(self, model_id: str) -> ModelDownloadResponse:
        model = self._model(model_id)
        with self._download_lock:
            return self._download_status.get(model_id, ModelDownloadResponse(
                model_id=model_id,
                repo_id=model.download_repo_id,
                state="idle",
                progress=0,
                message="Ready to download the model.",
            )).model_copy(deep=True)

    def start_download(self, model_id: str) -> ModelDownloadResponse:
        model = self._model(model_id)
        if not model.download_repo_id:
            raise ModelArtifactError(
                "MODEL_DOWNLOAD_UNAVAILABLE",
                f"Model '{model_id}' does not have an automated download source.",
                status_code=409,
            )
        with self._download_lock:
            current = self._download_status.get(model_id)
            if current is not None and current.state == "downloading":
                return current.model_copy(deep=True)
            status = ModelDownloadResponse(
                model_id=model_id,
                repo_id=model.download_repo_id,
                state="downloading",
                progress=0,
                message=f"Downloading {model.name} from {model.download_repo_id}…",
            )
            self._download_status[model_id] = status
        Thread(target=self._download_worker, args=(model_id,), daemon=True, name=f"model-download-{model_id}").start()
        return status

    def _download_worker(self, model_id: str) -> None:
        model = self._model(model_id)
        try:
            from huggingface_hub import hf_hub_download, snapshot_download
        except ImportError as exc:
            self._set_download_failed(model, f"Native download support is not installed: {exc}")
            return
        target = self.download_root / model_id
        try:
            target.mkdir(parents=True, exist_ok=True)
            if model.download_filename:
                downloaded_path = hf_hub_download(
                    repo_id=model.download_repo_id,
                    filename=model.download_filename,
                    revision=model.download_revision,
                    local_dir=str(target),
                )
                artifact = self.import_artifact(model_id, downloaded_path)
                artifact = self.verify_artifact(model_id)
            else:
                snapshot_download(
                    repo_id=model.download_repo_id,
                    revision=model.download_revision,
                    local_dir=str(target),
                )
                artifact = self.reference_artifact(model_id, str(target))
            with self._download_lock:
                self._download_status[model_id] = ModelDownloadResponse(
                    model_id=model_id,
                    repo_id=model.download_repo_id,
                    state="complete",
                    progress=100,
                    message="Model downloaded and verified in the local model cache.",
                    artifact=artifact,
                )
        except Exception as exc:
            self._set_download_failed(model, f"Model download failed: {exc}")
    def _set_download_failed(self, model: ModelManifest, message: str) -> None:
        with self._download_lock:
            self._download_status[model.id] = ModelDownloadResponse(
                model_id=model.id,
                repo_id=model.download_repo_id,
                state="failed",
                progress=0,
                message=message,
            )

    def import_artifact(
        self,
        model_id: str,
        source_path: str,
        expected_sha256: str | None = None,
    ) -> ModelArtifactManifest:
        model = self._model(model_id)
        if model.artifact_kind == "none":
            raise ModelArtifactError(
                "MODEL_ARTIFACT_NOT_REQUIRED",
                f"Model '{model_id}' does not require an imported artifact.",
            )

        source = self._source_path(source_path)
        digest, size_bytes, file_count = self._digest(source)
        expected = expected_sha256.lower() if expected_sha256 else None
        if expected and digest != expected:
            raise ModelArtifactError(
                "ARTIFACT_HASH_MISMATCH",
                "The imported artifact hash does not match the expected SHA-256 value.",
            )

        target = self._artifact_path(model_id)
        self._replace_artifact(source, target)
        status = "verified" if expected else "imported"
        now = datetime.now(timezone.utc)
        manifest = ModelArtifactManifest(
            model_id=model_id,
            artifact_kind=model.artifact_kind,
            source_path=str(source),
            managed_path=self._relative(target),
            storage_mode="managed_copy",
            size_bytes=size_bytes,
            file_count=file_count,
            sha256=digest,
            expected_sha256=expected,
            status=status,
            imported_at=now,
            verified_at=now if expected else None,
            message=(
                "Artifact imported and hash verified."
                if expected
                else "Artifact imported; run verification before loading it."
            ),
        )
        self._write_manifest(manifest)
        if status == "verified":
            self.model_registry.update_artifact(model_id, manifest.managed_path)
        return manifest

    def reference_artifact(
        self,
        model_id: str,
        source_path: str,
        expected_sha256: str | None = None,
    ) -> ModelArtifactManifest:
        model = self._model(model_id)
        if model.artifact_kind == "none":
            raise ModelArtifactError(
                "MODEL_ARTIFACT_NOT_REQUIRED",
                f"Model '{model_id}' does not require an imported artifact.",
            )
        source = self._source_path(source_path)
        if not source.is_dir():
            raise ModelArtifactError(
                "ARTIFACT_REFERENCE_REQUIRES_DIRECTORY",
                "An external model reference must point to a Diffusers directory.",
                status_code=422,
            )
        digest, size_bytes, file_count = self._digest(source)
        expected = expected_sha256.lower() if expected_sha256 else None
        if expected and digest != expected:
            raise ModelArtifactError(
                "ARTIFACT_HASH_MISMATCH",
                "The referenced artifact hash does not match the expected SHA-256 value.",
            )
        now = datetime.now(timezone.utc)
        manifest = ModelArtifactManifest(
            model_id=model_id,
            artifact_kind=model.artifact_kind,
            source_path=str(source),
            managed_path=str(source),
            storage_mode="external_reference",
            size_bytes=size_bytes,
            file_count=file_count,
            sha256=digest,
            expected_sha256=expected,
            status="verified",
            imported_at=now,
            verified_at=now,
            message="External model directory referenced and hash verified.",
        )
        self._write_manifest(manifest)
        if manifest.status == "verified":
            self.model_registry.update_artifact(model_id, manifest.managed_path)
        return manifest

    def resolve_artifact_path(self, model_id: str) -> Path | None:
        self._model(model_id)
        record = self._read_manifest(model_id)
        if record is None or record.status != "verified":
            return None
        target = self._target_for_record(record)
        return target if target.is_dir() or target.is_file() else None

    def verify_artifact(self, model_id: str) -> ModelArtifactManifest:
        model = self._model(model_id)
        record = self._read_manifest(model_id)
        if record is None:
            raise ModelArtifactError(
                "ARTIFACT_NOT_IMPORTED",
                f"No imported artifact exists for model '{model_id}'.",
            )
        target = self._target_for_record(record)
        if not target.exists():
            updated = record.model_copy(
                update={
                    "status": "missing",
                    "verified_at": None,
                    "message": "Managed artifact is missing from the model store.",
                }
            )
            self._write_manifest(updated)
            raise ModelArtifactError("ARTIFACT_MISSING", updated.message)

        digest, size_bytes, file_count = self._digest(target)
        if digest != record.sha256:
            updated = record.model_copy(
                update={
                    "status": "mismatch",
                    "size_bytes": size_bytes,
                    "file_count": file_count,
                    "verified_at": None,
                    "message": "Managed artifact hash does not match its import manifest.",
                }
            )
            self._write_manifest(updated)
            raise ModelArtifactError("ARTIFACT_HASH_MISMATCH", updated.message)

        verified = record.model_copy(
            update={
                "status": "verified",
                "size_bytes": size_bytes,
                "file_count": file_count,
                "verified_at": datetime.now(timezone.utc),
                "message": "Managed artifact exists and matches its SHA-256 manifest.",
            }
        )
        self._write_manifest(verified)
        self.model_registry.update_artifact(model_id, verified.managed_path)
        return verified

    def repair_artifact(self, model_id: str) -> ModelArtifactManifest:
        record = self._read_manifest(model_id)
        if record is None:
            raise ModelArtifactError(
                "ARTIFACT_NOT_IMPORTED",
                f"No imported artifact exists for model '{model_id}'.",
            )
        if record.storage_mode == "external_reference":
            return self.verify_artifact(model_id)
        return self.import_artifact(model_id, record.source_path, record.sha256)

    def disable_artifact(self, model_id: str) -> ModelArtifactManifest:
        self._model(model_id)
        record = self._read_manifest(model_id)
        if record is None:
            raise ModelArtifactError(
                "ARTIFACT_NOT_IMPORTED",
                f"No imported artifact exists for model '{model_id}'.",
            )
        disabled = record.model_copy(
            update={
                "status": "disabled",
                "verified_at": None,
                "message": "Artifact is disabled and will not be used for model loading. Verify it to re-enable.",
            }
        )
        self._write_manifest(disabled)
        self.model_registry.clear_artifact(model_id)
        return disabled

    def uninstall_artifact(self, model_id: str) -> str:
        self._model(model_id)
        record = self._read_manifest(model_id)
        if record is None:
            raise ModelArtifactError(
                "ARTIFACT_NOT_IMPORTED",
                f"No imported artifact exists for model '{model_id}'.",
            )
        if record.storage_mode == "managed_copy":
            target = self._target_for_record(record).resolve()
            models_root = self.models_root.resolve()
            if not target.is_relative_to(models_root):
                raise ModelArtifactError(
                    "ARTIFACT_DELETE_BLOCKED",
                    "The managed artifact target is outside the application model store.",
                    status_code=409,
                )
            if target.is_dir():
                shutil.rmtree(target)
            elif target.exists():
                target.unlink()
        manifest_path = self._manifest_path(model_id)
        if manifest_path.exists():
            manifest_path.unlink()
        self.model_registry.clear_artifact(model_id)
        return "Artifact uninstalled; external source files were not modified."
    def status(self, model_id: str) -> ModelArtifactManifest | None:
        self._model(model_id)
        return self._read_manifest(model_id)

    def _model(self, model_id: str) -> ModelManifest:
        if not self.model_id_pattern.fullmatch(model_id):
            raise ModelArtifactError("INVALID_MODEL_ID", "Model ID contains unsupported path characters.", status_code=422)
        for manifest in self.model_registry.manifests():
            if manifest.id == model_id:
                return manifest
        raise ModelArtifactError("MODEL_NOT_FOUND", f"Model '{model_id}' was not found.", status_code=404)

    @staticmethod
    def _source_path(source_path: str) -> Path:
        source = Path(source_path).expanduser().resolve()
        if not source.exists():
            raise ModelArtifactError("ARTIFACT_SOURCE_NOT_FOUND", "The source artifact path does not exist.", status_code=404)
        if not source.is_file() and not source.is_dir():
            raise ModelArtifactError("ARTIFACT_SOURCE_INVALID", "The source artifact must be a file or directory.", status_code=422)
        return source

    def _artifact_path(self, model_id: str) -> Path:
        return self.models_root / model_id / "artifact"

    def _manifest_path(self, model_id: str) -> Path:
        return self.models_root / model_id / "artifact.json"

    def _relative(self, path: Path) -> str:
        return path.relative_to(self.data_root).as_posix()

    def _target_for_record(self, record: ModelArtifactManifest) -> Path:
        if record.storage_mode == "external_reference":
            return Path(record.managed_path)
        return self.data_root / record.managed_path

    def _read_manifest(self, model_id: str) -> ModelArtifactManifest | None:
        path = self._manifest_path(model_id)
        if not path.is_file():
            return None
        try:
            return ModelArtifactManifest.model_validate(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, ValueError) as exc:
            raise ModelArtifactError("ARTIFACT_MANIFEST_INVALID", f"Artifact manifest could not be read: {exc}.", status_code=500) from exc

    def _write_manifest(self, manifest: ModelArtifactManifest) -> None:
        path = self._manifest_path(manifest.model_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(manifest.model_dump_json(indent=2), encoding="utf-8")

    @staticmethod
    def _digest(path: Path) -> tuple[str, int, int]:
        digest = hashlib.sha256()
        size_bytes = 0
        file_count = 0
        paths = [path] if path.is_file() else sorted(item for item in path.rglob("*") if item.is_file())
        for item in paths:
            if not path.is_file():
                relative = item.relative_to(path).as_posix()
                digest.update(relative.encode("utf-8"))
                digest.update(b"\0")
            with item.open("rb") as handle:
                while chunk := handle.read(1024 * 1024):
                    digest.update(chunk)
                    size_bytes += len(chunk)
            file_count += 1
        return digest.hexdigest(), size_bytes, file_count

    @staticmethod
    def _replace_artifact(source: Path, target: Path) -> None:
        staging = target.parent / "artifact.importing"
        if staging.exists():
            shutil.rmtree(staging) if staging.is_dir() else staging.unlink()
        target.parent.mkdir(parents=True, exist_ok=True)
        if source.is_dir():
            shutil.copytree(source, staging)
        else:
            shutil.copy2(source, staging)
        if target.exists():
            shutil.rmtree(target) if target.is_dir() else target.unlink()
        staging.replace(target)

    def _restore_verified_artifacts(self) -> None:
        for model in self.model_registry.manifests():
            record = self._read_manifest(model.id)
            if record is None or record.status != "verified":
                continue
            target = self._target_for_record(record)
            if not target.exists():
                continue
            digest, size_bytes, file_count = self._digest(target)
            if digest == record.sha256:
                self.model_registry.update_artifact(model.id, record.managed_path)
            else:
                self._write_manifest(
                    record.model_copy(
                        update={
                            "status": "mismatch",
                            "size_bytes": size_bytes,
                            "file_count": file_count,
                            "verified_at": None,
                            "message": "Managed artifact hash does not match its import manifest.",
                        }
                    )
                )
