"""Resolve mutable data, bundled resources, and worker commands in all runtime modes."""

from __future__ import annotations

import os
from pathlib import Path
import sys


APP_DATA_FOLDER = "Character Studio"


def is_frozen_runtime() -> bool:
    """Return whether the backend is running from a freezer-generated executable."""
    return bool(getattr(sys, "frozen", False))


def application_root() -> Path:
    """Return the source project root or the frozen executable directory."""
    configured = os.environ.get("CHARACTER_STUDIO_PROJECT_ROOT", "").strip()
    if configured:
        return Path(configured).expanduser().resolve()
    if is_frozen_runtime():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[3]


def bundled_resource_root() -> Path:
    """Return the root containing packaged migrations and catalog resources."""
    configured = os.environ.get("CHARACTER_STUDIO_RESOURCE_DIR", "").strip()
    if configured:
        return Path(configured).expanduser().resolve()
    frozen_root = getattr(sys, "_MEIPASS", None)
    if frozen_root:
        return Path(str(frozen_root)).resolve()
    return Path(__file__).resolve().parents[1]


def default_data_root() -> Path:
    """Resolve mutable application data without depending on the source checkout."""
    configured = os.environ.get("CHARACTER_STUDIO_DATA_DIR", "").strip()
    if configured:
        return Path(configured).expanduser().resolve()
    if is_frozen_runtime():
        local_app_data = os.environ.get("LOCALAPPDATA", "").strip()
        if local_app_data:
            return Path(local_app_data).expanduser().resolve() / APP_DATA_FOLDER
        return Path.home() / ".character-studio"
    return application_root() / ".character-studio-data"


def default_model_cache_root(data_root: Path | None = None) -> Path:
    """Resolve model storage for development and installed builds."""
    configured = os.environ.get("CHARACTER_STUDIO_MODEL_CACHE_DIR", "").strip()
    if configured:
        return Path(configured).expanduser().resolve()
    if is_frozen_runtime():
        return (data_root or default_data_root()) / "model-cache"
    return application_root() / "model-cache"


def worker_command(runtime_id: str) -> list[str]:
    """Build the worker command for a module, shared frozen binary, or override."""
    configured = os.environ.get("CHARACTER_STUDIO_WORKER_EXECUTABLE", "").strip()
    if configured:
        return [
            str(Path(configured).expanduser().resolve()),
            "--runtime-id",
            runtime_id,
        ]
    if is_frozen_runtime():
        return [sys.executable, "worker", "--runtime-id", runtime_id]
    return [
        sys.executable,
        "-m",
        "character_studio_backend.worker",
        "--runtime-id",
        runtime_id,
    ]


def worker_working_directory(project_root: Path | None = None) -> Path:
    """Return a stable working directory for the isolated worker process."""
    configured = os.environ.get("CHARACTER_STUDIO_WORKER_EXECUTABLE", "").strip()
    if configured:
        return Path(configured).expanduser().resolve().parent
    if is_frozen_runtime():
        return Path(sys.executable).resolve().parent
    return project_root or application_root()
