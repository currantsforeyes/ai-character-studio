# Character Studio — Executable Implementation Task Breakdown

This document converts `CHARACTER_STUDIO_CODEX_MASTER_DESIGN_BRIEF.md` into a
build sequence Codex can execute and verify. The master brief remains the
product and architecture authority; this document is the delivery plan.

## Executable baseline and remaining Phase 0 work

The repository now contains the initial Phase 0 backend foundation:

- backend dependency manifest at `apps/backend/requirements.txt`;
- FastAPI application with health, character, reference and generation routes;
- SQLAlchemy-backed repository interfaces for characters, references and jobs;
- SQLite database under `.character-studio-data/` with Alembic migrations;
- deterministic mock provider with SVG preview and JSON manifest output;
- job event broker and WebSocket job stream;
- local-only backend launcher and smoke test.

The remaining Phase 0 work will establish the following mock foundation:

- FastAPI backend at `apps/backend/character_studio_backend`;
The remaining Phase 0 work will establish the following mock foundation:
- character create/list endpoints;
- reference create/list endpoints;
- generation submission and job state machine;
- WebSocket job events;
- deterministic mock provider that writes an SVG preview and JSON manifest;
- initial React/Vite desktop shell at `apps/desktop`;
- PowerShell run and smoke-test scripts.

The planned mock provider is intentional. It will let the product loop be
built and tested before downloading a large model or tying the UI to CUDA behaviour.
The mock Create workflow is now implemented, including character selection/creation,
upload-first reference capture, mock job progress and generated preview display. The approval
flow is implemented; the Tauri wrapper and Git repository are not yet implemented.

## Definition of done for the first vertical slice

```text
Launch local backend
  -> open desktop shell
  -> create a character
  -> add an identity reference
  -> choose Character Portrait
  -> submit a prompt
  -> see a queued job
  -> receive progress events
  -> display the generated preview
  -> persist a generation manifest
  -> approve or reject the result
```

The backend service portion of this vertical slice is implemented. The next tasks establish the
foundation first, followed by persistence, UI submission, asset review and
approval.

## Milestone 0 — Foundation implementation

### M0.1 Project command surface

- [x] Add backend dependency manifest.
- [x] Add `scripts/run-backend.ps1`.
- [x] Add `scripts/smoke-test.ps1`.
- [x] Add root-level setup script that creates the virtual environment.
- [x] Add `.gitignore` for `.venv`, `.character-studio-data`, `node_modules` and build output.

Acceptance: a new checkout can be prepared with one documented PowerShell
sequence and the smoke test returns a completed job.

### M0.2 Backend contract boundary

- [x] Define Pydantic request/response models.
- [x] Keep the mock provider behind a provider boundary.
- [x] Keep worker events separate from HTTP route logic.
- [x] Implement backend storage behind repository interfaces.
- [x] Add structured error codes and a consistent error response.
- [x] Add API contract tests.

Acceptance: route handlers do not contain model-specific logic and a provider
can be replaced without changing the API contract.

### M0.3 Desktop shell

- [x] Create the React/Vite shell.
- [x] Add the initial navigation and visual language.
- [x] Display backend health state.
- [x] Add Tauri 2 wrapper and sidecar lifecycle management.
- [x] Replace hard-coded API URL with runtime configuration.
- [x] Add desktop startup/shutdown handling.

Acceptance: the desktop shell starts independently, reports backend state and
does not own GPU or model processes.

## Milestone 1 — Persistent character domain

### M1.1 Database foundation

- [x] Add SQLAlchemy 2 models.
- [x] Add Alembic configuration and initial migration.
- [x] Add SQLite database under application data, not repository source.
- [x] Add repository interfaces for characters, references and assets.
- [x] Add migration test against a clean database.

Acceptance: restarting the backend preserves characters and references.

### M1.2 Character workflow

- [x] Build Characters route and character cards.
- [x] Build New Character dialog.
- [x] Build character detail workspace.
- [x] Add reference import metadata and thumbnail handling.
- [x] Add canonical reference selection.
- [x] Add approval state: pending, approved, rejected.

