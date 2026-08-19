import json
import sqlite3
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import character_studio_backend.packaged_runtime as packaged_runtime

from character_studio_backend.packaged_runtime import apply_migrations, build_parser
from character_studio_backend.runtime_paths import (
    APP_DATA_FOLDER,
    application_root,
    bundled_resource_root,
    default_data_root,
    default_model_cache_root,
    worker_command,
    worker_working_directory,
)


RUNTIME_ENVIRONMENT_KEYS = (
    "CHARACTER_STUDIO_DATA_DIR",
    "CHARACTER_STUDIO_MODEL_CACHE_DIR",
    "CHARACTER_STUDIO_PROJECT_ROOT",
    "CHARACTER_STUDIO_RESOURCE_DIR",
    "CHARACTER_STUDIO_WORKER_EXECUTABLE",
)


def clear_runtime_environment(monkeypatch) -> None:
    for key in RUNTIME_ENVIRONMENT_KEYS:
        monkeypatch.delenv(key, raising=False)


def test_source_runtime_paths_preserve_project_layout(monkeypatch, tmp_path: Path) -> None:
    clear_runtime_environment(monkeypatch)
    monkeypatch.delattr(sys, "frozen", raising=False)
    monkeypatch.setenv("CHARACTER_STUDIO_PROJECT_ROOT", str(tmp_path))

    assert application_root() == tmp_path.resolve()
    assert default_data_root() == tmp_path.resolve() / ".character-studio-data"
    assert default_model_cache_root() == tmp_path.resolve() / "model-cache"
    assert bundled_resource_root().name == "backend"


def test_frozen_runtime_uses_local_app_data_and_shared_worker_binary(
    monkeypatch,
    tmp_path: Path,
) -> None:
    clear_runtime_environment(monkeypatch)
    runtime = tmp_path / "installed" / "character-studio-runtime.exe"
    local_app_data = tmp_path / "local-app-data"
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(runtime))
    monkeypatch.setenv("LOCALAPPDATA", str(local_app_data))

    expected_data_root = local_app_data.resolve() / APP_DATA_FOLDER
    assert application_root() == runtime.parent.resolve()
    assert default_data_root() == expected_data_root
    assert default_model_cache_root() == expected_data_root / "model-cache"
    assert worker_command("torch-cuda") == [
        str(runtime),
        "worker",
        "--runtime-id",
        "torch-cuda",
    ]
    assert worker_working_directory() == runtime.parent.resolve()


def test_worker_executable_override_supports_a_dedicated_sidecar(
    monkeypatch,
    tmp_path: Path,
) -> None:
    clear_runtime_environment(monkeypatch)
    worker = tmp_path / "sidecars" / "character-studio-worker.exe"
    monkeypatch.setenv("CHARACTER_STUDIO_WORKER_EXECUTABLE", str(worker))

    assert worker_command("mock-runtime") == [
        str(worker.resolve()),
        "--runtime-id",
        "mock-runtime",
    ]
    assert worker_working_directory() == worker.parent.resolve()


def test_packaged_runtime_parser_exposes_backend_and_worker_modes(tmp_path: Path) -> None:
    parser = build_parser()
    backend = parser.parse_args(
        [
            "backend",
            "--port",
            "9876",
            "--data-dir",
            str(tmp_path / "data"),
            "--model-cache-dir",
            str(tmp_path / "models"),
        ]
    )
    worker = parser.parse_args(["worker", "--runtime-id", "torch-cuda"])

    assert backend.command == "backend"
    assert backend.port == 9876
    assert worker.command == "worker"
    assert worker.runtime_id == "torch-cuda"


def test_packaged_runtime_applies_all_migrations(tmp_path: Path) -> None:
    backend_root = Path(__file__).resolve().parents[1]
    data_root = tmp_path / "application-data"

    apply_migrations(data_root, backend_root)

    database_path = data_root / "character_studio.db"
    assert database_path.is_file()
    with sqlite3.connect(database_path) as connection:
        version = connection.execute("SELECT version_num FROM alembic_version").fetchone()
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
    assert version == ("0016_outfit_references",)
    assert {"characters", "generation_jobs", "generated_assets"} <= tables

def test_backend_command_uses_single_imported_application(monkeypatch, tmp_path: Path) -> None:
    data_root = tmp_path / "data"
    model_cache_root = tmp_path / "models"
    application = object()
    calls: dict[str, object] = {}

    app_module = ModuleType("character_studio_backend.app")
    app_module.app = application
    uvicorn_module = ModuleType("uvicorn")

    def fake_run(app, **kwargs) -> None:
        calls["application"] = app
        calls["kwargs"] = kwargs

    uvicorn_module.run = fake_run
    monkeypatch.setitem(sys.modules, "character_studio_backend.app", app_module)
    monkeypatch.setitem(sys.modules, "uvicorn", uvicorn_module)
    monkeypatch.setattr(
        packaged_runtime,
        "apply_migrations",
        lambda root: calls.setdefault("migrations", root),
    )
    args = SimpleNamespace(
        data_dir=str(data_root),
        model_cache_dir=str(model_cache_root),
        host="127.0.0.1",
        port=9876,
    )

    assert packaged_runtime._run_backend(args) == 0
    assert calls["migrations"] == data_root.resolve()
    assert calls["application"] is application
    assert calls["kwargs"]["host"] == "127.0.0.1"
    assert calls["kwargs"]["port"] == 9876
    assert calls["kwargs"]["access_log"] is False


def test_windows_distribution_is_offline_per_user_and_media_validated() -> None:
    project_root = Path(__file__).resolve().parents[3]
    tauri_config = json.loads(
        (project_root / "apps" / "desktop" / "src-tauri" / "tauri.conf.json").read_text(
            encoding="utf-8"
        )
    )
    windows_bundle = tauri_config["bundle"]["windows"]

    assert tauri_config["bundle"]["active"] is True
    assert tauri_config["bundle"]["targets"] == ["msi"]
    assert windows_bundle["webviewInstallMode"] == {"type": "offlineInstaller"}
    assert windows_bundle["wix"]["template"] == "packaging/wix/main.wxs"

    wix_template = (
        project_root
        / "apps"
        / "desktop"
        / "src-tauri"
        / "packaging"
        / "wix"
        / "main.wxs"
    ).read_text(encoding="utf-8")
    assert 'InstallScope="perUser"' in wix_template
    assert '<Directory Id="LocalAppDataFolder">' in wix_template
    assert 'EmbedCab="no"' in wix_template
    assert 'MaximumUncompressedMediaSize="500"' in wix_template

    build_script = (project_root / "scripts" / "build-windows-desktop.ps1").read_text(
        encoding="utf-8"
    )
    assert "Get-ExternalMsiCabinets" in build_script
    assert "The WiX output predates this build" in build_script
    assert "references a missing cabinet" in build_script

    runtime_spec = (
        project_root / "apps" / "backend" / "packaging" / "character_studio_runtime.spec"
    ).read_text(encoding="utf-8")
    assert 'collect_all("torch") here duplicates' in runtime_spec
    assert '"cusolvermg64_11.dll"' in runtime_spec
