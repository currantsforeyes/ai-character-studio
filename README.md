# Character Studio

Character Studio is a local-first AI character creation application. The
governing master specification is [CHARACTER_STUDIO_CODEX_MASTER_DESIGN_BRIEF.md](CHARACTER_STUDIO_CODEX_MASTER_DESIGN_BRIEF.md); the
executable delivery sequence is in `IMPLEMENTATION_TASK_BREAKDOWN.md`.

## Current status

Phase 0 foundation and Milestones 4, 5 and the first mock-runtime identity path are implemented. The native SDXL path has passed live same-seed reproducibility verification and includes worker failure/OOM recovery. Reference uploads are ready to use immediately, while identity-bound jobs persist the selected reference and character revision context in their manifests. The native SDXL worker now auto-detects the installed IP-Adapter and passes the selected local image into generation; the first live likeness-quality review remains the next verification step.
The Home page is an upload-and-tool reference hub for Character, Image, Video, Audio and Edit Image.
The project now has the planning documents, repository setup and ignore rules,
backend dependency manifests, a FastAPI service, durable SQLite persistence, the
React/Vite shell, the mock Create/Jobs/Library/Characters workflow and the Tauri
2 desktop wrapper. Runtime capability resolution includes read-only GPU memory
preflight, worker-owned model lifecycle control, local SHA-256 artifact
verification, an external-directory reference workflow and a PyTorch/Diffusers
SDXL adapter that can load and generate through the worker. The Git repository is
not yet implemented. Milestone 8 production hardening is complete, including stale-job recovery, local session protection, first-run setup, accessibility support, bounded large-library queries and model licence/storage documentation.
Phase 10 is complete with verified Full Body, Character Scene, Expression Set, Character Sheet and Image Variation production recipes. Create can select each recipe, apply its aspect-ratio and quality defaults, carry its prompt direction into the job, and show the selected recipe in the generation inspector. The next stage is Phase 11 polish and visual QA.
Phase 11 polish has started with a Create workflow layout pass for desktop and narrow widths. The preset catalog now reads as a distinct card, production recipes are the primary choice with their linked template shown read-only, and manual template selection remains available when no recipe is chosen.

The Phase 11 template pass now includes reusable SVG preview assets for all seven catalog templates, with visual previews shown in Create instead of text-only template cards.

The Phase 11 selector review now uses beginner-friendly action labels, clear optional states and guidance when characters or saved templates are empty. Outfit references can now be uploaded from Characters or Create, receive an automatic thumbnail, and remain clearly separate from the character identity reference.

The Phase 11 accessibility pass adds explicit progress semantics, live job updates, busy-state feedback and keyboard relationships for Create disclosures.

## Set up the development environment

Run the setup script from the project root:

```powershell
.\scripts\setup.ps1
```

The script requires Python 3.12 or newer, creates `.venv` if needed, and
installs `apps/backend/requirements.txt` automatically once that manifest is
added. Use `-SkipBackendDependencies` when preparing the environment before
the backend manifest exists.

For an idempotent first run, run:

    .\scripts\first-run.ps1 -RequireNative

It prepares the development environment when needed, installs desktop dependencies when missing, applies database migrations and verifies that the native environment exists before the one-click launcher is used.

## Set up and run the native GPU backend

The first real test path uses a separate .venv-native environment so the mock
environment stays stable. Install the CUDA PyTorch wheel first, then install the
project-native manifest:

    py -3.12 -m venv .venv-native
    .\.venv-native\Scripts\python.exe -m pip install --upgrade pip
    .\.venv-native\Scripts\python.exe -m pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu128
    .\.venv-native\Scripts\python.exe -m pip install -r apps/backend/requirements-native.txt

Start that backend with:

    .\scripts\run-native-backend.ps1

This launcher verifies CUDA, applies migrations and starts Uvicorn with the
native environment. The current verified model is the local
model-cache\sdxl-base-1.0 Diffusers directory. Z-Image Turbo is also registered in the model dropdown and can be downloaded directly from Models without entering a source path. Downloads are stored under model-cache and registered automatically when complete.

### LoRA folder layout

LoRA files are discovered automatically from the project cache. Put each model's compatible files in its own folder:

    model-cache\loras\native-image-placeholder\
    model-cache\loras\z-image-turbo\

The app creates these folders when it first scans them and the Create screen lists only `.safetensors` and `.bin` files for the selected model. Choose a file from the LoRA dropdown; there is no need to type or paste a path. Keep model-specific LoRAs in the matching model folder so a file is not accidentally loaded into an incompatible base model. Existing files in model-cache\\loras\\sdxl are also recognized for the SDXL model while the cache is being standardized.

