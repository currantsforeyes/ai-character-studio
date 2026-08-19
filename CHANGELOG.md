# Changelog

All notable changes to Character Studio will be documented here.

## [Unreleased]

### Added

- Added a self-contained per-user Windows MSI distribution with the frozen native runtime, offline WebView2 bootstrapper and split cabinets that remain below Windows Installer's 2 GiB media limit.
- Added MSI media-table validation and verified silent install, installed-app backend startup, graceful shutdown and complete uninstall cleanup without administrator privileges.
- Reduced the packaged native runtime from 7.33 GiB/17,243 files to 4.26 GiB/7,799 files by removing duplicate Torch DLL aliases and the unused multi-GPU cuSolverMg library.

- Added FLUX.1 Kontext Dev as a dedicated reference-guided image-editing model with local Diffusers loading, one-click download metadata, and selected character/outfit image conditioning.

- Added GGUF support for selectable FLUX.1 schnell Q2_K, Q3_K_S, Q4_K_S, Q5_K_S and Q8_0 tiers. Models downloads fetch one selected `.gguf` checkpoint, and the native worker loads it through the Diffusers GGUF model-class path with the verified FLUX base pipeline.

### Fixed

- Added FLUX.1 schnell as a native Diffusers model option with an automated download source and Flux-specific bfloat16/step handling.

- Removed the internal mock preview model from the Create generation-model selector.
- Simplified model acquisition to a one-click Models page download action that starts the next downloadable Hugging Face model automatically, with per-model buttons for additional choices.

- Fixed packaged Tauri desktop startup showing “Failed to fetch” by allowing the Tauri localhost origins in the backend CORS defaults.


- Fixed native SDXL IP-Adapter compatibility by using the matching ViT-H image encoder, correcting the sibling-folder traversal, avoiding incompatible attention slicing, and placing the encoder on CUDA after offload initialization.

- Fixed native SDXL identity conditioning so the installed IP-Adapter is auto-detected from `model-cache\ip-adapter-plus-sdxl`, selected references are passed to the worker, and approval state is no longer a prerequisite for generation. Native conditioning now uses the accessible stored image copy when the original source path is unavailable.

- Removed the hard 6 MB reference-image limit from Characters, Create and backend storage. Image-type validation remains in place.

- Fixed generated image previews for native PNG output by returning the preview file's actual MIME type instead of always labelling every result as SVG.

- Fixed native prompt-only generation failing in Diffusers by avoiding LoRA cleanup unless a LoRA adapter was actually loaded; added PEFT to the native runtime dependencies.

- Fixed character thumbnail resolution for older references by falling back to an accessible stored source image when a managed thumbnail is missing.

- Removed mock model, runtime and adapter entries from the Models page; native status labels no longer expose mock identifiers.

- Fixed the Tauri desktop shell to prefer `.venv-native` for the backend when available, so installed native models are selectable; it falls back to `.venv` for CPU/mock-only setups.

- Fixed the Vite watcher to ignore `src-tauri/target`, preventing Windows EBUSY lock errors during Rust compilation.

- Fixed the native Tauri launcher commands so development and release builds run from `apps/desktop` instead of looking for `apps/package.json`.

### Added


- Generation now uses a random persisted seed whenever the seed field is left on Auto, so repeated generations produce different results while the exact seed remains visible for reuse.

- Added automatic per-model LoRA discovery under model-cache\\loras\\<model-id>. Create now lists compatible .safetensors and .bin files in a dropdown, creates missing folders automatically and validates that the selected file belongs to the selected model.

- Wired the Create Generate button to the verified native SDXL path: it selects the available native model, starts the CUDA worker, loads the model when needed, and then submits the image job. The deterministic mock remains available as an explicit advanced override.

- Added the Z-Image Turbo model manifest and exposed all registered models through the main Create generation-model dropdown. Z-Image Turbo becomes selectable after its local Diffusers directory is referenced or imported in Models.

- Added one-click official model downloads from Models for SDXL Native Image and Z-Image Turbo. Downloads run in the backend, resume through the Hugging Face cache, register the completed Diffusers directory automatically and report progress or failure in the UI.

- Added outfit reference image uploads from Characters and Create, with automatic 6 MB-limited thumbnail storage, thumbnail previews, a dedicated outfit-reference endpoint and explicit job source mapping separate from identity references.

