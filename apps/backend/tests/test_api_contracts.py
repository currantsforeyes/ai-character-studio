import base64
from pathlib import Path
from time import monotonic, sleep

from fastapi.testclient import TestClient


def create_character(client: TestClient) -> dict:
    response = client.post(
        "/api/v1/characters",
        json={"name": "Contract Character", "description": "Test character"},
    )
    assert response.status_code == 201
    return response.json()


def test_health_contract(client: TestClient) -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["phase"] == "phase-0"
    assert response.json()["worker"] == "offline"
    assert response.json()["service"] == "character-studio-backend"


def test_character_and_reference_contracts(client: TestClient) -> None:
    character = create_character(client)

    reference_response = client.post(
        f"/api/v1/characters/{character['id']}/references",
        json={
            "source_path": "test://identity-reference",
            "label": "Primary test reference",
        },
    )

    assert reference_response.status_code == 201
    reference = reference_response.json()
    assert reference["character_id"] == character["id"]
    assert reference["approved"] is False

    list_response = client.get(f"/api/v1/characters/{character['id']}/references")
    assert list_response.status_code == 200
    assert [item["id"] for item in list_response.json()] == [reference["id"]]

    characters_response = client.get("/api/v1/characters")
    assert characters_response.status_code == 200
    assert characters_response.json()[0]["references_count"] == 1


def test_structured_errors_and_validation(client: TestClient) -> None:
    missing_reference = client.post(
        "/api/v1/characters/missing/references",
        json={"source_path": "test://missing"},
    )
    assert missing_reference.status_code == 404
    assert missing_reference.json()["error"]["code"] == "NOT_FOUND"

    invalid_character = client.post("/api/v1/characters", json={"name": ""})
    assert invalid_character.status_code == 422
    error = invalid_character.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert "body.name" in error["details"]


def test_mock_generation_contract_and_artifacts(client: TestClient) -> None:
    character = create_character(client)
    response = client.post(
        "/api/v1/generations",
        json={
            "character_id": character["id"],
            "prompt": "A test portrait",
            "template": "character_portrait",
            "seed": 123,
        },
    )

    assert response.status_code == 202
    job = response.json()
    assert job["status"] == "queued"

    deadline = monotonic() + 3
    while job["status"] != "complete" and monotonic() < deadline:
        sleep(0.05)
        job = client.get(f"/api/v1/jobs/{job['id']}").json()

    assert job["status"] == "complete"
    assert job["asset"]["seed"] == 123

    from pathlib import Path

    assert Path(job["asset"]["preview_path"]).is_file()
    assert Path(job["asset"]["manifest_path"]).is_file()

    preview_response = client.get("/api/v1/jobs/" + job["id"] + "/preview")
    assert preview_response.status_code == 200
    assert preview_response.headers["content-type"].startswith("image/svg+xml")
    assert preview_response.content.startswith(b"<?xml")


def test_omitted_seed_is_randomized_and_persisted(client: TestClient) -> None:
    character = create_character(client)
    payload = {"character_id": character["id"], "prompt": "A random seed portrait"}
    first = client.post("/api/v1/generations", json=payload).json()
    second = client.post("/api/v1/generations", json=payload).json()

    assert 1 <= first["seed"] <= 2_147_483_647
    assert 1 <= second["seed"] <= 2_147_483_647
    assert first["seed"] != second["seed"]


def test_websocket_job_progress_contract(client: TestClient) -> None:
    character = create_character(client)
    job = client.post(
        "/api/v1/generations",
        json={
            "character_id": character["id"],
            "prompt": "A WebSocket test portrait",
            "template": "character_portrait",
            "seed": 456,
        },
    ).json()

    statuses: list[str] = []
    with client.websocket_connect(f"/api/v1/ws/jobs/{job['id']}?session_token={client.app.state.session_token}") as socket:
        while True:
            event = socket.receive_json()
            statuses.append(event["status"])
            if event["status"] == "complete":
                assert event["asset"]["seed"] == 456
                break

    assert statuses[-1] == "complete"
    assert "generating" in statuses
    assert "post_processing" in statuses


def test_full_body_recipe_defaults_and_persists(client: TestClient) -> None:
    character = create_character(client)
    catalog = client.get("/api/v1/catalog")
    assert catalog.status_code == 200
    recipe = next(item for item in catalog.json()["recipes"] if item["id"] == "full_body")
    assert recipe["default_aspect_ratio"] == "3:4"
    assert recipe["default_quality_profile"] == "high"

    response = client.post(
        "/api/v1/generations",
        json={
            "character_id": character["id"],
            "prompt": "A confident character in a tailored outfit.",
            "recipe_id": "full_body",
        },
    )
    assert response.status_code == 202
    job = response.json()
    assert job["recipe_id"] == "full_body"
    assert job["aspect_ratio"] == "3:4"
    assert job["quality_profile"] == "high"
    assert job["preset_ids"] == ["composition_full_body"]
    assert "Recipe direction:" in job["prompt"]
    persisted = client.get(f"/api/v1/jobs/{job['id']}")
    assert persisted.json()["recipe_id"] == "full_body"


def test_character_scene_recipe_defaults_and_persists(client: TestClient) -> None:
    character = create_character(client)
    catalog = client.get("/api/v1/catalog")
    assert catalog.status_code == 200
    recipe = next(item for item in catalog.json()["recipes"] if item["id"] == "character_scene")
    assert recipe["template_id"] == "character_scene"
    assert recipe["default_aspect_ratio"] == "16:9"
    assert recipe["default_quality_profile"] == "high"
    assert recipe["preset_ids"] == ["camera_wide_cinematic"]

    response = client.post(
        "/api/v1/generations",
        json={
            "character_id": character["id"],
            "prompt": "The character waiting outside a late-night train station.",
            "recipe_id": "character_scene",
        },
    )
    assert response.status_code == 202
    job = response.json()
    assert job["recipe_id"] == "character_scene"
    assert job["template"] == "character_scene"
    assert job["aspect_ratio"] == "16:9"
    assert job["quality_profile"] == "high"
    assert job["preset_ids"] == ["camera_wide_cinematic"]
    assert "coherent environment" in job["prompt"]
    assert client.get(f"/api/v1/jobs/{job['id']}").json()["recipe_id"] == "character_scene"