## Run the Phase 0 backend

After setup, start the local backend with:

```powershell
.\scripts\run-backend.ps1
```

The health endpoint is available at
`http://127.0.0.1:8787/api/v1/health`. The launcher binds to `127.0.0.1` and
uses the project virtual environment. Character, reference and generation
endpoints are covered by the mock backend contract tests. The backend stores
characters, references, jobs, generated assets, templates, presets and Collections in SQLite, and the launcher
applies Alembic migrations before starting Uvicorn. A read-only storage audit is available at `/api/v1/storage/audit`; it reports missing managed media and orphaned previews without deleting anything. External reference paths and the shared model cache are intentionally excluded.

## Run backend contract tests

Install the development dependencies and run the automated suite with:

```powershell
python -m pip install -r apps/backend/requirements-dev.txt
python -m pytest -q apps/backend/tests
```

The suite covers the REST contracts, structured errors, mock artifacts and
WebSocket job progress.

## Real native smoke test

With the native backend running, open Create and select a character. The Generate
button now uses the verified native SDXL path automatically: it starts the CUDA
worker and loads the model when needed before submitting the image job.

How to prepare a model in Models:

1. Open Models and select SDXL Native Image or Z-Image Turbo.
2. Click Download model. The app downloads the official Diffusers files into `model-cache\<model-id>` and registers the folder automatically.
3. Wait for the status to show complete. The button then changes to Already downloaded.
4. Return to Create and choose the downloaded model from the generation-model dropdown.

SDXL uses `stabilityai/stable-diffusion-xl-base-1.0`; Z-Image Turbo uses `Tongyi-MAI/Z-Image-Turbo`. The download resumes through the Hugging Face cache if interrupted. You can still use Reference folder in Models for a model already stored elsewhere.

The verified smoke image used SDXL fp16, 768x768 output and seed 12345.
## Quantized GGUF choices

The Models page exposes selectable FLUX.1 schnell GGUF transformer tiers: Q2_K (smallest), Q3_K_S (budget), Q4_K_S (balanced), Q5_K_S (quality) and Q8_0 (highest fidelity). The listed file sizes are approximate and the card includes a VRAM estimate; Q2_K and Q4_K_S are the practical starting points for an 8 GB GPU.

GGUF is a single checkpoint file, so choose Import file for a local `.gguf` or click the per-model Download model button. The download fetches only the selected quantized file from `city96/FLUX.1-schnell-gguf`. GGUF loading also needs the verified `flux-schnell` Diffusers base pipeline because Diffusers injects the GGUF transformer into a complete Flux pipeline. The Create selector keeps GGUF entries disabled until both artifacts are ready.

Native identity readiness is reported in Models. The worker automatically checks the canonical adapter folder `model-cache\ip-adapter-plus-sdxl`, including its `sdxl_models` and `image_encoder` subfolders. Set `$env:CHARACTER_STUDIO_NATIVE_IDENTITY_ADAPTER_PATH` only when you want to override that folder. The current SDXL cache contains the verified SDXL base runtime and a local IP-Adapter Plus SDXL ViT-H package. Its active `image_encoder` is the matching ViT-H encoder; the archived `image_encoder-bigG` folder is not used. Uploaded references are usable immediately; approval/rejection remains optional review metadata.
Structured backend and worker events are written as one-line JSON to stderr. Set `$env:CHARACTER_STUDIO_LOG_LEVEL = "DEBUG"` when more detail is needed. Native PNGs and JSON manifests are written to
.character-studio-data\previews and .character-studio-data\manifests. Run scripts/native-repro-test.ps1 to repeat the same-seed check. The exact runtime keep/delete inventory is in SDXL_FILE_USAGE_REPORT.md. Model licence, attribution and storage policy is in MODEL_LICENSES_AND_STORAGE.md.
## FLUX.1 Kontext image editing

Models now includes FLUX.1 Kontext Dev for reference-guided image editing, relighting and style changes. Download it from Models, then select it on Create. Kontext uses the selected character reference image; when no character reference is selected, an uploaded outfit reference can be used instead. The official model is `black-forest-labs/FLUX.1-Kontext-dev` and may require Hugging Face access approval.

Kontext is a larger 12B model and is listed with a 12 GB VRAM minimum estimate. It is a separate Diffusers pipeline from FLUX Schnell and is not interchangeable with the Schnell GGUF variants.