Acceptance: a user can create a character, add a reference, select the
canonical reference and see the state after restarting the app.

### M1.3 Revisions, Looks and Outfits

- [x] Add explicit character revision entity.
- [x] Add revision creation when canonical references change.
- [x] Add restore revision operation.
- [x] Add Look entity and character-owned Look browser.
- [x] Add Outfit entity and reusable Outfit picker.
- [x] Add outfit reference image upload, automatic thumbnail storage and generation-job source mapping.

Acceptance: identity changes are versioned and do not destructively rewrite the
active character history.

## Milestone 2 — Templates and presets

### M2.1 Resource catalog

- [x] Add typed template manifest schema.
- [x] Add typed preset manifest schema.
- [x] Add built-in seed data for portrait, scene, full-body, expression set and character sheet.
- [x] Add template example/thumbnail asset convention.
- [x] Add category, tags, favourites and recently-used fields.

Acceptance: the UI can render a catalog from manifests rather than hard-coded
button labels.

### M2.2 Preset stacking

- [x] Add preset categories and conflict groups.
- [x] Enforce one active camera preset.
- [x] Enforce one primary composition preset.
- [x] Allow compatible lighting/style presets to stack.
- [x] Replace conflicting presets deterministically.
- [x] Show active selections as editable chips.

Acceptance: selecting a conflicting preset replaces the earlier one and the
resolved request is inspectable before generation.

### M2.3 Custom templates and collections

- [x] Save a successful request as a user template.
- [x] Choose whether the template is global or character-specific.
- [x] Save selected creative settings without leaking unsupported model details.
- [x] Add Collections for recurring projects and eras.

Acceptance: a saved template can be reopened, edited and reused after restart.

## Milestone 3 — Generation UX and mock completion

### M3.1 Create workspace

- [x] Add character picker.
- [x] Add prompt composer.
- [x] Add template browser and template detail drawer.
- [x] Add Look, Outfit and reference pickers.
- [x] Add identity strength, aspect ratio and quality profile controls.
- [x] Keep technical controls collapsed under Advanced.

Acceptance: the normal generation request can be assembled without exposing
checkpoint names, node terminology or Python environment details.

### M3.2 Queue and event handling

- [x] Add Jobs route.
- [x] Add live progress subscription over WebSocket.
- [x] Add retry and cancellation UI.
- [x] Reconcile jobs on app startup.
- [x] Show recoverable interrupted jobs instead of silently rerunning them.

Acceptance: a user can submit, monitor, cancel and retry a mock job.

### M3.3 Library and approval

- [x] Add asset library grid.
- [x] Add generation inspector with prompt, template, presets and seed.
- [x] Add keep/reject actions.
- [x] Add promote-to-reference action.
- [x] Require explicit confirmation before changing canonical identity.

Acceptance: a completed mock asset appears in the library and its manifest can
be inspected and promoted through an explicit approval flow.

## Milestone 4 — Native runtime foundation

- [x] Add hardware and CUDA detection service.
- [x] Add runtime manifest schema and runtime registry.
- [x] Add isolated worker process separate from FastAPI.
- [x] Add worker states: offline, starting, ready, busy, restarting, failed and stopping.
- [x] Add worker heartbeat and restart command.
- [x] Add model manifest schema.
- [x] Add model adapter protocol.
- [x] Add identity adapter protocol.
- [x] Add deterministic capability resolver.
- [x] Add GPU memory manager and preflight checks.

Acceptance: the backend remains responsive while the worker starts, fails or
restarts; no request handler performs GPU inference. Capability resolution
exposes read-only GPU memory preflight with a fixed safety reserve and the
dedicated /api/v1/runtime/preflight endpoint.

## Milestone 5 — First real model path

Choose the first supported model family only after current hardware and runtime
compatibility are measured. Do not hard-code the rest of the application to
that model family.