def test_expression_set_recipe_defaults_and_persists(client: TestClient) -> None:
    character = create_character(client)
    catalog = client.get("/api/v1/catalog")
    assert catalog.status_code == 200
    recipe = next(item for item in catalog.json()["recipes"] if item["id"] == "expression_set")
    assert recipe["template_id"] == "expression_set"
    assert recipe["default_aspect_ratio"] == "4:3"
    assert recipe["default_quality_profile"] == "high"
    assert recipe["preset_ids"] == ["composition_head_shoulders"]

    response = client.post(
        "/api/v1/generations",
        json={
            "character_id": character["id"],
            "prompt": "A calm, curious and determined sequence of expressions.",
            "recipe_id": "expression_set",
        },
    )
    assert response.status_code == 202
    job = response.json()
    assert job["recipe_id"] == "expression_set"
    assert job["template"] == "expression_set"
    assert job["aspect_ratio"] == "4:3"
    assert job["quality_profile"] == "high"
    assert job["preset_ids"] == ["composition_head_shoulders"]
    assert "compact expression set" in job["prompt"]
    assert client.get(f"/api/v1/jobs/{job['id']}").json()["recipe_id"] == "expression_set"

def test_character_sheet_recipe_defaults_and_persists(client: TestClient) -> None:
    character = create_character(client)
    catalog = client.get("/api/v1/catalog")
    assert catalog.status_code == 200
    recipe = next(item for item in catalog.json()["recipes"] if item["id"] == "character_sheet")
    assert recipe["template_id"] == "character_sheet"
    assert recipe["default_aspect_ratio"] == "4:3"
    assert recipe["default_quality_profile"] == "high"
    assert recipe["preset_ids"] == ["camera_50mm"]

    response = client.post(
        "/api/v1/generations",
        json={
            "character_id": character["id"],
            "prompt": "A clean reference sheet for the character and their wardrobe.",
            "recipe_id": "character_sheet",
        },
    )
    assert response.status_code == 202
    job = response.json()
    assert job["recipe_id"] == "character_sheet"
    assert job["template"] == "character_sheet"
    assert job["aspect_ratio"] == "4:3"
    assert job["quality_profile"] == "high"
    assert job["preset_ids"] == ["camera_50mm"]
    assert "reference sheet" in job["prompt"]
    assert client.get(f"/api/v1/jobs/{job['id']}").json()["recipe_id"] == "character_sheet"

def test_image_variation_recipe_defaults_and_persists(client: TestClient) -> None:
    character = create_character(client)
    catalog = client.get("/api/v1/catalog")
    assert catalog.status_code == 200
    catalog_data = catalog.json()
    template_ids = {item["id"] for item in catalog_data["templates"]}
    assert "image_variation" in template_ids
    recipe = next(item for item in catalog_data["recipes"] if item["id"] == "image_variation")
    assert recipe["template_id"] == "image_variation"
    assert recipe["default_aspect_ratio"] == "1:1"
    assert recipe["default_quality_profile"] == "high"
    assert recipe["preset_ids"] == []

    response = client.post(
        "/api/v1/generations",
        json={
            "character_id": character["id"],
            "prompt": "Create a fresh colour variation of the approved reference.",
            "recipe_id": "image_variation",
        },
    )
    assert response.status_code == 202
    job = response.json()
    assert job["recipe_id"] == "image_variation"
    assert job["template"] == "image_variation"
    assert job["aspect_ratio"] == "1:1"
    assert job["quality_profile"] == "high"
    assert job["preset_ids"] == []
    assert "controlled visual variation" in job["prompt"]
    assert client.get(f"/api/v1/jobs/{job['id']}").json()["recipe_id"] == "image_variation"
def test_local_session_bootstrap_and_write_protection(client: TestClient) -> None:
    session = client.get("/api/v1/session")
    assert session.status_code == 200
    assert session.json()["token"] == client.app.state.session_token

    denied = client.post(
        "/api/v1/characters",
        headers={"X-Character-Studio-Session": "invalid"},
        json={"name": "Denied", "description": "Denied"},
    )
    assert denied.status_code == 401
    assert denied.json()["error"]["code"] == "SESSION_REQUIRED"

def test_job_queue_lifecycle_and_restart_reconciliation(client: TestClient) -> None:
    from character_studio_backend.schemas import GenerationRequest, JobStatus
    from character_studio_backend.services import CharacterStudioService

    character = create_character(client)
    service = client.app.state.service
    queued = service.jobs.create(GenerationRequest(character_id=character["id"], prompt="Queue test prompt"))

    cancel_response = client.post(f"/api/v1/jobs/{queued.id}/cancel")
    assert cancel_response.status_code == 200
    assert cancel_response.json()["status"] == "cancelled"

    retry_response = client.post(f"/api/v1/jobs/{queued.id}/retry")
    assert retry_response.status_code == 202
    retried = retry_response.json()
    assert retried["status"] == "queued"

    deadline = monotonic() + 3
    while retried["status"] != "complete" and monotonic() < deadline:
        sleep(0.05)
        retried_id = retried["id"]
        retried = client.get(f"/api/v1/jobs/{retried_id}").json()
    assert retried["status"] == "complete"

    listed = client.get("/api/v1/jobs")
    assert listed.status_code == 200
    assert {item["id"] for item in listed.json()} >= {queued.id, retried["id"]}

    interrupted = service.jobs.create(GenerationRequest(character_id=character["id"], prompt="Restart test prompt"))
    restarted = CharacterStudioService(data_root=service.data_root, database_url=service.database_url)
    recovered = restarted.get_job(interrupted.id)
    assert recovered.status == JobStatus.INTERRUPTED
    assert recovered.error is not None
    from datetime import datetime, timedelta, timezone
    from character_studio_backend.db.models import GenerationJob

    stale = service.jobs.create(GenerationRequest(character_id=character["id"], prompt="Stale job test"))
    with service.session_factory() as session:
        model = session.get(GenerationJob, stale.id)
        model.updated_at = datetime.now(timezone.utc) - timedelta(minutes=10)
        session.commit()

    stale_response = client.get(f"/api/v1/jobs/{stale.id}")
    assert stale_response.status_code == 200
    assert stale_response.json()["status"] == "interrupted"
    assert "stopped responding" in stale_response.json()["error"]