- Completed the Create accessibility pass with explicit progress semantics, live job updates, busy-state feedback and keyboard-linked disclosure panels.

- Simplified Create recipe/template controls: production recipes now show their linked template read-only, while manual template selection is available only when no recipe is selected.

- Added a native one-click launcher that runs the backend in the background and opens Character Studio in a Tauri desktop window without separate PowerShell windows.

- Improved Create selector labels and empty states with beginner-friendly guidance for characters, references, Looks, Outfits, recipes, templates and saved resources.

- Added reusable SVG template preview assets and visible thumbnail treatments for all seven catalog templates in the Create browser.

- Started Phase 11 polish with a Create workflow layout pass: clearer preset-card hierarchy, synchronized recipe/template selection, dynamic generation labels and live status accessibility.

- Added the Image Variation production recipe with 1:1/high defaults, reference-preserving prompt direction, template mapping and persisted job context.

- Added the Character Sheet production recipe with 4:3/high defaults, natural reference-sheet direction, view-layout prompt rewriting and persisted job context.

- Added the Expression Set production recipe with 4:3/high defaults, identity-focused framing, expression-set prompt rewriting and persisted job context.

- Added the Character Scene production recipe with 16:9/high defaults, wide-cinematic direction, scene prompt rewriting, template mapping and persisted job context.

- Added the first provider-neutral Character Production recipe, Full Body, with 3:4/high defaults, full-length prompt direction, persisted job context and Create inspector visibility.

- Added crash recovery for stale queued/active jobs, with explicit interrupted status and retry guidance.
- Added a local session token bootstrap endpoint, protected write actions, and authenticated job WebSocket streams.
- Added idempotent first-run setup and wired it into the one-click Windows launcher.
- Added keyboard focus visibility, reduced-motion support, and navigation semantics.
- Added bounded jobs/library queries, pagination parameters, and an updated-at database index for large libraries.
- Added model licence, attribution, storage-location and backup/removal documentation, plus a refreshed SDXL runtime hash report.

- Added native SDXL IP-Adapter Plus ViT-H layout detection, automatic launcher configuration, and worker loading for the downloaded `sdxl_models` and `image_encoder` package.

- Added structured JSON lifecycle events for the backend, generation jobs and isolated worker.

- Added Start-CharacterStudio.bat for one-click native backend and Vite desktop startup.


- Added `scripts/setup.ps1` for creating the Python 3.12+ virtual environment.
- Added optional backend dependency installation when
  `apps/backend/requirements.txt` is available.
- Added `-SkipBackendDependencies` for preparing the environment before the
  backend dependency manifest exists.
- Added a root `.gitignore` covering Python environments, frontend builds,
  Tauri output, local runtime data, logs and editor files.
- Added README setup instructions and an executable implementation checklist.
- Added the backend dependency manifest at `apps/backend/requirements.txt`.
- Added a minimal FastAPI health service at `/api/v1/health`.
- Added `scripts/run-backend.ps1`, bound to `127.0.0.1` by default.
- Added Pydantic contracts for characters, references, generation requests,
  jobs, assets and structured errors.
- Added SQLite-backed repository interfaces for the character, reference and job
  domains.
- Added a deterministic mock provider that writes SVG previews and JSON
  generation manifests.
- Added job progress events over WebSocket and a smoke test covering the
  character-to-generated-asset backend flow.
- Added development test dependencies and five automated API contract tests
  covering REST, structured errors, mock artifacts and WebSocket progress.
- Added SQLAlchemy models and repository implementations for characters,
  references, generation jobs and generated assets.
- Added Alembic configuration and the initial SQLite schema migration.
- Added clean-database migration coverage and restart-persistence verification.
- Added the initial React/Vite desktop shell with navigation, visual language
  and backend health polling.
- Added runtime backend configuration through `VITE_BACKEND_URL`.
- Added explicit local-development CORS support for the Vite origin.
- Added the Create workspace with character selection/creation, optional reference
  upload-first reference capture, prompt composition, portrait template and seed controls.
- Added live mock job progress handling over WebSocket and generated SVG preview display.
- Added a backend preview endpoint for completed generated assets.

- Added the Jobs workspace with persisted queue listing, live WebSocket updates and generated preview thumbnails.
- Added cancel and retry controls for active and recoverable jobs.
- Added backend startup reconciliation that marks abandoned active jobs as interrupted with retry guidance.