## Run the initial web shell

```powershell
cd apps/desktop
npm install
npm run dev
```

The shell reads `VITE_BACKEND_URL` from the environment and defaults to
`http://127.0.0.1:8787`. Copy `.env.example` to `.env` when a different local
backend URL is needed. The browser shell remains available for local development.

## Run the native desktop shell

From the project root, run:

```powershell
.\scripts\run-desktop.ps1
```

This starts Vite, opens the Tauri 2 window and launches the local backend as a
managed child process. Closing the native window stops that backend process. Use
`-Release` to build the native shell; the current development wrapper expects the
project `.venv` and local backend files to remain available.
## Build the self-contained runtime spike

The Windows packaging spike freezes the backend and isolated worker into one
runtime bundle with `backend` and `worker` subcommands. The resulting runtime
does not require Python or a virtual environment on the destination machine.

Build dependencies are required only on the build machine. From a Python 3.12
native environment, install the packaging manifest and run the build script:

```powershell
.\.venv-native\Scripts\python.exe -m pip install -r apps\backend\requirements-packaging.txt
.\scripts\build-windows-runtime.ps1
```

The default output is
`artifacts\runtime-spike\character-studio-runtime\character-studio-runtime.exe`.
The bundle includes the backend, worker, migrations, catalog resources and
native Python dependencies. Models remain in application data and are installed
or imported separately.

The runtime packaging and Tauri integration are complete and verified with Rust
1.97.1, Visual Studio Build Tools 2022, Windows SDK 10.0.26100 and a native Python
3.12 build environment. The optimized onedir runtime is 4.26 GiB across 7,799
files. It launches without repository Python paths, applies all 16 database
migrations, serves the local health/session API, starts the isolated worker and
completes native CUDA generation.

## Build the desktop with the packaged runtime

The desktop distribution wrapper builds the frozen runtime directly into the
ignored Tauri resource staging directory, verifies the onedir dependency payload
and then starts the Tauri release build:

~~~powershell
.\scripts\build-windows-desktop.ps1
~~~

Use -SkipRuntimeBuild to reuse an already staged runtime or -SkipDesktopBuild to
prepare resources without compiling Rust. Build-time prerequisites are Python 3.12
with the packaging requirements, Node.js, Rust and the MSVC Windows SDK; none are
required on the destination machine.

Release builds launch character-studio-runtime.exe from Tauri resources on port
8787, wait for the health endpoint before showing a usable app, append backend
output to the application log directory and terminate the backend/worker process
tree when the desktop app exits. Debug builds retain the source virtual-environment
workflow. CHARACTER_STUDIO_RUNTIME_EXECUTABLE can override that choice for local
sidecar testing.

The installed-package proof used the packaged executable under
`%LOCALAPPDATA%\Programs\Character Studio`, launched the frozen runtime as its
managed child, reached the health endpoint and removed both the backend process
and port 8787 after a graceful window close. Silent install and uninstall both
completed successfully without administrator privileges, and uninstall removed
the application files, registry entry and shortcuts.

The build publishes one MSI plus its split cabinet payload in
`apps\desktop\src-tauri\target\release\bundle\msi`. Keep the MSI and every
`cs*.cab` file together when copying or distributing it. The per-user installer
includes the offline WebView2 bootstrapper, so destination machines do not need
Python, Node.js, Rust, Git, a virtual environment or internet access for runtime
dependencies. Code signing and clean offline-VM upgrade/cancellation testing
remain release-hardening steps.


## Intended implementation order

1. Review the first live native identity-preserving generation using an uploaded reference.
2. Tune the default identity strength and prompt guidance from that likeness review.

M2.3 now includes restart-safe user templates, editable character/global scope,
provider-neutral saved preset stacks, and Collections for recurring projects or eras.
In Create, select a saved template to restore its prompt and resolved creative
presets, then save a completed result for later reuse.
The mock foundation remains the default path, while the optional native SDXL
runtime is now available through the separate native launcher and verified local
model reference.

## One-click Windows launch

After installing the native Python environment and frontend dependencies, double-click
Start-CharacterStudio.bat in the project root. It starts the native CUDA backend,
waits for the health endpoint, starts the Vite desktop shell and opens
http://127.0.0.1:5173. The two PowerShell windows remain open so their logs can
be used for troubleshooting; press Ctrl+C in each window to stop the services.

For a native desktop window without separate PowerShell windows, double-click
Start-CharacterStudio-Native.bat. The Tauri desktop shell manages the native backend
in the background and stops it when the desktop window closes.