def test_library_review_and_promotion_contract(client: TestClient) -> None:
    character = create_character(client)
    job = client.post(
        "/api/v1/generations",
        json={"character_id": character["id"], "prompt": "Library contract portrait", "seed": 789},
    ).json()

    deadline = monotonic() + 3
    while job["status"] != "complete" and monotonic() < deadline:
        sleep(0.05)
        job_id = job["id"]
        job = client.get(f"/api/v1/jobs/{job_id}").json()
    assert job["status"] == "complete"
    assert job["asset"]["review_status"] == "pending"

    library = client.get("/api/v1/library")
    assert library.status_code == 200
    assert library.json()[0]["id"] == job["id"]
    assert len(client.get("/api/v1/library?limit=1&offset=0").json()) == 1

    job_id = job["id"]
    rejected = client.post(f"/api/v1/jobs/{job_id}/review", json={"status": "rejected"})
    assert rejected.status_code == 200
    assert rejected.json()["asset"]["review_status"] == "rejected"

    not_kept = client.post(f"/api/v1/jobs/{job_id}/promote-to-reference", json={"confirm_canonical": True})
    assert not_kept.status_code == 409
    assert not_kept.json()["error"]["code"] == "ASSET_MUST_BE_KEPT"

    kept = client.post(f"/api/v1/jobs/{job_id}/review", json={"status": "kept"})
    assert kept.status_code == 200

    missing_confirmation = client.post(f"/api/v1/jobs/{job_id}/promote-to-reference", json={"confirm_canonical": False})
    assert missing_confirmation.status_code == 409
    assert missing_confirmation.json()["error"]["code"] == "CANONICAL_CONFIRMATION_REQUIRED"

    promoted = client.post(f"/api/v1/jobs/{job_id}/promote-to-reference", json={"confirm_canonical": True})
    assert promoted.status_code == 200
    assert promoted.json()["approved"] is True
    assert promoted.json()["source_path"] == job["asset"]["preview_path"]

def test_canonical_reference_selection_contract(client: TestClient) -> None:
    character = create_character(client)
    character_id = character["id"]
    references = []
    for label in ("First reference", "Second reference"):
        response = client.post(
            f"/api/v1/characters/{character_id}/references",
            json={"source_path": "test://" + label.replace(" ", "-"), "label": label},
        )
        assert response.status_code == 201
        references.append(response.json())

    reference_id = references[1]["id"]
    selected = client.post(
        f"/api/v1/characters/{character_id}/references/{reference_id}/canonical"
    )
    assert selected.status_code == 200
    assert selected.json()["approved"] is True

    listed = client.get(f"/api/v1/characters/{character_id}/references")
    assert listed.status_code == 200
    assert [item["approved"] for item in listed.json()] == [False, True]

    missing = client.post(f"/api/v1/characters/{character_id}/references/missing/canonical")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "NOT_FOUND"

def test_reference_thumbnail_and_review_contract(client: TestClient) -> None:
    character = create_character(client)
    character_id = character["id"]
    thumbnail = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
    created = client.post(
        f"/api/v1/characters/{character_id}/references",
        json={"source_path": "portrait.png", "label": "Imported portrait", "thumbnail_data": thumbnail},
    )
    assert created.status_code == 201
    reference = created.json()
    reference_id = reference["id"]
    assert reference["approval_status"] == "pending"
    assert reference["media_type"] == "image/png"
    assert reference["thumbnail_path"] is not None

    thumbnail_response = client.get(f"/api/v1/characters/{character_id}/references/{reference_id}/thumbnail")
    assert thumbnail_response.status_code == 200
    assert thumbnail_response.headers["content-type"].startswith("image/png")

    rejected = client.post(f"/api/v1/characters/{character_id}/references/{reference_id}/review", json={"status": "rejected"})
    assert rejected.status_code == 200
    assert rejected.json()["approval_status"] == "rejected"

    approved = client.post(f"/api/v1/characters/{character_id}/references/{reference_id}/review", json={"status": "approved"})
    assert approved.status_code == 200
    character = client.get("/api/v1/characters").json()[0]
    assert character["thumbnail_reference_id"] == reference_id
    assert approved.json()["approval_status"] == "approved"
    assert approved.json()["approved"] is True
def test_uploaded_reference_can_create_thumbnail_without_source_path(client: TestClient) -> None:
    character = create_character(client)
    thumbnail = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="

    created = client.post(
        f"/api/v1/characters/{character['id']}/references",
        json={"label": "Uploaded only", "thumbnail_data": thumbnail},
    )

    assert created.status_code == 201
    reference = created.json()
    assert reference["source_path"] == reference["thumbnail_path"]
    assert reference["media_type"] == "image/png"

def test_reference_source_image_creates_thumbnail_automatically(client: TestClient, tmp_path) -> None:
    character = create_character(client)
    source = tmp_path / "uploaded-reference.png"
    source.write_bytes(b"uploaded image bytes")

    created = client.post(
        f"/api/v1/characters/{character['id']}/references",
        json={"source_path": str(source), "label": "Automatic preview"},
    )

    assert created.status_code == 201
    reference = created.json()
    assert reference["thumbnail_path"] is not None
    assert reference["media_type"] == "image/png"

