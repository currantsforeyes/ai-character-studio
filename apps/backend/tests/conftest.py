from pathlib import Path
from datetime import datetime, timezone
import sys

import pytest
from fastapi.testclient import TestClient

TESTS_ROOT = Path(__file__).resolve().parent
BACKEND_ROOT = TESTS_ROOT.parents[0]
for import_root in (TESTS_ROOT, BACKEND_ROOT):
    if str(import_root) not in sys.path:
        sys.path.insert(0, str(import_root))

from migration_helpers import migrate_database
from character_studio_backend.app import create_app
from character_studio_backend.db.database import database_url_for
from character_studio_backend.services import CharacterStudioService
from character_studio_backend.schemas import HardwareResponse


class DeterministicHardwareDetector:
    def detect(self) -> HardwareResponse:
        return HardwareResponse(
            platform="test",
            python_version="3.12.0",
            cpu_name="test-cpu",
            cpu_count=4,
            memory_total_mb=16384,
            gpu_available=False,
            gpus=[],
            nvidia_smi_available=False,
            cuda_available=False,
            nvcc_available=False,
            torch_available=False,
            torch_cuda_available=False,
            recommended_execution="cpu",
            detected_at=datetime.now(timezone.utc),
        )


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    import character_studio_backend.app as app_module

    monkeypatch.setattr(app_module, "HardwareDetector", DeterministicHardwareDetector)
    monkeypatch.setenv(
        "CHARACTER_STUDIO_NATIVE_IDENTITY_ADAPTER_PATH",
        str(tmp_path / "missing-identity-adapter"),
    )
    monkeypatch.setenv(
        "CHARACTER_STUDIO_MODEL_CACHE_DIR",
        str(tmp_path / "model-cache"),
    )
    data_root = tmp_path / "character-studio-data"
    database_url = database_url_for(data_root)
    migrate_database(database_url)
    service = CharacterStudioService(data_root=data_root, database_url=database_url)
    application = create_app(service)
    with TestClient(application, headers={"X-Character-Studio-Session": application.state.session_token}) as test_client:
        yield test_client