- [x] Add model manifest for the selected SDXL Diffusers directory path.
- [x] Add dependency-aware PyTorch/Diffusers adapter boundary.
- [x] Add provider-neutral local install/import/verify workflow with managed storage and SHA-256 manifests.
- [x] Add external-directory reference workflow so large multi-format downloads are not duplicated.
- [x] Add worker-owned model load/unload lifecycle for mock and native paths.
- [x] Add text-to-image generation through the existing generation job provider.
- [x] Add seed, size and PNG/manifest output capture.
- [x] Add reproducibility test with same-seed PNG hash and seed/size/steps assertions.
- [x] Add OOM and worker-failure recovery with CUDA cache cleanup and model reload.

Acceptance: the verified local SDXL model can produce a real PNG asset through
the same generation job flow used by the mock provider. The live bounded smoke test
passed twice with identical SHA-256 output for fp16, 768x768, 20 steps and seed 12345; native failure recovery is covered by automated tests.
## Milestone 6 — First identity path

- [x] Select the reference metadata adapter as the first supported identity technique for the mock runtime.
- [x] Bind the adapter through the provider-neutral identity conditioning interface.
- [x] Include character revision and selected reference IDs in every identity-bound generation manifest.
- [x] Map balanced and strong identity-strength controls into the conditioning manifest.
- [x] Reuse the Library review workflow for comparison and explicit keep/reject decisions.
- [x] Keep promotion human-controlled with explicit canonical confirmation.
- [x] Detect native identity adapter artifact readiness without loading or binding weights.
- [x] Add native IP-Adapter worker binding with automatic adapter discovery and selected-reference validation.
- [x] Install and bind a native visual identity adapter for the SDXL runtime.
- [x] Verify the first live native identity-preserving generation with an uploaded reference and confirm reference-conditioned PNG completion.
- [ ] Review likeness quality and tune the default identity strength and prompt guidance.

Acceptance: the mock runtime can generate a new portrait using the active selected reference, persist the character revision and reference IDs in the manifest, and route the result through human review. Native SDXL identity conditioning is installed, auto-discovered and wired to selected local images. The first live likeness-quality review remains open.

## Milestone 7 — Model Manager and Advanced controls

- [x] Installed, Available, Imported and Shared model views.
- [x] Runtime compatibility reporting.
- [x] Verify and external-directory reference.
- [x] Repair, disable and uninstall lifecycle actions with explicit confirmation for disable/uninstall.
- [x] Advanced model override selection with capability preflight and persisted job context.
- [x] Seed, steps, supported sampler/scheduler and dimensions.
- [x] LoRA attachment where the adapter supports it.
- [x] Reset-to-Auto behaviour, including native scheduler restoration.

Acceptance: a normal user can stay in Auto mode while an advanced user can
inspect and intentionally override applicable technical settings.

## Milestone 8 — Production hardening

Status: Complete.

- [x] Persist all user-authored domains in SQLite; retain only transient worker, task and event state in memory.
- [x] Add structured JSON logs for app, backend and worker.
- [x] Add crash recovery and stale-job reconciliation.
- [x] Add a read-only storage audit and orphan detection; deletion remains explicit and opt-in.
- [x] Add local-only binding and session token.
- [x] Add installer and first-run setup.
- [x] Add keyboard and accessibility pass.
- [x] Add performance checks for large libraries.
- [x] Add documentation for model licenses and storage locations.

Acceptance: the app can be installed, restarted, repaired and upgraded without
silently losing data or modifying a working runtime.

## Phase 10 — Character production recipes

Status: Complete.

- [x] Add a provider-neutral production-recipe manifest and catalog response.
- [x] Add Full Body defaults for 3:4 framing, high quality and composition_full_body.
- [x] Add Character Scene defaults for 16:9 framing, high quality and wide cinematic direction.
- [x] Add Expression Set defaults for 4:3 framing, high quality and identity-focused framing.
- [x] Add Character Sheet defaults for 4:3 framing, high quality and natural reference-sheet direction.
- [x] Add Image Variation defaults for 1:1 framing, high quality and reference-preserving variation direction.
- [x] Persist recipe template mappings, prompt directions and job context.
- [x] Verify the live catalog, native backend health and all recipe job contracts.

Acceptance: the Create workflow exposes a beginner-friendly recipe selector while
each recipe carries explicit defaults, prompt direction and persisted job context.