def test_character_revision_history_and_restore_contract(client: TestClient) -> None:
    character = create_character(client)
    character_id = character["id"]
    references = []
    for label in ("Revision first", "Revision second"):
        response = client.post(
            f"/api/v1/characters/{character_id}/references",
            json={"source_path": "test://" + label.replace(" ", "-"), "label": label},
        )
        assert response.status_code == 201
        references.append(response.json())

    first_selected = client.post(
        f"/api/v1/characters/{character_id}/references/{references[0]['id']}/canonical"
    )
    assert first_selected.status_code == 200

    revisions = client.get(f"/api/v1/characters/{character_id}/revisions")
    assert revisions.status_code == 200
    first_revision = revisions.json()[0]
    assert first_revision["revision_number"] == 1
    assert first_revision["canonical_reference_id"] == references[0]["id"]
    assert first_revision["is_current"] is True

    second_selected = client.post(
        f"/api/v1/characters/{character_id}/references/{references[1]['id']}/canonical"
    )
    assert second_selected.status_code == 200

    revisions = client.get(f"/api/v1/characters/{character_id}/revisions").json()
    assert [item["revision_number"] for item in revisions] == [2, 1]
    assert revisions[0]["canonical_reference_id"] == references[1]["id"]
    assert revisions[0]["is_current"] is True
    assert revisions[1]["is_current"] is False

    restored = client.post(
        f"/api/v1/characters/{character_id}/revisions/{first_revision['id']}/restore"
    )
    assert restored.status_code == 200
    assert restored.json()["canonical_reference_id"] == references[0]["id"]
    assert restored.json()["revision_number"] == 3
    assert restored.json()["is_current"] is True

    listed = client.get(f"/api/v1/characters/{character_id}/references").json()
    assert [item["approved"] for item in listed] == [True, False]
def test_outfit_reference_upload_creates_thumbnail_and_generation_context(client: TestClient) -> None:
    character = create_character(client)
    response = client.post(
        f"/api/v1/characters/{character['id']}/outfits",
        json={
            "name": "Uploaded Stage Outfit",
            "description": "Saved from an outfit image.",
            "reference_data": "data:image/png;base64,iVBORw0KGgo=",
        },
    )
    assert response.status_code == 201
    outfit = response.json()
    assert outfit["reference_thumbnail_path"]
    assert outfit["reference_media_type"] == "image/png"

    thumbnail = client.get(f"/api/v1/characters/{character['id']}/outfits/{outfit['id']}/reference")
    assert thumbnail.status_code == 200
    assert thumbnail.headers["content-type"] == "image/png"
    assert thumbnail.content == b"\x89PNG\r\n\x1a\n"

    generation = client.post(
        "/api/v1/generations",
        json={"character_id": character["id"], "prompt": "Use this wardrobe", "outfit_id": outfit["id"]},
    )
    assert generation.status_code == 202
    assert generation.json()["outfit_reference_path"] == outfit["reference_thumbnail_path"]

def test_character_looks_and_outfits_contract(client: TestClient) -> None:
    character = create_character(client)
    character_id = character["id"]

    outfit_response = client.post(
        f"/api/v1/characters/{character_id}/outfits",
        json={
            "name": "Black Stage Outfit",
            "description": "A reusable stage silhouette.",
            "prompt_fragments": ["black tailored jacket", "silver accents"],
            "negative_constraints": ["sportswear"],
            "tags": ["stage", "formal"],
        },
    )
    assert outfit_response.status_code == 201
    outfit = outfit_response.json()
    assert outfit["character_id"] == character_id
    assert outfit["tags"] == ["stage", "formal"]

    look_response = client.post(
        f"/api/v1/characters/{character_id}/looks",
        json={
            "name": "Editorial",
            "description": "High-contrast editorial presentation.",
            "hair": "Sleek swept-back hair",
            "makeup": "Soft graphic liner",
            "styling_notes": "Sharp studio lighting and clean lines.",
            "prompt_fragments": ["editorial portrait"],
            "negative_constraints": ["casual styling"],
            "default_outfit_id": outfit["id"],
        },
    )
    assert look_response.status_code == 201
    look = look_response.json()
    assert look["default_outfit_id"] == outfit["id"]
    assert look["prompt_fragments"] == ["editorial portrait"]

    listed_outfits = client.get(f"/api/v1/characters/{character_id}/outfits")
    assert listed_outfits.status_code == 200
    assert listed_outfits.json()[0]["id"] == outfit["id"]

    listed_looks = client.get(f"/api/v1/characters/{character_id}/looks")
    assert listed_looks.status_code == 200
    assert listed_looks.json()[0]["name"] == "Editorial"

    other_character = create_character(client)
    invalid_look = client.post(
        f"/api/v1/characters/{other_character['id']}/looks",
        json={"name": "Invalid look", "default_outfit_id": outfit["id"]},
    )
    assert invalid_look.status_code == 422
    assert invalid_look.json()["error"]["code"] == "OUTFIT_NOT_FOUND"
def test_typed_catalog_manifest_contract(client: TestClient) -> None:
    response = client.get("/api/v1/catalog")
    assert response.status_code == 200
    catalog = response.json()

    template_ids = {item["id"] for item in catalog["templates"]}
    assert {"character_portrait", "character_scene", "full_body", "expression_set", "character_sheet", "image_variation"} <= template_ids
    assert all(item["is_builtin"] is True for item in catalog["templates"])
    assert all(item["thumbnail_path"] for item in catalog["templates"])

    preset_ids = {item["id"] for item in catalog["presets"]}
    assert {"camera_85mm", "lighting_soft_window", "identity_balanced", "quality_high"} <= preset_ids
    assert all(item["conflict_group"] for item in catalog["presets"])
    assert all(isinstance(item["settings"], dict) for item in catalog["presets"])
def test_preset_conflict_resolution_contract(client: TestClient) -> None:
    resolved = client.post(
        "/api/v1/catalog/resolve",
        json={
            "preset_ids": [
                "camera_85mm",
                "lighting_soft_window",
                "camera_50mm",
                "identity_balanced",
            ]
        },
    )
    assert resolved.status_code == 200
    payload = resolved.json()
    assert payload["requested_preset_ids"] == [
        "camera_85mm",
        "lighting_soft_window",
        "camera_50mm",
        "identity_balanced",
    ]
    assert payload["resolved_preset_ids"] == [
        "camera_50mm",
        "lighting_soft_window",
        "identity_balanced",
    ]

    character = create_character(client)
    generation = client.post(
        "/api/v1/generations",
        json={
            "character_id": character["id"],
            "prompt": "Preset resolution portrait",
            "preset_ids": ["camera_85mm", "camera_50mm", "quality_high"],
        },
    )
    assert generation.status_code == 202
    assert generation.json()["preset_ids"] == ["camera_50mm", "quality_high"]

