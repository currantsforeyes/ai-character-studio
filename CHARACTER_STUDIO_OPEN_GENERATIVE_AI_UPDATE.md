# Character Studio — Open Generative AI Evaluation Update

**Document type:** Architecture and implementation update for Codex  
**Status:** Approved direction update  
**Date:** 18 August 2026  
**Applies to:** `CHARACTER_STUDIO_CODEX_MASTER_DESIGN_BRIEF.md` and `IMPLEMENTATION_TASK_BREAKDOWN.md`  
**External project reviewed:** [Anil-matcha/Open-Generative-AI](https://github.com/Anil-matcha/Open-Generative-AI)

## 1. Purpose

This update records the evaluation of **Open Generative AI** as a possible foundation, reference implementation or component donor for Character Studio.

It does not replace the Character Studio master specification. Where this document conflicts with an older implementation assumption, this update takes precedence. The established product principles remain unchanged:

- Character Studio is local-first.
- The primary application object is the **Character**, not the model or prompt.
- The normal interface must remain preset-led and approachable.
- Technical workflows must remain behind provider, model and identity-adapter boundaries.
- Generated assets must not become canonical identity references without explicit approval.
- Character Studio must not become a ComfyUI, AUTOMATIC1111 or generic model-launcher clone.

## 2. Executive decision

Do **not** replace Character Studio with a rebranded fork of Open Generative AI.

Use Open Generative AI as:

1. an executable reference for desktop packaging and local model management;
2. an MIT-licensed component donor where individual modules are suitable;
3. a rapid test bed for `stable-diffusion.cpp`, Z-Image and Windows GPU compatibility;
4. a source of interaction patterns for model installation, reference selection, job progress and cancellation;
5. a source of structured preset ideas from its AI Influencer Studio.

Do not inherit its overall product architecture. It is a broad studio and model catalogue, while Character Studio is a focused character-identity product.

## 3. Findings from the repository

### 3.1 Implemented and potentially useful

The repository includes working implementations of:

- Electron desktop packaging for Windows, macOS and Linux;
- React-based studio interfaces;
- a bundled `stable-diffusion.cpp` local inference route;
- local model discovery, download, deletion and status reporting;
- Z-Image Turbo and Z-Image Base catalogue entries;
- SD 1.5 and SDXL model support;
- progress events, cancellation and seed capture;
- Electron IPC between the renderer and inference process;
- an optional Wan2GP HTTP provider;
- ordered multi-image reference selection;
- upload and generation history;
- cloud-provider submission and polling;
- extensive visual preset catalogues;
- image, video, lip-sync, editing and workflow interfaces.

These implementations reduce uncertainty around the desktop shell, model lifecycle and basic local generation path.

### 3.2 AI Influencer Studio is a prompt builder

Open Generative AI's AI Influencer Studio is not currently a persistent character-identity system.

Its preset selections are converted into natural-language fragments and appended to a portrait prompt. The resulting request is sent to `nano-banana-pro`. The generated result is displayed in a component-level history gallery.

It does not currently establish:

- a durable Character entity;
- canonical and supporting reference sets;
- identity embeddings or adapters;
- character revisions;
- reusable Looks or Outfits;
- identity-strength mapping;
- approval states;
- cross-model identity resolution;
- reproducible character manifests;
- local consistent-character generation.

Codex must therefore treat its builder as a useful **creative preset catalogue and interface reference**, not as the Character Studio domain model.

### 3.3 Local inference does not yet solve identity consistency

The bundled `stable-diffusion.cpp` implementation performs ordinary text-to-image generation with parameters such as:

- prompt and negative prompt;
- model;
- width and height;
- steps;
- guidance;
- sampler and scheduler;
- seed.

The inspected local command does not pass a character reference, identity embedding, identity adapter or trained character model. Local Z-Image generation is therefore useful for runtime evaluation but does not remove the need for Character Studio's identity layer.

### 3.4 Self-hosting and local generation are different

Open Generative AI can run locally as an interface, but most of its large model catalogue is accessed through MuAPI. Cloud-mode source images are uploaded and generation takes place remotely.

Only these routes should be described as local:

- the bundled `stable-diffusion.cpp` engine;
- a user-hosted Wan2GP server;
- future engines that execute entirely on user-controlled hardware.

Character Studio must label providers clearly as **Local**, **Local Network** or **Cloud**. It must never imply that data remains local merely because the desktop interface is self-hosted.

## 4. Adopt, adapt and reject

### 4.1 Adopt or study

Codex may study and selectively adapt:

| Open Generative AI area | Character Studio use |
| --- | --- |
| Electron packaging | Reference for Windows desktop build and process lifecycle |
| `stable-diffusion.cpp` wrapper | Candidate local image-provider implementation |
| Model download manager | Basis for verified model installation and removal |
| Model catalogue schema | Input to Character Studio's stricter model manifests |
| Progress parser | Reference for generation progress events |
| Cancellation handling | Reference for terminating local work safely |
| Seed and parameter capture | Input to generation manifests |
| Multi-reference picker | Reference for ordered character images |
| Wan2GP connector | Optional experimental external provider only |
| Influencer preset data | Source material for guided character creation presets |

Any copied or substantially adapted code must retain the required MIT copyright and licence notice.

### 4.2 Adapt before use

The following concepts are useful but cannot be imported unchanged:

- Replace browser `localStorage` persistence with SQLite repositories.
- Replace component-owned histories with durable Jobs and Assets records.
- Convert model definitions into validated manifests with explicit capabilities.
- Convert prompt presets into typed creative attributes and conflict groups.
- Place local inference behind the Character Studio provider protocol.
- Convert loose uploaded images into governed CharacterReference records.
- Record every generation's character revision, references, provider, model, settings and seed.
- Replace generic model selection with Auto mode and a capability resolver.
- Keep cloud models optional and visibly separate from local providers.

### 4.3 Reject

Do not import these product decisions:

- the 400-model catalogue as a Character Studio requirement;
- MuAPI as the architectural centre;
- API credentials stored in `localStorage`;
- prompt-only characters;
- one component owning generation, history and character state;
- a node-based workflow editor in the normal product;
- fourteen unrelated studios;
- marketing, subscriptions or white-labelling features;
- model-first navigation;
- automatic promotion of generated assets;
- neon-heavy or glassmorphism-led visual styling;
- Gradio endpoint discovery as a required production dependency.

## 5. Revised Character Studio architecture

The intended separation remains:

```text
Character
  ├─ active revision
  ├─ canonical reference
  ├─ approved supporting references
  ├─ Looks
  └─ Outfits
        ↓
Creative request
  ├─ template
  ├─ prompt
  ├─ pose / composition
  ├─ identity strength
  └─ output profile
        ↓
Capability resolver
        ↓
Provider + model adapter + identity adapter
        ↓
Generation job
        ↓
Generated asset + reproducibility manifest
        ↓
Keep / reject / explicitly promote to reference
```

Open Generative AI code may contribute below the capability-resolver boundary. It must not define the Character domain or the primary user experience.

## 6. Immediate technical evaluation

Before adapting source code, Codex must perform a short, isolated evaluation. Do not merge the external repository directly into the Character Studio project.

### Evaluation A — Prebuilt Windows application

1. Install the current Windows release in an isolated test location.
2. Do not enter a MuAPI key for the local-only test.
3. Install the bundled local inference engine.
4. Install Z-Image Turbo and its required auxiliary files.
5. Generate controlled 1:1 and 3:4 test images.
6. Record startup time, generation time, VRAM peak, RAM use, output resolution and failures.
7. Repeat a fixed seed and confirm whether the result is reproducible.
8. Test cancellation and restart behaviour.

Primary evaluation hardware:

- NVIDIA GeForce RTX 5070 Ti Laptop GPU;
- 16 GB VRAM class;
- PyTorch environment currently uses CUDA 12.8, although the bundled C++ runtime must be assessed independently.

### Evaluation B — Source review

Clone Open Generative AI into a separate research directory and document:

- MIT files and attribution requirements;
- Electron main/preload security boundaries;
- local engine download and verification behaviour;
- `stable-diffusion.cpp` binary source and build flags;
- Windows CUDA compatibility;
- model download URLs and checksums;
- failure and cancellation behaviour;
- parameter mapping for Z-Image;
- coupling between the desktop renderer and provider code;
- dependencies that can be extracted cleanly;
- tests present or missing.

### Evaluation C — Extraction decision

For each candidate module, classify it as:

- **Reuse:** suitable with minimal changes;
- **Adapt:** useful but must be placed behind Character Studio interfaces;
- **Reference only:** study the approach but implement independently;
- **Reject:** conflicts with Character Studio requirements.

Produce `OPEN_GENERATIVE_AI_COMPONENT_AUDIT.md` before copying code.

## 7. Updated Phase 0 sequence

Phase 0 remains planned. The discovery of Open Generative AI does not mean that Character Studio's foundation is implemented.

Codex should now proceed in this order:

1. Add the Character Studio repository setup script and `.gitignore`.
2. Initialise Git and record the untouched planning baseline.
3. Complete the isolated Open Generative AI evaluation.
4. Produce the component audit and record the reuse decisions.
5. Create the Character Studio desktop/web shell using the approved stack.
6. Implement provider-neutral request, job and event contracts.
7. Implement the mock provider and smoke tests.
8. Implement SQLite repositories and Alembic migrations.
9. Add API contract and persistence tests.
10. Build the Character, CharacterReference and CharacterRevision domains.
11. Build the mock Create, Jobs and Library approval vertical slice.
12. Integrate a local image provider only after the mock vertical slice passes.
13. Add the first identity adapter only after ordinary local generation is stable.
14. Add Tauri or retain Electron only after the evaluation provides evidence for the final desktop choice.

The existing specification names Tauri as the intended wrapper. Open Generative AI demonstrates that Electron can accelerate implementation, but it does not automatically reverse that decision. Codex must compare:

- installer size;
- idle memory;
- startup time;
- process management;
- IPC security;
- ease of bundling the local inference engine;
- Windows maintenance burden.

Record the wrapper decision in an Architecture Decision Record rather than changing frameworks informally.

## 8. Acceptance criteria for the evaluation update

This update is satisfied when:

- Open Generative AI remains isolated from the Character Studio source tree;
- local Z-Image generation has been tested on the target Windows hardware;
- the results are documented with measurements rather than assumptions;
- a component-level reuse audit exists;
- licence obligations are recorded;
- Character Studio retains its persistent character domain;
- no cloud dependency is introduced into the local-first critical path;
- no generated asset becomes canonical without user approval;
- the mock vertical slice still precedes native identity integration;
- the desktop-wrapper decision is explicit and evidence-based.

## 9. Codex operating instruction

Do not broaden Character Studio into Open Generative AI.

Use the external project to reduce implementation risk in narrowly defined infrastructure areas. Preserve Character Studio's focused purpose: create a character once, maintain a governed identity, and generate that character consistently through a stable local application that hides technical pipeline complexity.

When uncertain, prefer the Character Studio domain model and product principles over the external repository's existing implementation.