## Phase 11 — Polish and visual QA

Status: In progress.

- [x] Complete the first Create workflow layout pass for desktop and narrow widths; final screenshot QA remains.
- [x] Add reusable SVG preview assets and visible template thumbnails to the template browser.
- [x] Review recipe and template selector labels, descriptions and empty states.
- [x] Simplify recipe/template controls so recipe-linked templates are read-only while manual templates remain available without a recipe.
- [x] Run the accessibility and keyboard pass across Home, Characters, Create and Library.
## Phase 12 ? Self-contained Windows distribution

Status: In progress.

- [x] Add installed-runtime-aware data, resource and model-cache path resolution.
- [x] Add one frozen runtime command surface with separate backend and worker process modes.
- [x] Replace frozen worker startup's dependency on `python -m` and `PYTHONPATH`.
- [x] Apply Alembic migrations programmatically from bundled resources.
- [x] Add a PyInstaller onedir specification for the native runtime dependencies.
- [x] Add a repeatable Windows runtime build script and packaging regression tests.
- [x] Produce and smoke-test the frozen runtime from a Python 3.12 native build environment.
  - The optimized onedir runtime launches without source paths, applies all 16 migrations,
    serves the health/session endpoints, starts the isolated worker and completes native CUDA
    generation. The packaged runtime is 4.26 GiB across 7,799 files.
- [x] Embed the frozen runtime as a managed Tauri resource.
  - [x] Add Tauri resource staging, release runtime resolution, health-gated startup, logs and process-tree shutdown.
  - [x] Compile and smoke-test the integrated desktop artifact with Rust, MSVC and the Windows SDK.
- [x] Enable the per-user MSI bundle with an offline WebView2 installation mode and split cabinets.
- [x] Verify local install, installed-app launch, backend health, graceful shutdown and uninstall cleanup.
- [ ] Verify upgrade, cancellation and native generation in a clean offline Windows VM.

Acceptance: an installed build starts, migrates its database and launches isolated
generation work without Python, Node.js, Rust, Git, a CUDA toolkit, a virtual
environment or the source checkout on the destination machine. A compatible GPU
driver remains the only external prerequisite for NVIDIA acceleration.

## Contract priorities

These boundaries must be implemented before native inference:

1. `GenerationRequest` and `GenerationJob` are provider-neutral.
2. Templates describe the creative output, not the model implementation.
3. Presets describe creative treatment and resolve conflict groups.
4. Recipes describe technical execution requirements.
5. Model adapters own model-specific code.
6. Identity adapters own identity-specific code.
7. Every completed generation writes a manifest.
8. Canonical identity is changed only through explicit approval.

## Remaining first implementation tasks for Codex

Phase 10 is complete. The next coding turn should begin Phase 11 polish and
visual QA, starting with the Create workflow at desktop and narrow widths.

## Milestone 9 — Quantized GGUF model choices

- [x] Add GGUF model metadata, quantization labels and single-file artifact handling.
- [x] Add selectable FLUX.1 schnell GGUF tiers from Q2_K through Q8_0 with VRAM guidance.
- [x] Add one-click per-file Hugging Face downloads and local GGUF import/verification.
- [x] Add Diffusers GGUF model-class loading with the verified FLUX base pipeline requirement.
- [x] Surface GGUF format, quantization and readiness state in Models and Create.

Acceptance: users can choose a quantized GGUF tier, download or import the single checkpoint, see why the base pipeline is required, and load the selected path only when all local artifacts and VRAM requirements are satisfied.

## Milestone 10 — FLUX.1 Kontext image editing

- [x] Add the official FLUX.1 Kontext Dev model manifest and download source.
- [x] Add dedicated FluxKontextPipeline loading with bfloat16 and local-only artifact handling.
- [x] Pass selected character and outfit reference images into Kontext generation.
- [x] Explain Kontext capability and image-reference behavior in Models and Create.

Acceptance: a verified local FLUX.1 Kontext pipeline can receive a selected reference image through the existing Create generation flow and save the resulting PNG asset.