def test_preset_rewrites_generation_prompt_without_duplication(client: TestClient) -> None:
    character = create_character(client)
    payload = {
        "character_id": character["id"],
        "prompt": "A portrait of the character",
        "preset_ids": ["camera_50mm", "lighting_golden_hour"],
    }

    first = client.post("/api/v1/generations", json=payload)
    assert first.status_code == 202
    first_prompt = first.json()["prompt"]
    assert "Preset direction:" in first_prompt
    assert "natural 50mm perspective" in first_prompt
    assert "warm golden-hour light" in first_prompt

    second = client.post(
        "/api/v1/generations",
        json={**payload, "prompt": first_prompt},
    )
    assert second.status_code == 202
    assert second.json()["prompt"].count("Preset direction:") == 1

    unknown = client.post(
        "/api/v1/catalog/resolve",
        json={"preset_ids": ["missing-preset"]},
    )
    assert unknown.status_code == 422
    assert unknown.json()["error"]["code"] == "UNKNOWN_PRESET"

def test_user_resources_save_reopen_and_collection_contract(client: TestClient) -> None:
    character = create_character(client)
    generation = client.post(
        "/api/v1/generations",
        json={
            "character_id": character["id"],
            "prompt": "Saved editorial direction",
            "template": "editorial_portrait",
            "preset_ids": ["camera_50mm", "lighting_soft_window"],
        },
    )
    assert generation.status_code == 202
    job = generation.json()
    deadline = monotonic() + 3
    while job["status"] != "complete" and monotonic() < deadline:
        sleep(0.05)
        job = client.get(f"/api/v1/jobs/{job['id']}").json()
    assert job["status"] == "complete"

    saved = client.post(
        f"/api/v1/jobs/{job['id']}/save-template",
        json={
            "name": "Editorial launch",
            "description": "Reusable launch direction.",
            "scope": "character",
            "character_id": character["id"],
        },
    )
    assert saved.status_code == 201
    template = saved.json()
    assert template["scope"] == "character"
    assert template["character_id"] == character["id"]
    assert template["template"] == "editorial_portrait"
    assert template["preset_ids"] == ["camera_50mm", "lighting_soft_window"]

    updated = client.patch(
        f"/api/v1/templates/{template['id']}",
        json={"name": "Editorial launch v2", "prompt": "A brighter saved direction"},
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Editorial launch v2"
    assert updated.json()["prompt"] == "A brighter saved direction"

    listed = client.get(f"/api/v1/templates?character_id={character['id']}")
    assert listed.status_code == 200
    assert listed.json()[0]["id"] == template["id"]

    from character_studio_backend.services import CharacterStudioService
    current_service = client.app.state.service
    restarted = CharacterStudioService(
        data_root=current_service.data_root,
        database_url=current_service.database_url,
    )
    assert restarted.list_user_templates(character["id"])[0].id == template["id"]

    preset = client.post(
        "/api/v1/user-presets",
        json={
            "name": "Warm launch",
            "category": "Creative stack",
            "conflict_group": "lighting.source",
            "settings": {"lighting": "warm_launch"},
            "tags": ["launch"],
        },
    )
    assert preset.status_code == 201
    preset_id = preset.json()["id"]
    catalog = client.get("/api/v1/catalog").json()
    assert any(item["id"] == preset_id and item["is_builtin"] is False for item in catalog["presets"])

    collection = client.post(
        "/api/v1/collections",
        json={
            "name": "Launch era",
            "description": "Recurring project resources.",
            "character_id": character["id"],
            "template_ids": [template["id"], "editorial_portrait"],
            "preset_ids": [preset_id],
        },
    )
    assert collection.status_code == 201
    assert collection.json()["template_ids"] == [template["id"], "editorial_portrait"]
    assert collection.json()["preset_ids"] == [preset_id]
def test_generation_context_picker_contract(client: TestClient) -> None:
    character = create_character(client)
    outfit = client.post(
        f"/api/v1/characters/{character['id']}/outfits",
        json={"name": "Launch wardrobe", "description": "A reusable launch outfit."},
    ).json()
    look = client.post(
        f"/api/v1/characters/{character['id']}/looks",
        json={
            "name": "Editorial look",
            "description": "A polished presentation direction.",
            "hair": "Sleek",
            "makeup": "Soft liner",
            "styling_notes": "Clean studio finish",
            "default_outfit_id": outfit["id"],
        },
    ).json()
    reference = client.post(
        f"/api/v1/characters/{character['id']}/references",
        json={"source_path": "portrait.png", "label": "Canonical portrait"},
    ).json()

    canonical = client.post(f"/api/v1/characters/{character['id']}/references/{reference['id']}/canonical")
    assert canonical.status_code == 200

    response = client.post(
        "/api/v1/generations",
        json={
            "character_id": character["id"],
            "prompt": "Context picker portrait",
            "look_id": look["id"],
            "outfit_id": outfit["id"],
            "reference_id": reference["id"],
        },
    )
    assert response.status_code == 202
    job = response.json()
    assert job["look_id"] == look["id"]
    assert job["outfit_id"] == outfit["id"]
    assert job["reference_id"] == reference["id"]
    assert job["identity_adapter_id"] == "reference-metadata-adapter"
    assert job["identity_reference_ids"] == [reference["id"]]

    other_character = client.post("/api/v1/characters", json={"name": "Other context character", "description": ""}).json()
    invalid = client.post(
        "/api/v1/generations",
        json={
            "character_id": other_character["id"],
            "prompt": "Invalid context",
            "look_id": look["id"],
        },
    )
    assert invalid.status_code == 422
    assert invalid.json()["error"]["code"] == "LOOK_NOT_FOUND"
def test_pending_uploaded_reference_is_immediately_usable(client: TestClient) -> None:
    character = create_character(client)
    reference = client.post(
        f"/api/v1/characters/{character['id']}/references",
        json={
            "label": "Uploaded identity",
            "thumbnail_data": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=",
        },
    ).json()
    assert reference["approved"] is False
    response = client.post(
        "/api/v1/generations",
        json={
            "character_id": character["id"],
            "prompt": "Use this uploaded reference",
            "reference_id": reference["id"],
        },
    )
    assert response.status_code == 202
    job = response.json()
    assert job["identity_reference_ids"] == [reference["id"]]
    assert reference["thumbnail_path"]
def test_identity_context_manifest_contract(client: TestClient) -> None:
    from pathlib import Path
    import json

    character = create_character(client)
    reference = client.post(
        f"/api/v1/characters/{character['id']}/references",
        json={"source_path": "identity.png", "label": "Approved identity"},
    ).json()
    approved = client.post(
        f"/api/v1/characters/{character['id']}/references/{reference['id']}/canonical"
    )
    assert approved.status_code == 200

    response = client.post(
        "/api/v1/generations",
        json={
            "character_id": character["id"],
            "prompt": "Identity-bound portrait",
            "reference_id": reference["id"],
            "identity_strength": "strong",
            "seed": 987,
        },
    )
    assert response.status_code == 202
    job = response.json()
    deadline = monotonic() + 3
    while job["status"] != "complete" and monotonic() < deadline:
        sleep(0.05)
        job = client.get(f"/api/v1/jobs/{job['id']}").json()

    assert job["status"] == "complete"
    assert job["identity_adapter_id"] == "reference-metadata-adapter"
    assert job["identity_revision_id"]
    manifest = json.loads(Path(job["asset"]["manifest_path"]).read_text(encoding="utf-8"))
    assert manifest["identity"]["adapter_id"] == "reference-metadata-adapter"
    assert manifest["identity"]["character_id"] == character["id"]
    assert manifest["identity"]["reference_ids"] == [reference["id"]]
    assert manifest["identity"]["strength"] == "strong"
    assert manifest["identity"]["revision_id"] == job["identity_revision_id"]

def test_generation_advanced_controls_contract(client: TestClient) -> None:
    character = create_character(client)
    response = client.post(
        "/api/v1/generations",
        json={
            "character_id": character["id"],
            "prompt": "Advanced controls portrait",
            "identity_strength": "strong",
            "aspect_ratio": "16:9",
            "quality_profile": "high",
            "seed": 42,
        },
    )
    assert response.status_code == 202
    job = response.json()
    assert job["identity_strength"] == "strong"
    assert job["aspect_ratio"] == "16:9"
    assert job["quality_profile"] == "high"

    persisted = client.get(f"/api/v1/jobs/{job['id']}")
    assert persisted.status_code == 200
    assert persisted.json()["aspect_ratio"] == "16:9"
def test_hardware_detection_contract(client) -> None:
    response = client.get("/api/v1/runtime/hardware")

    assert response.status_code == 200
    payload = response.json()
    assert isinstance(payload["platform"], str)
    assert isinstance(payload["python_version"], str)
    assert isinstance(payload["cpu_count"], int)
    assert isinstance(payload["gpu_available"], bool)
    assert isinstance(payload["gpus"], list)
    assert payload["recommended_execution"] in {"cpu", "cuda", "unknown"}
    assert "cuda_available" in payload
    assert "nvidia_smi_available" in payload
    assert "detected_at" in payload
def test_runtime_registry_contract(client) -> None:
    response = client.get("/api/v1/runtime/registry")

    assert response.status_code == 200
    payload = response.json()
    assert payload["default_runtime_id"] == "mock-runtime"
    assert payload["hardware"]["recommended_execution"] in {"cpu", "cuda", "unknown"}

    runtimes = {entry["manifest"]["id"]: entry for entry in payload["runtimes"]}
    assert runtimes["mock-runtime"]["status"] == "available"
    assert runtimes["mock-runtime"]["manifest"]["provider_id"] == "mock"
    assert runtimes["torch-cuda"]["manifest"]["requires_torch_cuda"] is True
    assert runtimes["torch-cuda"]["status"] in {"available", "unavailable", "not_configured"}
def test_worker_lifecycle_contract(client) -> None:
    initial = client.get("/api/v1/runtime/worker")
    assert initial.status_code == 200
    assert initial.json()["state"] == "offline"

    started = client.post(
        "/api/v1/runtime/worker/start",
        json={"runtime_id": "mock-runtime"},
    )
    assert started.status_code == 200
    assert started.json()["state"] in {"starting", "ready"}

    deadline = monotonic() + 3
    status = client.get("/api/v1/runtime/worker").json()
    while status["state"] == "starting" and monotonic() < deadline:
        sleep(0.05)
        status = client.get("/api/v1/runtime/worker").json()
    assert status["state"] == "ready"
    assert status["runtime_id"] == "mock-runtime"
    assert status["last_heartbeat"] is not None

    restarted = client.post("/api/v1/runtime/worker/restart")
    assert restarted.status_code == 200
    assert restarted.json()["state"] in {"starting", "ready"}

    stopped = client.post("/api/v1/runtime/worker/stop")
    assert stopped.status_code == 200
    assert stopped.json()["state"] == "offline"
def test_model_registry_contract(client) -> None:
    response = client.get("/api/v1/models")

    assert response.status_code == 200
    payload = response.json()
    assert payload["default_model_id"] == "mock-portrait-v1"

    models = {entry["manifest"]["id"]: entry for entry in payload["models"]}
    assert models["mock-portrait-v1"]["status"] == "available"
    assert models["mock-portrait-v1"]["manifest"]["runtime_id"] == "mock-runtime"
    assert models["mock-portrait-v1"]["manifest"]["adapter_id"] == "mock-adapter"
    assert payload["adapter_registry"]["default_adapter_id"] == "mock-adapter"
    assert models["native-image-placeholder"]["manifest"]["artifact_kind"] == "directory"
    assert models["native-image-placeholder"]["status"] in {"available", "unavailable", "not_configured"}
    assert models["native-image-placeholder"]["manifest"]["download_repo_id"] == "stabilityai/stable-diffusion-xl-base-1.0"
    assert models["z-image-turbo"]["manifest"]["download_repo_id"] == "Tongyi-MAI/Z-Image-Turbo"
    assert models["flux-schnell"]["manifest"]["name"] == "FLUX.1 schnell"
    assert models["flux-schnell"]["manifest"]["download_repo_id"] == "black-forest-labs/FLUX.1-schnell"
    assert models["flux-kontext"]["manifest"]["pipeline_family"] == "flux_kontext"
    assert models["flux-kontext"]["manifest"]["download_repo_id"] == "black-forest-labs/FLUX.1-Kontext-dev"
    assert "image_edit" in models["flux-kontext"]["manifest"]["supported_tasks"]
    assert models["flux-kontext"]["status"] == "not_configured"
    assert models["flux-schnell-gguf-q4-k-s"]["manifest"]["model_format"] == "gguf"
    assert models["flux-schnell-gguf-q4-k-s"]["manifest"]["quantization"] == "Q4_K_S · balanced"
    assert models["flux-schnell-gguf-q4-k-s"]["manifest"]["download_filename"] == "flux1-schnell-Q4_K_S.gguf"
    assert models["flux-schnell-gguf-q4-k-s"]["manifest"]["base_model_id"] == "flux-schnell"
    assert models["flux-schnell-gguf-q4-k-s"]["status"] == "not_configured"

def test_model_download_status_contract(client) -> None:
    response = client.get("/api/v1/models/z-image-turbo/download")

    assert response.status_code == 200
    assert response.json()["state"] == "idle"
    assert response.json()["repo_id"] == "Tongyi-MAI/Z-Image-Turbo"

def test_model_lora_catalog_contract(client) -> None:
    response = client.get("/api/v1/models/native-image-placeholder/loras")

    assert response.status_code == 200
    payload = response.json()
    assert payload["supported"] is True
    assert payload["model_id"] == "native-image-placeholder"
    assert payload["files"] == []
    folder = Path(payload["folder_path"])
    (folder / "portrait.safetensors").write_bytes(b"test lora")
    (folder / "notes.txt").write_text("ignored", encoding="utf-8")

    refreshed = client.get("/api/v1/models/native-image-placeholder/loras")
    assert refreshed.status_code == 200
    assert [item["name"] for item in refreshed.json()["files"]] == ["portrait.safetensors"]


def test_model_adapter_registry_contract(client) -> None:
    response = client.get("/api/v1/models/adapters")

    assert response.status_code == 200
    payload = response.json()
    assert payload["default_adapter_id"] == "mock-adapter"
    adapters = {entry["manifest"]["id"]: entry for entry in payload["adapters"]}
    assert adapters["mock-adapter"]["status"] == "available"
    assert adapters["torch-diffusion-adapter"]["status"] in {"available", "unavailable", "not_configured"}
    assert "runtime_registry" in payload
def test_identity_adapter_registry_contract(client, monkeypatch) -> None:
    monkeypatch.delenv("CHARACTER_STUDIO_NATIVE_IDENTITY_ADAPTER_PATH", raising=False)
    response = client.get("/api/v1/identity/adapters")

    assert response.status_code == 200
    payload = response.json()
    assert payload["default_adapter_id"] == "reference-metadata-adapter"
    adapters = {entry["manifest"]["id"]: entry for entry in payload["adapters"]}
    assert adapters["reference-metadata-adapter"]["status"] == "available"
    assert adapters["reference-metadata-adapter"]["manifest"]["requires_approved_references"] is False
    assert adapters["native-identity-placeholder"]["status"] in {"available", "unavailable", "not_configured"}
    assert (
        "Native identity weights" in adapters["native-identity-placeholder"]["message"]
        or "PyTorch is not installed" in adapters["native-identity-placeholder"]["message"]
    )
def test_capability_resolution_contract(client) -> None:
    response = client.get("/api/v1/runtime/capabilities")

    assert response.status_code == 200
    payload = response.json()
    assert payload["capable"] is True
    assert payload["model_id"] == "mock-portrait-v1"
    assert payload["runtime_id"] == "mock-runtime"
    assert payload["model_adapter_id"] == "mock-adapter"
    assert payload["execution_mode"] == "cpu"
    assert payload["reasons"] == []
    assert payload["memory_preflight"]["passed"] is True
    assert payload["memory_preflight"]["execution_mode"] == "cpu"

    preflight = client.get("/api/v1/runtime/preflight")
    assert preflight.status_code == 200
    assert preflight.json()["memory_preflight"]["passed"] is True

    native = client.post(
        "/api/v1/runtime/capabilities/resolve",
        json={"model_id": "native-image-placeholder", "execution_mode": "cuda"},
    )
    assert native.status_code == 200
    native_payload = native.json()
    assert native_payload["capable"] is False
    assert native_payload["reasons"]
    assert native_payload["memory_preflight"]["passed"] is False

    identity = client.post(
        "/api/v1/runtime/capabilities/resolve",
        json={"require_identity": True},
    )
    assert identity.status_code == 200
    identity_payload = identity.json()
    assert identity_payload["capable"] is True
    assert identity_payload["identity_adapter_id"] == "reference-metadata-adapter"

def test_model_load_unload_lifecycle_contract(client) -> None:
    not_ready = client.post(
        "/api/v1/runtime/model/load",
        json={"model_id": "mock-portrait-v1", "execution_mode": "auto"},
    )
    assert not_ready.status_code == 409
    assert not_ready.json()["error"]["code"] == "WORKER_NOT_READY"

    start = client.post(
        "/api/v1/runtime/worker/start",
        json={"runtime_id": "mock-runtime"},
    )
    assert start.status_code == 200

    deadline = monotonic() + 3
    worker = client.get("/api/v1/runtime/worker").json()
    while worker["state"] == "starting" and monotonic() < deadline:
        sleep(0.05)
        worker = client.get("/api/v1/runtime/worker").json()
    assert worker["state"] == "ready"
    assert worker["model"]["state"] == "unloaded"

    loaded = client.post(
        "/api/v1/runtime/model/load",
        json={"model_id": "mock-portrait-v1", "execution_mode": "auto"},
    )
    assert loaded.status_code == 200
    loaded_payload = loaded.json()
    assert loaded_payload["state"] == "loaded"
    assert loaded_payload["model_id"] == "mock-portrait-v1"
    assert loaded_payload["adapter_id"] == "mock-adapter"
    assert loaded_payload["execution_mode"] == "cpu"

    current = client.get("/api/v1/runtime/model")
    assert current.status_code == 200
    assert current.json()["state"] == "loaded"

    unloaded = client.post("/api/v1/runtime/model/unload")
    assert unloaded.status_code == 200
    assert unloaded.json()["state"] == "unloaded"
    assert unloaded.json()["model_id"] is None

    stopped = client.post("/api/v1/runtime/worker/stop")
    assert stopped.status_code == 200
    assert stopped.json()["model"]["state"] == "unloaded"


def test_model_load_preflight_blocks_unavailable_native_path(client) -> None:
    response = client.post(
        "/api/v1/runtime/model/load",
        json={"model_id": "native-image-placeholder", "execution_mode": "cuda"},
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "MODEL_PREFLIGHT_FAILED"


def test_model_artifact_import_and_verify_contract(client) -> None:
    initial = client.get("/api/v1/models/native-image-placeholder/artifact")
    assert initial.status_code == 404
    assert initial.json()["error"]["code"] == "ARTIFACT_NOT_IMPORTED"

    source = client.app.state.service.data_root.parent / "native-model-placeholder.safetensors"
    source.write_bytes(b"character-studio-test-artifact-v1")
    imported = client.post(
        "/api/v1/models/native-image-placeholder/artifact/import",
        json={"source_path": str(source)},
    )
    assert imported.status_code == 200
    imported_payload = imported.json()
    assert imported_payload["status"] == "imported"
    assert imported_payload["file_count"] == 1
    assert len(imported_payload["sha256"]) == 64
    assert imported_payload["managed_path"].startswith("models/native-image-placeholder/")

    unverified_registry = client.get("/api/v1/models").json()
    native_unverified = next(
        entry for entry in unverified_registry["models"]
        if entry["manifest"]["id"] == "native-image-placeholder"
    )
    assert native_unverified["manifest"]["artifact_path"] is None

    verified = client.post("/api/v1/models/native-image-placeholder/artifact/verify")
    assert verified.status_code == 200
    verified_payload = verified.json()
    assert verified_payload["status"] == "verified"
    assert verified_payload["verified_at"] is not None

    current = client.get("/api/v1/models/native-image-placeholder/artifact")
    assert current.status_code == 200
    assert current.json()["sha256"] == imported_payload["sha256"]

    verified_registry = client.get("/api/v1/models").json()
    native_verified = next(
        entry for entry in verified_registry["models"]
        if entry["manifest"]["id"] == "native-image-placeholder"
    )
    assert native_verified["manifest"]["artifact_path"] == imported_payload["managed_path"]

    mismatch = client.post(
        "/api/v1/models/native-image-placeholder/artifact/import",
        json={
            "source_path": str(source),
            "expected_sha256": "0" * 64,
        },
    )
    assert mismatch.status_code == 409
    assert mismatch.json()["error"]["code"] == "ARTIFACT_HASH_MISMATCH"


def test_model_override_contract(client: TestClient) -> None:
    character = create_character(client)
    selected = client.post(
        "/api/v1/generations",
        json={
            "character_id": character["id"],
            "model_id": "mock-portrait-v1",
            "prompt": "Explicit mock model selection",
            "seed": 9090,
        },
    )
    assert selected.status_code == 202
    job = selected.json()
    assert job["model_id"] == "mock-portrait-v1"
    persisted = client.app.state.service.jobs.get(job["id"])
    assert persisted is not None
    assert persisted.request.model_id == "mock-portrait-v1"

    blocked = client.post(
        "/api/v1/generations",
        json={
            "character_id": character["id"],
            "model_id": "native-image-placeholder",
            "prompt": "Unavailable native selection",
        },
    )
    assert blocked.status_code == 409
    assert blocked.json()["error"]["code"] == "MODEL_OVERRIDE_UNAVAILABLE"


def test_storage_audit_reports_orphans_without_deleting_them(client: TestClient) -> None:
    service = client.app.state.service
    data_root = service.data_root
    orphan = data_root / "references" / "orphan.png"
    orphan.parent.mkdir(parents=True, exist_ok=True)
    orphan.write_bytes(b"orphan")

    response = client.get("/api/v1/storage/audit")

    assert response.status_code == 200
    payload = response.json()
    assert payload["healthy"] is False
    assert str(orphan.resolve()) in payload["orphan_files"]
    assert orphan.is_file()


def test_jobs_and_library_pagination_is_applied(client: TestClient) -> None:
    character = create_character(client)

    for index in range(3):
        job = client.post(
            "/api/v1/generations",
            json={
                "character_id": character["id"],
                "prompt": f"Pagination portrait {index}",
                "seed": 100 + index,
            },
        ).json()
        deadline = monotonic() + 3
        while job["status"] != "complete" and monotonic() < deadline:
            sleep(0.05)
            job = client.get(f"/api/v1/jobs/{job['id']}").json()
        assert job["status"] == "complete"

    all_jobs = client.get("/api/v1/jobs?limit=100&offset=0").json()
    jobs_page = client.get("/api/v1/jobs?limit=1&offset=1")
    assert jobs_page.status_code == 200
    assert jobs_page.json() == all_jobs[1:2]

    all_library = client.get("/api/v1/library?limit=100&offset=0").json()
    library_page = client.get("/api/v1/library?limit=1&offset=2")
    assert library_page.status_code == 200
    assert library_page.json() == all_library[2:3]

    assert client.get("/api/v1/jobs?limit=0").status_code == 422
    assert client.get("/api/v1/jobs?limit=501").status_code == 422
    assert client.get("/api/v1/library?offset=-1").status_code == 422


def test_reference_upload_rejects_declared_type_mismatch(client: TestClient) -> None:
    character = create_character(client)
    disguised_text = base64.b64encode(b"this is not an image").decode("ascii")

    response = client.post(
        f"/api/v1/characters/{character['id']}/references",
        json={
            "label": "Disguised text",
            "thumbnail_data": f"data:image/png;base64,{disguised_text}",
        },
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INVALID_THUMBNAIL"


def test_reference_upload_enforces_configured_byte_limit(client: TestClient, monkeypatch) -> None:
    character = create_character(client)
    monkeypatch.setenv("CHARACTER_STUDIO_MAX_REFERENCE_IMAGE_BYTES", "16")
    oversized_png = base64.b64encode(b"\x89PNG\r\n\x1a\n" + (b"x" * 9)).decode("ascii")

    response = client.post(
        f"/api/v1/characters/{character['id']}/references",
        json={
            "label": "Oversized image",
            "thumbnail_data": f"data:image/png;base64,{oversized_png}",
        },
    )

    assert response.status_code == 413
    assert response.json()["error"]["code"] == "REFERENCE_IMAGE_TOO_LARGE"
