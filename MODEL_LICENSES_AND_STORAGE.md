# Model licences and storage locations

Verified: 2026-08-16

This document records the model artefacts currently used by Character Studio,
where they are stored, and which files are application data. It is an
operational record, not legal advice. Before redistributing model files or
generated content, review the complete upstream licence and any terms attached
to the specific weights and input data.

## Active model artefacts

| Artefact | Current location | Storage mode | Upstream licence / notice |
| --- | --- | --- | --- |
| Stable Diffusion XL Base 1.0 | model-cache/sdxl-base-1.0 | External directory reference | CreativeML Open RAIL++-M. The official model card and LICENSE.md are the controlling sources. |
| IP-Adapter Plus SDXL ViT-H weights | model-cache/ip-adapter-plus-sdxl/sdxl_models/ip-adapter-plus_sdxl_vit-h.safetensors | Local adapter directory | Apache-2.0 is declared by the upstream IP-Adapter project and model repository. Retain the upstream notice when copying or redistributing the adapter. |
| IP-Adapter image encoder | model-cache/ip-adapter-plus-sdxl/image_encoder | Local adapter directory | Treat the encoder as a separately sourced dependency. The current cache does not contain its upstream licence notice, so do not redistribute it until that notice and provenance are preserved. |

Upstream references:

- SDXL Base 1.0 model card: https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0
- SDXL Base 1.0 licence file: https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0/blob/main/LICENSE.md
- IP-Adapter project and licence: https://github.com/tencent-ailab/IP-Adapter
- IP-Adapter model repository: https://huggingface.co/h94/IP-Adapter

The SDXL runtime currently uses the Diffusers directory layout documented in
SDXL_FILE_USAGE_REPORT.md. The active folder contains 18 runtime files and is
referenced, not copied, by the application. The native identity worker uses
the IP-Adapter Plus SDXL ViT-H safetensors file and the image_encoder folder.
The image encoder folder currently contains both model.safetensors and
pytorch_model.bin; preserve at least the file selected by the installed
Diffusers loader and re-verify the adapter after any cleanup.

The application does not grant rights to uploaded reference images, generated
images, LoRAs, or other user-provided files. Users are responsible for having
the required rights and permissions for those inputs and for complying with
the model licence, applicable law and any platform-specific restrictions.

## Storage locations

### Managed application data

.character-studio-data/ is private, local application state:

- character_studio.db — SQLite database for characters, references, jobs,
  templates, presets, collections and model metadata.
- references/ — managed thumbnails created from uploaded character references.
  The original source path may remain external to the project.
- previews/ — generated image previews.
- manifests/ — generation manifests containing the effective prompt, presets,
  seed and technical context used for each job.
- models/<model-id>/artifact.json — model artefact metadata, including source
  path, storage mode, file count, size and SHA-256.
- .session-token — local session secret. Do not share or commit it.
- .first-run-complete — local setup marker.

The storage audit endpoint checks managed references, previews and manifests.
It intentionally does not scan or delete external reference paths or the
shared model cache.

### External model storage

model-cache/ is user-managed model storage. The current native paths are:

- model-cache/sdxl-base-1.0/
- model-cache/ip-adapter-plus-sdxl/

The SDXL base directory is registered as storage_mode
external_reference. Referencing it records metadata and a hash; it does not
copy the model into .character-studio-data. Deleting or changing files changes
the hash and makes the saved artefact manifest mismatch until the directory is
re-referenced through the Models workspace or API.

### Generated and user-provided files

Reference source files may live anywhere the user chooses, including outside
the project folder. The database stores the source path and the application
stores a managed thumbnail for the UI. Generated previews and manifests are
kept under .character-studio-data so they remain available after a restart.

Do not commit these paths to source control:

- .venv/
- .venv-native/
- apps/desktop/node_modules/
- .character-studio-data/
- model-cache/

The root .gitignore already excludes these runtime and environment locations.

## Backup and removal policy

Back up character_studio.db, references/, previews/ and manifests/ together if
the project needs to be restored. Keep the original model directories and
their upstream licence notices separately; the application database does not
contain a replacement copy of those licences.

Before removing model files:

1. Stop the backend and worker.
2. Confirm the files are not in the active runtime list in
   SDXL_FILE_USAGE_REPORT.md.
3. Preserve the upstream licence and attribution files.
4. Remove only confirmed unused files.
5. Re-reference the model directory and confirm its status is verified before
   generating again.

Removing a tracked model file is intentionally not silent: the stored
external-reference hash will no longer match and the Models workspace will
require verification or re-reference.