- Added the Library grid and generation inspector for completed assets.
- Added durable keep/reject review state with explicit canonical identity confirmation.
- Added promotion of kept generated previews to approved character references.

- Added the Tauri 2 desktop wrapper with a local project-root backend sidecar lifecycle.
- Added `scripts/run-desktop.ps1` plus `tauri:dev` and `tauri:build` package scripts.
- Added generated Character Studio application icons for native builds.

- Added the Characters workspace with persistent character cards and detail view.
- Added New Character creation and reference metadata entry.
- Added canonical reference selection that clears the previous canonical anchor transactionally.
- Added local image thumbnail ingestion, persisted thumbnail metadata and a
  backend thumbnail endpoint for character references.
- Added pending, approved and rejected reference review states with explicit
  approval controls in the Characters workspace.
- Added character revision snapshots whenever canonical identity changes.
- Added revision history and restore endpoints plus Characters workspace controls.
- Added character-owned Look and Outfit entities with durable SQLite storage.
- Added Look and Outfit API contracts, browsers, creation forms and a default-outfit picker.
- Added typed built-in template and preset manifests with catalog metadata and example/thumbnail path conventions.
- Added the catalog API and manifest-driven template/preset rendering in Create.
- Added deterministic preset conflict resolution with latest-choice-wins semantics.
- Added resolved preset IDs to generation requests, persisted jobs and editable Create chips.
- Added migration 0007 with restart-safe user templates, user presets and Collections.
- Added save-from-completed-job, global/character template scope, template editing and reusable Create controls.
- Added dynamic catalog support for user presets while keeping saved settings provider-neutral.
- Added a manifest-driven template browser and detail drawer to Create.
- Added explicit generation context for character-owned Looks, Outfits and identity references.
- Added migration 0008, ownership validation, and Create pickers for those resources.
- Added migration 0009 with explicit identity strength, aspect ratio, quality profile and collapsed Advanced Settings controls.
- Added read-only hardware and CUDA detection at /api/v1/runtime/hardware, including CPU, memory, GPU, driver, CUDA, nvcc and PyTorch capability signals.
- Added detected execution mode, GPU and memory summaries to the Home runtime panel.
- Added provider-neutral runtime manifest schemas and a deterministic registry for mock and reserved PyTorch CUDA paths.
- Added the runtime registry API at /api/v1/runtime/registry and a Models view showing manifest status against detected hardware.
- Added an isolated worker subprocess with explicit offline, starting, ready, restarting, failed, stopping and heartbeat-aware status handling.
- Added worker lifecycle endpoints for status, start, restart and stop, plus automatic shutdown cleanup.
- Added provider-neutral model manifests with runtime binding, artifact source, supported tasks, precision modes and minimum VRAM estimates.
- Added deterministic model compatibility evaluation and the /api/v1/models registry endpoint with Models view cards.
- Added the ModelAdapter protocol, a deterministic mock adapter implementation, reserved native adapter descriptors and the /api/v1/models/adapters registry endpoint.
- Added the IdentityAdapter protocol, approved-reference conditioning metadata, reserved native identity descriptors and the /api/v1/identity/adapters registry endpoint.
- Added deterministic capability resolution across model, runtime, model-adapter and identity-adapter registries at /api/v1/runtime/capabilities, with explicit blocking reasons and Models preflight display.
- Added read-only GPU memory accounting with a 512 MB safety reserve, integrated into capability resolution and exposed through /api/v1/runtime/preflight.
- Added worker-owned model lifecycle state and JSON commands for load/unload, with /api/v1/runtime/model status, load and unload endpoints and Models controls for the deterministic mock path.
- Added provider-neutral local model artifact import and SHA-256 verification, managed manifests under .character-studio-data/models, and Models workflow controls.
- Added a dependency-aware PyTorch/Diffusers native adapter boundary with explicit readiness reporting.
- Added the verified external-directory reference workflow for large local Diffusers downloads.
- Added native SDXL worker loading, unload cleanup, seed-aware PNG generation and JSON output manifests.
- Added the worker-backed provider route so existing generation jobs use native inference when the native model is loaded and preserve mock generation otherwise.
- Added apps/backend/requirements-native.txt and scripts/run-native-backend.ps1 for repeatable native GPU startup.
- Added scripts/native-repro-test.ps1 with live same-seed PNG hash and metadata assertions.
- Added native worker CUDA cache cleanup, OOM reporting and model reload recovery.
- Added SDXL_FILE_USAGE_REPORT.md documenting the 18-file runtime set and 65.17 GiB of removable alternatives.
### Changed

- Added a read-only `/api/v1/storage/audit` endpoint that reports missing managed media and orphaned previews/manifests without deleting user files.

- Simplified reference uploads so new images become ready to use immediately; review remains available only for older pending records.

- Added visible 6 MB reference-thumbnail guidance and client-side rejection for oversized image attachments.
- Selecting a reference image now shows an immediate local preview and automatically stores the image as its thumbnail; accessible source-path uploads receive the same preview treatment.
- Removed manual source-path entry from the Characters upload form; the upload button now stores the original path when available or falls back to the managed local copy.
- Unified Characters and Create around upload buttons, automatic local reference storage, and automatic selection of the newly added reference; Create with a character now carries that character forward.
- Replaced the Home dashboard with a beginner-facing creative tool reference page for Character, Image, Video, Audio and Edit Image.
- Simplified Characters by removing the large character list and reference cards; both character and active-reference selection now use dropdowns.

- Create character selection now shows the active reference thumbnail, with an initial fallback for characters without an image.

- Added four selectable beginner prompt examples beneath the generation prompt; each can be edited after insertion.
- Added a prompt-data inspector to the result panel showing the submitted prompt, template, resolved presets, identity strength, output settings, seed and size; completed requests can be saved as templates.
- Preset selections now rewrite the submitted prompt with deterministic camera, lighting, style, composition, identity and quality direction; the rewrite is idempotent for reusable templates.

- Replaced the primary emerald/purple accent treatment with a gold and graphite theme while preserving semantic status colors.
- Added the first approved-reference identity path for the mock runtime, including persisted revision/reference context and manifest binding.
- Added Installed, Available, Imported and Shared model views with per-model artifact status in the Model Manager.
- Added confirmed artifact repair, disable and uninstall lifecycle actions; external references are never deleted by uninstall.
- Added persisted advanced generation controls for steps, sampler/scheduler, output size, LoRA path/scale and Reset to Auto.
- Added explicit model override selection in Model Manager and Create, with capability preflight, deterministic mock/native routing, and persisted job context.
- Added native identity adapter readiness detection and optional IP-Adapter worker binding; native generation remains gated until compatible adapter weights are installed.

- Removed the duplicate shell header from the Characters workspace and constrained its list/detail split to prevent panel overlap.


- Applied an OpenArt-inspired visual direction to the desktop shell and Create canvas: compact navigation, charcoal surfaces, gold accents, denser controls and a larger preview stage.
- Synchronized the Codex master specification with the implemented Phase 0 and Milestone 4 runtime foundation status.

### Fixed

- Added FLUX.1 schnell as a native Diffusers model option with an automated download source and Flux-specific bfloat16/step handling.

- Removed the internal mock preview model from the Create generation-model selector.
- Simplified model acquisition to a one-click Models page download action that starts the next downloadable Hugging Face model automatically, with per-model buttons for additional choices.

- Fixed packaged Tauri desktop startup showing “Failed to fetch” by allowing the Tauri localhost origins in the backend CORS defaults.


- Fixed native SDXL identity conditioning so the installed IP-Adapter is auto-detected from `model-cache\ip-adapter-plus-sdxl`, selected references are passed to the worker, and approval state is no longer a prerequisite for generation. Native conditioning now uses the accessible stored image copy when the original source path is unavailable.

- Removed the hard 6 MB reference-image limit from Characters, Create and backend storage. Image-type validation remains in place.

- Preserved the actual worker status and progress values in WebSocket event
  payloads while retaining the final generated asset snapshot.

### Status

- The mock vertical slice and native Tauri wrapper are verified by the frontend build,
  Rust compile check and backend contract suite.
- The native SDXL smoke path is verified locally with PyTorch 2.11.0+cu128, Diffusers 0.39.0, CUDA on an RTX 5070 Ti Laptop GPU, seed 12345 and a generated PNG asset.
- Milestone 5 is complete: live native SDXL generation is reproducible for the verified test case, and native worker failure/OOM recovery is covered.
