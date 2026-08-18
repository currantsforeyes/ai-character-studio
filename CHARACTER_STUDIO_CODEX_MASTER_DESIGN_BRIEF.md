# Character Studio — Codex Master Development & Design Specification
Project status: Phase 0 foundation implemented; Milestones 4 and 5 implemented; native SDXL generation, reproducibility and worker recovery verified
Document purpose: Governing implementation specification for Codex
Primary platform: Windows desktop, local-first
Primary GPU target: NVIDIA/CUDA
Secondary goal: Architecture capable of later macOS/Linux support
Relationship to Social AI Studio: Independent application and generation service; Social AI Studio may consume Character Studio through its local API later.

Current implementation snapshot (2026-08-15)

The repository has implemented the local-first mock vertical slice and the first native-runtime foundation contracts:

- React/Vite desktop shell with OpenArt-inspired Create, Characters, Jobs, Library and Models surfaces;
- FastAPI backend with SQLite/Alembic persistence, REST contracts and WebSocket job events;
- character-owned references, revisions, Looks, Outfits, templates, presets, Collections and approval flow;
- deterministic mock generation with persisted preview and generation manifests;
- hardware/CUDA detection, runtime manifests, isolated worker lifecycle, model manifests, model adapter protocol, identity adapter protocol and deterministic capability resolution;
- provider-neutral local model artifact import and SHA-256 verification, external-directory references for large model caches, and a dependency-aware PyTorch/Diffusers adapter boundary are implemented; the verified native SDXL runtime now loads in the isolated worker, generates reproducible PNG assets through the existing job provider path, and recovers from native worker failures.

The executable delivery status is maintained in IMPLEMENTATION_TASK_BREAKDOWN.md. This document remains the governing product and architecture specification.

1. Product Vision

Character Studio is a local-first AI character creation and generation platform designed around persistent character identity.

It is not:

a Gradio frontend;
a Stable Diffusion WebUI clone;
a ComfyUI node editor;
a thin wrapper around Diffusers;
a generic checkpoint launcher;
an image-generation prompt box with character features bolted on.

The primary application object is the:

Character

not the:

prompt, checkpoint, model, node graph or generation workflow.

The intended product experience combines:

OpenAI-style simplicity and natural-language creation;
Higgsfield-style visual discovery, presets and templates;
Fooocus-style intelligent defaults and automation;
DiffusionBee-style local application/model ownership;
selected AUTOMATIC1111-level advanced control;
ComfyUI-like modular generation capability behind the interface rather than exposed as a node graph.

The core principle is:

Character Studio should feel like a premium creative application, not an AI engineering frontend.

2. Product Promise

A user should be able to create or import a character once and then repeatedly generate that character across:

portraits;
full-body images;
poses;
expressions;
clothing;
hairstyles;
locations;
lighting;
photographic treatments;
artwork;
promotional imagery;
character sheets;

while Character Studio manages the technical generation pipeline.

Eventually the same identity system should extend into video.

3. Non-Negotiable Principles

Codex must treat these as architectural requirements.

3.1 Local-first

Normal generation runs locally.

Cloud inference is not required for V1.

The application must remain useful without an internet connection once required models are installed.

3.2 Character-centric

Models are tools used to render characters.

The UI must never make model selection the dominant workflow.

3.3 No Gradio

Do not implement the application UI using:

Gradio;
Streamlit;
Jupyter;
Flask templates;
notebook widgets.
3.4 No exposed node graph

Do not recreate ComfyUI's graph editor.

Technical pipelines are represented internally by Recipes.

3.5 Controlled runtime

Arbitrary third-party Python plugins must not be allowed to modify the production inference environment.

3.6 Stable model support over maximum model support

Prefer:

5–10 properly supported model families

over:

hundreds of unverified combinations.

3.7 Simple by default, powerful by choice

The primary UI exposes meaningful creative decisions.

Technical inference options belong under Advanced.

3.8 Reproducibility

Every generation must have enough metadata to reproduce the generation as closely as the model/runtime permits.

3.9 Human approval

Generated images do not automatically become canonical identity references.

The user decides which generations are:

kept;
rejected;
promoted to reference;
used for a Look or Outfit.
3.10 No silent runtime modification

Model installation must not silently install arbitrary Python packages into the main worker environment.

4. Inspiration Mapping

Character Studio should borrow selectively from the products already examined.

Fooocus

Borrow:

intelligent defaults;
minimal primary controls;
reference-driven creation;
simple enhancement;
reduced technical friction.

Do not inherit:

assumptions tightly coupled to one particular model generation.
AUTOMATIC1111

Borrow:

seed control;
steps;
model overrides;
LoRA support;
img2img concepts;
inpainting concepts;
advanced sampler/scheduler controls where technically appropriate.

Do not inherit:

extension-driven runtime dependency management;
overwhelming front-page controls;
file-centric UX.
DiffusionBee

Borrow:

normal desktop application mentality;
app-managed models;
local privacy;
guided installation;
hidden technical environment.

Improve on it with:

explicit model manifests;
Windows/NVIDIA optimisation;
runtime versioning;
compatibility reporting.
ComfyUI

Borrow:

modular pipeline architecture;
queue/job thinking;
event-driven progress;
execution history;
model reuse;
composable capabilities.

ComfyUI officially exposes REST/WebSocket execution patterns and real-time queue/progress events; this is a useful architectural reference for Character Studio's own job system, even though Character Studio must not expose graphs as its user-facing workflow abstraction.

Reject for the native runtime:

user-installed arbitrary nodes;
node IDs as application logic;
workflow JSON as product-level state;
unmanaged plugin dependencies.
5. V1 Definition

V1 must prove the complete character creation loop.

V1 must include
Desktop application
Tauri application
React UI
native installer/build
backend and inference worker lifecycle management

Tauri 2 remains an appropriate shell because it supports web frontend frameworks while retaining native application capabilities, and its architecture supports bundled companion processes/sidecars.

Character system
create character;
import character;
edit character metadata;
identity reference library;
canonical reference selection;
approved/rejected references;
character revision history;
Looks;
Outfits;
character-specific generation history.
Create system
natural-language prompt;
character picker;
template picker;
preset picker;
reference inputs;
identity-strength preset;
aspect ratio;
quality/performance profile;
Advanced panel.
Templates

Built-in starter templates:

Character Portrait
Editorial Portrait
Full Body
Character Scene
Expression Set
Character Sheet
Album/Single Artwork starter template
Presets

Initial categories:

Camera
Lighting
Photography/Style
Composition
Identity
Quality
Custom templates

Users can save a successful generation configuration as a reusable template.

Native inference

At least:

one supported text/image generation family;
one supported reference/identity path;
LoRA attachment support where compatible;
reproducible seed handling.
Model Manager
discover;
install;
import;
verify;
repair;
disable;
uninstall;
compatibility checking;
external/shared model directory support.
Recipes

At least:

character_portrait
full_body
character_scene
expression_set
character_sheet
image_variation
Generation queue
waiting;
preparing;
loading;
generating;
post-processing;
complete;
failed;
cancelled.
Asset Library
thumbnails;
metadata;
filters;
character association;
template association;
generation manifest;
keep/reject;
promote to identity reference.
Local API

Character Studio must expose enough functionality for a future Social AI Studio integration.

6. Explicitly Out of Scope for V1

Do not allow these features to delay the V1 vertical slice:

video generation;
LoRA training;
DreamBooth training;
voice;
lipsync;
motion capture;
cloud inference;
automatic publishing;
Social AI Studio UI integration;
node editor;
plugin marketplace;
arbitrary Python plugins;
collaborative/cloud accounts;
mobile application;
distributed inference;
multiple GPU nodes;
automatic character-quality scoring;
automatic face rejection;
full Photoshop-style image editor;
fully automated inpainting.

Architecture may anticipate them.

Implementation must not.

7. Recommended Technology Stack
Desktop

Tauri 2

Responsibilities:

application shell;
window management;
native menus where useful;
filesystem permissions;
process lifecycle;
backend sidecar lifecycle;
application updates later.

Tauri supports framework-agnostic web frontends and native capabilities, which suits the separation between UI and local Python services.

Frontend
React
TypeScript
Vite
React Router
TanStack Query
Zustand
Tailwind CSS
Lucide

Zustand is for transient UI state.

Server/application data belongs in TanStack Query and backend persistence.

Do not duplicate database entities into a large frontend global store.

Application backend
Python 3.12 target
FastAPI
Pydantic
SQLAlchemy 2
Alembic
SQLite
httpx
WebSockets

FastAPI provides native WebSocket handling and appropriate testing support for WebSocket endpoints.

Inference worker

Base runtime:

PyTorch
Diffusers
Transformers
Accelerate where useful
safetensors
Pillow
OpenCV where required
NumPy

Model-specific adapters may add controlled dependencies only through explicitly versioned runtime definitions.

Diffusers is particularly suitable as one foundation because its pipeline abstraction encapsulates multi-component diffusion systems while still allowing component replacement/customisation, and it natively supports adapter concepts such as LoRA and IP-Adapter for compatible pipelines.

Do not allow arbitrary Diffusers community pipeline Python to execute merely because a model directory requests it. Community pipelines can contain their own pipeline.py; Character Studio should require explicit adapter approval rather than dynamically trusting arbitrary pipeline code.

8. High-Level Architecture
┌──────────────────────────────────────────────┐
│              CHARACTER STUDIO                │
│                 Tauri Shell                  │
│                                              │
│                  React UI                    │
└──────────────────────┬───────────────────────┘
                       │
                 localhost HTTP
                 + WebSocket
                       │
┌──────────────────────▼───────────────────────┐
│          CHARACTER STUDIO BACKEND            │
│                                              │
│ Characters        Templates                  │
│ References        Presets                    │
│ Looks             Recipes                    │
│ Outfits           Models                     │
│ Assets            Jobs                       │
│ Settings          Runtime Manager            │
│ API                Database                  │
└──────────────────────┬───────────────────────┘
                       │
                  Worker IPC
                       │
┌──────────────────────▼───────────────────────┐
│              INFERENCE WORKER                │
│                                              │
│ Runtime Registry                             │
│ Model Registry                               │
│ Model Adapters                               │
│ Identity Adapters                            │
│ Recipe Executor                              │
│ GPU Memory Manager                           │
│ Sampling                                     │
│ Post-processing                              │
└──────────────────────┬───────────────────────┘
                       │
                       ▼
                     GPU
9. Process Isolation

This is mandatory.

The frontend must not own model processes.

The FastAPI backend must not perform GPU inference in its request process.

Inference occurs in a separate worker.

Benefits:

CUDA failure does not kill the application;
worker can be restarted;
loaded models have a controlled lifecycle;
backend stays responsive;
future multiple runtime environments are possible.

Required states:

OFFLINE
STARTING
READY
BUSY
RESTARTING
FAILED
STOPPING

The UI should always know worker state.

10. Runtime Architecture

Do not create one permanent Python environment that every new model is allowed to mutate.

Design for:

runtimes/
├── image-v1/
├── image-v2/       future
├── video-v1/       future
└── training-v1/    future

V1 may physically ship only:

image-v1

but database/model manifests must already reference a runtime_id.

Example:

{
  "runtime_id": "image-v1",
  "runtime_schema": 1
}

A model adapter must declare the compatible runtime.

11. Runtime Update Policy

Runtime changes are controlled application events.

Never run:

pip install --upgrade *

against the production environment.

Runtime release metadata should contain:

Runtime ID
Version
Python
PyTorch
CUDA support
Diffusers
Transformers
Additional pinned packages
Checksum
Compatible adapter versions

Future update workflow:

Download runtime
→ Verify
→ Install alongside existing runtime
→ Smoke test
→ Activate
→ Keep previous runtime for rollback

Do not overwrite a known-working runtime before validation.

12. Model Architecture

A model is a first-class database object.

It is not merely a file path.

Model Manifest

Minimum representation:

{
  "id": "model-uuid",
  "slug": "example-model",
  "name": "Example Model",
  "family": "flux",
  "role": "image_generation",
  "source": {},
  "version": "model-version",
  "runtime_id": "image-v1",
  "adapter_id": "flux_adapter",
  "files": [],
  "capabilities": [],
  "precision_variants": [],
  "requirements": {},
  "recommended_profiles": {},
  "license": {},
  "metadata": {}
}
13. Model Capabilities

Capabilities, not filenames, drive generation.

Initial vocabulary:

TEXT_TO_IMAGE
IMAGE_TO_IMAGE
IMAGE_EDIT
CHARACTER_REFERENCE
FACE_IDENTITY
MULTI_REFERENCE
POSE_REFERENCE
STYLE_REFERENCE
INPAINT
OUTPAINT
LORA
CONTROL
UPSCALE
BATCH

Future:

IMAGE_TO_VIDEO
TEXT_TO_VIDEO
CHARACTER_ANIMATION
AUDIO_CONDITIONING
LIPSYNC

Recipes declare requirements.

Models declare capabilities.

The resolver matches them.

14. Model Manager

Navigation:

Models

Primary sections:

Installed
Available
Imported
Shared
Runtime

Installed card example:

FLUX Kontext Dev


Character Reference · Image Editing


Installed
18.4 GB
FP8


Runtime
Image v1


Status
Ready

Actions:

Use
Details
Verify
Repair
Disable
Uninstall
Open Folder
15. Model Installation

Normal installation flow:

Select model
    ↓
Read manifest
    ↓
Check disk
    ↓
Check hardware
    ↓
Check runtime
    ↓
Download
    ↓
Checksum
    ↓
Register
    ↓
Smoke test
    ↓
Ready

Do not mark the model installed until validation succeeds.

16. Manual Model Import

Support:

Import Model

Flow:

select local directory/file;
inspect metadata;
attempt family detection;
calculate hash;
show likely compatibility;
ask user to select adapter if ambiguous;
register without moving file if desired.

Possible outcomes:

Compatible
Compatible with warnings
Unknown
Unsupported

Never pretend an unknown model is compatible.

17. Shared Model Storage

Support both:

Managed Storage
Shared Storage

Example:

D:\AI\Models

Character Studio should be capable of referencing rather than copying large models.

The database owns metadata.

The filesystem may remain external.

18. Model Adapter Interface

Conceptually:

class ModelAdapter(Protocol):
    adapter_id: str


    def capabilities(self) -> set[Capability]: ...
    def inspect_model(self, path) -> ModelInspection: ...
    def validate(self, model) -> ValidationResult: ...
    def load(self, model, options) -> LoadedModel: ...
    def unload(self) -> None: ...
    def estimate_memory(self, request) -> MemoryEstimate: ...
    def generate(self, request, context) -> GenerationResult: ...

Do not expose Diffusers pipeline objects to application services.

The adapter owns model-specific implementation.

19. Identity Adapter Interface

Identity must remain separate from base generation.

class IdentityAdapter(Protocol):
    identity_id: str


    def capabilities(self) -> set[Capability]: ...
    def supports(self, model) -> bool: ...
    def prepare_identity(self, references, options): ...
    def apply(self, generation_context): ...

Potential implementations later:

KontextIdentityAdapter
PuLIDIdentityAdapter
IPAdapterIdentityAdapter
LoRAIdentityAdapter

Do not hardcode the Character service directly against one identity technology.

20. Capability Resolver

Input:

{
  "recipe": "character_scene",
  "character_id": "...",
  "references": true,
  "identity_strength": "strong"
}

Recipe might require:

IMAGE_GENERATION
CHARACTER_REFERENCE

Resolver process:

Recipe
  ↓
Required capabilities
  ↓
Installed compatible model adapters
  ↓
Identity compatibility
  ↓
Hardware compatibility
  ↓
User override?
  ↓
Best available pipeline

Default:

Model: Auto

The technical model is not the main creative choice.

21. Model Routing

For each candidate model score:

required capabilities;
preferred capabilities;
recipe recommendation;
user preferred model;
character preference;
available VRAM;
quality profile;
previous successful compatibility;
availability.

Routing must be deterministic.

Do not ask an LLM to choose inference infrastructure.

22. Character Data Model

Core Character entity:

id
name
slug
description
status
created_at
updated_at


canonical_revision_id
default_look_id
default_outfit_id
preferred_recipe_settings
thumbnail_asset_id
23. Character Identity

A Character does not equal a single image.

Identity consists of curated references.

Reference roles:

PRIMARY_FACE
FACE_FRONT
FACE_LEFT_3Q
FACE_RIGHT_3Q
PROFILE
FULL_BODY
BODY_REFERENCE
EXPRESSION
GENERAL

Each reference contains:

asset_id
character_id
revision_id
reference_role
approval_state
priority
notes
created_at
24. Identity versus Appearance

Maintain a clear domain distinction.

Identity

Should normally remain stable:

facial structure;
feature relationships;
eye shape;
nose;
jaw;
general body proportions;
distinctive permanent features.
Appearance

May change:

hair;
make-up;
outfit;
accessories;
pose;
expression;
setting;
photography;
lighting.

The database and UI should reinforce this distinction.

25. Character Revisions

Identity is versioned.

Character
 ├─ Revision 1
 ├─ Revision 2
 ├─ Revision 3
 └─ Revision 4 ← active

A revision records:

reference set
canonical prompt data
identity configuration
identity provider preferences
created_at
change note

Changing canonical references creates a new revision rather than destructively rewriting history.

Provide:

Restore Revision
Compare References
26. Looks

A Look describes presentation without redefining identity.

Example:

EMYRA
 ├── Canonical
 ├── Album Era
 ├── Stage
 ├── Casual
 └── Editorial

Look fields may include:

name
description
hair
makeup
styling_notes
reference_assets
prompt_fragments
negative_constraints
default_outfit_id
27. Outfits

Outfits are reusable character-owned or global entities.

name
description
reference_assets
prompt_fragments
negative_constraints
tags

Examples:

Black Stage Outfit
Casual Streetwear
Press Shoot
Winter Coat
Formal

Outfits must be independent of identity.

28. Character Lock

User-facing control:

Loose
Balanced
Strong
Maximum
Custom

These are high-level semantic presets.

They map internally to provider-specific parameters.

Example:

Strong
→ reference weighting
→ identity adapter strength
→ edit denoise limitation
→ reference selection

Never claim numerical identity certainty from these labels.

29. Character Creation

There are two V1 entry paths.

Import Character

User supplies existing images.

Flow:

New Character
→ Name
→ Add references
→ classify references
→ choose primary
→ optional description
→ Create
Generate Character

Create candidate identity.

Flow:

Describe character
→ choose starting template
→ generate candidates
→ choose preferred candidate
→ generate reference views
→ approve references
→ create Character Revision 1

The second route may initially be simpler than a complete automated turnaround pipeline.

30. Character Reference Quality Indicator

Provide a completeness indicator, not a scientific identity score.

Example:

REFERENCE COVERAGE


Primary face       ✓
Front              ✓
Three-quarter      ✓
Profile            ○
Full body          ✓


Coverage
80%

This measures reference-set completeness only.

Do not present it as biometric certainty.

31. Templates

Templates define what the user wants to create.

Built-in categories:

Portrait
Character Design
Photography
Music
Fashion
Cinematic
Social
Illustration

Example templates:

Portrait
Classic Portrait
Editorial Portrait
Beauty Close-Up
Environmental Portrait
Hard Flash Portrait
Studio Portrait
Character
Full Body
Character Sheet
Expression Sheet
Pose Sheet
Reference Portrait
Music
Single Cover
Album Cover
Press Shot
Stage Performance
Backstage Portrait
Music Magazine
Cinematic
Film Still
Close-Up
Medium Shot
Wide Shot
Low Angle
Night Exterior
32. Presets

Presets define how a creation should look or behave.

Categories:

Camera
85mm Portrait
50mm Natural
35mm Environmental
Wide Cinematic
Telephoto
Low Angle
Documentary
Lighting
Soft Window
Studio Softbox
Hard Flash
Beauty Dish
Overcast
Golden Hour
Tungsten Interior
Stage Lighting
Dramatic Side Light
Photography / Style
35mm Film
90s Editorial
Disposable Camera
Studio Fashion
Music Press
Paparazzi
Polaroid
Clean Digital
Composition
Close-up
Head and Shoulders
Medium
Three-quarter
Full Body
Wide
Centred
Off-centre
Identity
Loose
Balanced
Strong
Maximum
Quality
Fast
Balanced
High Quality
Low VRAM
33. Preset Stacking

Compatible presets can stack.

Example:

Editorial Portrait
+
85mm
+
Hard Flash
+
90s Editorial
+
Strong Identity

Frontend displays compact removable chips.

[Editorial] [85mm] [Hard Flash] [90s Editorial] [+]
34. Preset Conflict Rules

Presets belong to conflict groups.

Example:

camera.lens → one active
composition.shot → one active
quality → one active
identity → one active

Multiple compatible style modifiers may coexist.

Selecting an incompatible preset replaces the existing preset automatically.

Do not display unnecessary error dialogs.

35. Custom Presets

Users can:

Duplicate
Rename
Edit
Favourite
Delete

Built-in presets are immutable.

Editing a built-in preset creates a user copy.

36. Collections

Collections organise creative resources.

Examples:

Album Artwork
Press Photography
EMYRA Album
Cassidy Era
90s Photography
Christmas
Character References

Collections may contain:

templates;
presets;
generated assets.

Do not create copies of assets merely to place them in a Collection.

Use relational membership.

37. Recipes

Recipes are Character Studio's replacement for exposed workflow graphs.

A recipe defines how Character Studio performs a task.

Example:

Character Portrait

Internal conceptual stages:

Resolve character
→ resolve identity references
→ resolve presets
→ choose model
→ load model
→ build conditioning
→ generate
→ decode
→ post-process
→ save
→ build generation manifest
38. Recipe Definition

Do not immediately build a generic visual programming language.

A recipe can initially be a declarative JSON/YAML definition plus registered executor implementation.

Example conceptual schema:

{
  "id": "character_portrait",
  "version": 1,
  "label": "Character Portrait",
  "requires": [
    "TEXT_TO_IMAGE",
    "CHARACTER_REFERENCE"
  ],
  "prefers": [
    "MULTI_REFERENCE"
  ],
  "supported_inputs": [
    "character",
    "prompt",
    "look",
    "outfit",
    "style_reference"
  ],
  "executor": "character_portrait_v1"
}
39. Recipe Versioning

Every generation manifest records:

recipe_id
recipe_version

Changing recipe behaviour requires a new version.

Historical generations remain associated with the version that created them.

40. Template versus Preset versus Recipe

This distinction must remain clear throughout the codebase.

TEMPLATE
What are we creating?


PRESET
What creative treatment are we applying?


RECIPE
How does Character Studio technically make it?

Example:

Template
Editorial Portrait


Presets
85mm + Hard Flash + 90s Editorial


Recipe
character_portrait v2

Do not combine these into one generic WorkflowPreset table.

41. Natural-Language Creation

The main Create page should allow:

Describe what you'd like to create...

Natural-language input is treated as creative intent.

V1 does not require an LLM.

Prompt assembly can initially be deterministic:

user description
+ template prompt fragments
+ character identity descriptors
+ look
+ outfit
+ presets
+ recipe requirements

A future local LLM may improve or interpret prompts.

Keep that behind an abstraction.

42. Prompt Architecture

Do not concatenate random strings throughout React.

Create:

PromptComposer

Responsibilities:

Character context
Template context
Preset context
Look
Outfit
User prompt
Negative constraints
Model-specific prompt adaptation

Return structured result:

positive_prompt
negative_prompt
structured_attributes
provenance

The model adapter may transform this into model-specific conditioning.

43. Generation Request

Canonical internal request:

{
  "character_id": "...",
  "character_revision_id": "...",


  "template_id": "...",
  "recipe_id": "...",


  "look_id": null,
  "outfit_id": null,


  "prompt": "...",


  "preset_ids": [],


  "references": [],


  "aspect_ratio": "4:5",
  "quality_profile": "balanced",
  "identity_lock": "strong",


  "seed": null,


  "advanced": {}
}

This request belongs to the application layer.

Do not expose Diffusers-specific argument names as the canonical API model.

44. Advanced Generation Options

Collapsed by default.

Possible fields:

Model
Identity Provider
Seed
Steps
Guidance
Sampler
Scheduler
Width
Height
Denoise
Precision
LoRA stack
Identity strength
Reference weights

Only expose a field if the currently resolved adapter actually supports it.

Do not render a fake universal CFG control for models where CFG semantics do not apply.

45. Generation Queue

Jobs are persisted.

Do not make queue state purely in memory.

Job statuses
QUEUED
PREPARING
DOWNLOADING
LOADING_MODEL
ENCODING
GENERATING
DECODING
POST_PROCESSING
SAVING
COMPLETED
FAILED
CANCELLING
CANCELLED
46. Job Schema
id
job_type
status
priority
created_at
started_at
completed_at


character_id
generation_request_json


recipe_id
recipe_version


resolved_model_id
resolved_runtime_id


progress
progress_stage
error_code
error_message


result_asset_ids
47. Queue Features

V1:

cancel;
retry;
duplicate;
remove queued;
move before/after where safe;
open result;
reveal generation settings.

Future:

scheduled execution;
pause after current;
batch priorities.
48. WebSocket Events

Frontend receives real-time events from backend.

Suggested endpoint:

/ws/events

Event types:

worker.status
job.created
job.updated
job.progress
job.completed
job.failed


model.install.progress
model.status


runtime.status


asset.created
character.updated

FastAPI's WebSocket support makes this pattern straightforward, and the design mirrors the useful progress/queue event model exposed by systems such as ComfyUI without reproducing its node workflow interface.

49. GPU Memory Manager

The worker owns model lifecycle.

Implement:

GPUMemoryManager

Responsibilities:

hardware detection;
available VRAM;
loaded component registry;
memory estimate;
unload policy;
precision policy;
optional CPU offload;
cache emptying;
OOM recovery.
50. Performance Profiles

User-facing:

Fast
Balanced
High Quality
Low VRAM
Custom

These are semantic.

Internal adapter may map them to:

precision;
model variant;
steps;
offload;
VAE tiling;
attention implementation;
dimensions.

Default:

Balanced
51. OOM Behaviour

CUDA OOM must be handled gracefully.

Do not crash the application.

Suggested sequence:

Generation hits OOM
    ↓
worker catches failure
    ↓
job becomes recoverable failure
    ↓
worker clears model/cache
    ↓
UI offers:
Retry Low VRAM
Retry Smaller
Open Advanced
Cancel

Do not automatically reduce quality and silently return a different result.

52. Generation Manifest

Every completed asset must record its provenance.

Example:

{
  "schema": 1,


  "character": {
    "id": "...",
    "revision": 4
  },


  "template": {
    "id": "editorial_portrait"
  },


  "recipe": {
    "id": "character_portrait",
    "version": 2
  },


  "model": {
    "id": "...",
    "hash": "..."
  },


  "runtime": {
    "id": "image-v1",
    "version": "..."
  },


  "identity": {
    "adapter": "...",
    "references": []
  },


  "prompt": {
    "user": "...",
    "resolved": "..."
  },


  "presets": [],


  "parameters": {},


  "seed": 123456,


  "created_at": "..."
}
53. Regenerate

An asset detail page must support:

Regenerate

Two variants:

Same Settings
Variation

Same Settings:

same seed where possible;
same recipe version;
same model hash;
same character revision.

Variation:

same settings;
new random seed.

If required model/runtime is missing, explain why exact regeneration is unavailable.

54. Asset Library

Navigation:

Library

Views:

All
Approved
Rejected
References
Characters
Recent
Favourites

Filters:

Character
Template
Model
Date
Status
Aspect ratio
Collection
55. Asset States

Use:

UNREVIEWED
APPROVED
REJECTED
REFERENCE
FAVOURITE

These should not be mutually exclusive except where logically required.

Example:

asset may be Approved + Favourite;
Reference implies Approved;
Rejected cannot be Reference.
56. Asset Actions
Keep
Reject
Favourite
Promote to Reference
Add to Look
Add to Outfit
Use as Reference
Use to Create
Regenerate
Reveal Settings
Open File
Delete
57. Promote to Reference

Promoting a generated image to canonical identity reference must be explicit.

Flow:

Promote to Identity Reference
    ↓
Choose reference role
    ↓
Create new character revision?
    ↓
Confirm

If canonical set changes:

create a new revision.

Do not mutate active historical revision.

58. Database

SQLite is sufficient for V1.

Enable:

WAL
foreign_keys = ON

Use:

SQLAlchemy 2
Alembic
UUID primary keys
UTC timestamps
59. Primary Tables

Suggested initial schema:

characters
character_revisions
character_reference_memberships


looks
look_assets


outfits
outfit_assets


assets
asset_files
generation_manifests


templates
template_presets


presets
preset_conflicts


collections
collection_items


recipes
recipe_versions


models
model_files
model_capabilities
model_installations


runtimes


jobs
job_events


settings

Do not unnecessarily normalise immutable generation manifest content. JSON is appropriate for captured provenance snapshots.

60. Asset Storage

Suggested user data root:

CharacterStudio/
├── database/
│   └── character_studio.sqlite
│
├── characters/
│
├── media/
│   ├── originals/
│   ├── generated/
│   ├── derivatives/
│   ├── thumbnails/
│   └── temp/
│
├── models/
│   ├── managed/
│   └── manifests/
│
├── runtimes/
│
├── recipes/
│
├── templates/
│
├── cache/
│
├── logs/
│
└── backups/

Do not use character names as authoritative filesystem identity.

Use UUIDs.

Names may change.

61. File Import

Imported files must not be referenced from temporary upload locations.

Support:

Copy into library
Reference original file

Default for identity references:

copy into Character Studio library.

This protects canonical character identity from a user later moving an external JPEG.

62. Local API

Bind only to:

127.0.0.1

by default.

Dynamic port recommended.

Tauri launches backend, receives selected port/token and gives connection details to frontend securely.

63. API Groups

Suggested:

/api/v1/system
/api/v1/characters
/api/v1/assets
/api/v1/generations
/api/v1/jobs
/api/v1/templates
/api/v1/presets
/api/v1/recipes
/api/v1/models
/api/v1/runtimes
/api/v1/settings
64. Character API

Examples:

GET    /characters
POST   /characters


GET    /characters/{id}
PATCH  /characters/{id}
DELETE /characters/{id}


GET    /characters/{id}/revisions
POST   /characters/{id}/revisions


GET    /characters/{id}/references
POST   /characters/{id}/references


GET    /characters/{id}/looks
GET    /characters/{id}/outfits
65. Generation API
POST /generations
GET  /generations/{job_id}


POST /generations/{job_id}/cancel
POST /generations/{job_id}/retry
POST /generations/{job_id}/duplicate

Return a job immediately.

Never block HTTP for the full inference duration.

66. Social AI Studio Integration Contract

Social AI Studio should eventually need only:

GET /characters
GET /characters/{id}


GET /templates?category=social


POST /generations
GET /jobs/{id}

Example Social AI Studio request:

{
  "character_id": "...",
  "template": "social_portrait",
  "prompt": "Backstage before tonight's show",
  "aspect_ratio": "4:5",
  "identity_lock": "strong"
}

Character Studio handles:

model;
identity adapter;
references;
recipe;
runtime.

Social AI Studio must not need to know those internals.

67. Optional ComfyUI Provider

ComfyUI remains optional.

Architecture:

GenerationProvider
├── NativeGenerationProvider
└── ComfyUIGenerationProvider

Native is default.

ComfyUI provider is explicitly marked:

Experimental

Official ComfyUI supports programmatic workflow submission plus WebSocket progress monitoring, so it can later function as a compatibility provider without becoming Character Studio's core execution architecture.

68. ComfyUI Restrictions

Do not:

make ComfyUI required for startup;
embed node IDs into domain objects;
make ComfyUI workflow JSON the Character Studio Recipe format;
install nodes automatically;
modify the user's ComfyUI installation;
assume localhost:8188 always exists.

Character Studio merely talks to it through an adapter if configured.

69. UX Philosophy

Character Studio must be more visual and spacious than Social AI Studio.

The applications belong to the same family but serve different modes of work.

Social AI Studio
= production workstation


Character Studio
= premium creative gallery/studio

Character Studio should use:

larger imagery;
generous whitespace;
visual cards;
strong typography;
low UI chrome;
clean panels;
visual discovery;
natural-language entry.

It should not look like:

Gradio;
A1111;
a settings dashboard;
a developer console;
a node editor.
70. Visual Style Direction

Use:

dark neutral foundation;
charcoal/slate surfaces;
warm-white text;
restrained desaturated accent;
image-led cards;
low-contrast borders;
subtle depth;
moderate radii;
soft transitions.

Avoid:

neon cyan;
purple AI gradients everywhere;
glowing edges;
glassmorphism overload;
cyberpunk;
HUD graphics;
excessive pills;
dozens of status boxes;
giant technical tables on Home/Create.

User-created imagery should provide most of the screen's colour.

71. Navigation

Primary:

Home
Characters
Create
Templates
Library

Secondary:

Models
Jobs
Settings

Future:

Video
Training

Do not expose future empty sections in V1.

72. Home Screen

Home is creation/discovery oriented.

Target:

CHARACTER STUDIO


Good evening


What would you like to create?


┌────────────────────────────────────────────────────────────┐
│ Describe a scene, portrait, outfit or idea...             │
│                                                            │
│ Character   Template   Aspect                 Generate →   │
└────────────────────────────────────────────────────────────┘




YOUR CHARACTERS


[ EMYRA ]   [ Cassidy ]   [ Heidi ]   [ + New ]




START WITH A TEMPLATE


[ Editorial ] [ Album Art ] [ Portrait ] [ Stage ]




RECENT CREATIONS


[ image ][ image ][ image ][ image ][ image ]

No technical health dashboard should dominate this page.

73. Character Cards

Large visual cards.

Show:

portrait
name
number of references
recent activity

Do not show model/checkpoint by default.

Example:

EMYRA
12 references · 5 looks
74. Character Workspace

Opening a character:

EMYRA


[large canonical portrait]


Identity
12 References
Revision 4


[Create with EMYRA]




CREATE


[ Portrait ]
[ New Scene ]
[ Outfit ]
[ Character Sheet ]




LOOKS


[ Canonical ]
[ Album Era ]
[ Stage ]
[ Editorial ]




OUTFITS


[ Default ]
[ Black Stage ]
[ Casual ]




RECENT


[ ][ ][ ][ ][ ]

Tabs may include:

Overview
Identity
Looks
Outfits
Creations
75. Identity Page

This is more structured.

IDENTITY REFERENCES


Primary
[ large image ]


Face
[ ][ ][ ]


Profile
[ ]


Full Body
[ ][ ]




REFERENCE COVERAGE
80%




IDENTITY REVISION
Revision 4


[View History]

Allow drag reorder / priority where meaningful.

76. Create Screen

The flagship screen.

CREATE


Character
[ EMYRA ▼ ]


┌────────────────────────────────────────────────────────────┐
│ Standing outside a London venue after a show...           │
│                                                            │
└────────────────────────────────────────────────────────────┘


[+ Reference]


[ Editorial Portrait ] [85mm] [Hard Flash] [Strong Identity]




Templates
[ Editorial ][ Stage ][ Album Art ][ Full Body ]




                        [ Generate ]

Generated outputs occupy a large gallery/result region.

77. Creation Inspector

Right drawer or side inspector for optional controls:

CHARACTER
EMYRA


LOOK
Album Era


OUTFIT
Black Stage


ASPECT
4:5


IDENTITY
Strong


QUALITY
Balanced


ADVANCED ▸

Do not make this panel visually dominate the prompt/result area.

78. Advanced Drawer

Collapsed initially.

Expose only compatible controls.

Example:

Model
Auto


Seed
Random


Steps
28


Resolution
1024 × 1280


LoRA
None


Identity provider
Auto


Runtime
Automatic

Include:

Reset to Automatic
79. Templates Screen

Image-driven discovery grid.

Header:

Templates


Search templates...


All | Portrait | Character | Music | Fashion | Cinematic

Sections:

Featured
Recently Used
Favourites
Character Development
Music
Photography

Template card:

[large example image]


Editorial Portrait
Soft studio · Portrait
80. Template Detail
EDITORIAL PORTRAIT


[large preview]


Create polished editorial portraits with...

Controls:

Use Template
Favourite
Duplicate

Show suggested preset combinations.

Do not display implementation recipe prominently.

Recipe information may appear under:

Technical Details
81. Save as Template

Available after successful generation.

Dialog:

SAVE AS TEMPLATE


Name
Cassidy 90s Press Shot


Category
Music


Thumbnail
[selected generation]


Include


☑ Composition
☑ Camera
☑ Lighting
☑ Style
☑ Aspect ratio
☑ Quality


Character


○ Any Character
● Current Character


[Save]

Do not include seed by default.

82. Library Screen

Primarily masonry/grid image view.

Toolbar:

Search
Character
Type
Status
Template
Date

Thumbnail cards should be low chrome.

Hover actions:

Favourite
More

Double-click/open shows Asset Detail.

83. Asset Detail

Large image.

Side panel:

Character
EMYRA


Template
Editorial Portrait


Created
14 Aug 2026


Status
Approved


[Create Variation]
[Use as Reference]
[Promote to Identity]

Expandable:

Generation Details

contains:

prompt;
presets;
model;
seed;
recipe;
runtime.
84. Models Screen

Models can be more technical because the user intentionally navigated there.

Still avoid raw developer-console aesthetics.

Sections:

Installed
Available
Imported
Runtime
Storage

Each model receives a clean product card.

85. Model Detail

Show:

Name


Capabilities
Character Reference
Image Editing
Text to Image


Installed Variant
FP8


Storage
18.4 GB


Recommended VRAM
...


Runtime
Image v1


Status
Ready

Actions:

Verify
Repair
Change Variant
Open Folder
Uninstall
86. Jobs Screen

Queue-oriented.

RUNNING


EMYRA — Editorial Portrait
████████████████░░ 82%
Generating · Step 23 / 28


WAITING


Cassidy — Album Artwork


COMPLETED


...

Provide:

Cancel
Retry
Duplicate
Open
87. Settings

Categories:

General
Storage
Generation
Models
GPU & Performance
Integrations
Advanced
About

Technical settings belong here rather than scattered through ordinary creation flows.

88. GPU Settings

Example:

GPU


NVIDIA ...
VRAM ...


Memory Management
Automatic


Default Quality
Balanced


Unload idle models
After 5 minutes


Model cache
Enabled

Advanced:

Force precision
CPU offload
VAE tiling

Only expose if runtime supports them.

89. Status Area

Character Studio should not have a large permanent hardware status panel.

A compact footer/status action is enough:

● Ready   GPU 8.4 / 16 GB   Jobs 1

Clicking opens detailed Runtime Status.

Keep creative content primary.

90. Empty States

Empty states should guide creation visually.

Example Characters:

Create your first character


Build a reusable identity from existing references
or generate a new character.


[Create Character]

Templates and example imagery may be shown.

Avoid generic illustration-heavy SaaS empty states.

91. Interaction Design

Use:

100–180 ms

for common UI transitions.

No:

bouncing;
spring-heavy movement;
glowing hover;
dramatic scale-up.

Cards may gently elevate/brighten on hover.

92. Accessibility

Implement:

keyboard navigation;
visible focus;
semantic labels;
adequate text contrast;
screen-reader button labels;
no colour-only statuses;
reduced-motion support.

Image cards must support keyboard selection.

93. Error Architecture

Never expose raw Python tracebacks as primary UX.

Backend returns structured errors:

{
  "code": "MODEL_MISSING_FILE",
  "message": "The model installation is incomplete.",
  "details": {},
  "recoverable": true,
  "actions": ["VERIFY", "REPAIR"]
}

UI:

Model needs repair


One or more required files are missing.


[Repair]
[View Details]

Technical traceback can live under:

Diagnostics
94. Error Categories

Define stable codes for:

MODEL_*
RUNTIME_*
GPU_*
JOB_*
ASSET_*
CHARACTER_*
REFERENCE_*
STORAGE_*
API_*
UNKNOWN_*

Do not parse human-readable messages to determine program behaviour.

95. Logging

Structured application logs.

Separate:

app.log
backend.log
worker.log

Never log:

full binary image data;
credentials;
unnecessary personal metadata.

Generation prompt logging may remain local but should be configurable.

96. Crash Recovery

On startup:

identify jobs left in running state;
mark interrupted;
verify worker;
verify database;
clear stale temp files safely;
present recoverable jobs.

Do not automatically rerun interrupted jobs.

Offer:

Retry
Discard
97. Model Repair

Repair must:

compare expected manifest;
verify file existence;
verify hashes where available;
redownload only invalid/missing files where possible;
rerun validation.

Do not destroy valid external/shared model data.

98. Security

Backend:

127.0.0.1 only

Do not bind:

0.0.0.0

unless explicitly enabled in a future remote mode.

Use a session token between desktop and local API if practical.

Do not automatically expose inference services to LAN.

99. Remote Code

Character Studio native mode must not automatically execute arbitrary code from model repositories.

This is an important security and reliability boundary.

Prefer:

known model formats;
known adapters;
safetensors;
explicit manifest support.

Any future unsupported/custom-code mode must carry clear isolation and security treatment.

100. Repository Structure

Recommended monorepo:

character-studio/
│
├── apps/
│   ├── desktop/
│   │   ├── src/
│   │   ├── src-tauri/
│   │   └── ...
│   │
│   └── backend/
│       ├── app/
│       │   ├── api/
│       │   ├── core/
│       │   ├── db/
│       │   ├── models/
│       │   ├── schemas/
│       │   ├── services/
│       │   ├── repositories/
│       │   ├── integrations/
│       │   └── main.py
│       │
│       └── tests/
│
├── worker/
│   ├── character_worker/
│   │   ├── adapters/
│   │   │   ├── models/
│   │   │   └── identity/
│   │   ├── recipes/
│   │   ├── runtime/
│   │   ├── memory/
│   │   ├── events/
│   │   └── main.py
│   │
│   └── tests/
│
├── packages/
│   ├── contracts/
│   └── ui/
│
├── resources/
│   ├── recipes/
│   ├── templates/
│   ├── presets/
│   ├── model_manifests/
│   └── runtime_manifests/
│
├── scripts/
├── docs/
├── tests/
└── README.md
101. Backend Service Structure
services/
├── character_service.py
├── character_revision_service.py
├── reference_service.py
├── look_service.py
├── outfit_service.py
├── asset_service.py
├── template_service.py
├── preset_service.py
├── recipe_service.py
├── model_service.py
├── model_install_service.py
├── runtime_service.py
├── generation_service.py
├── job_service.py
└── storage_service.py

Keep business rules out of API route handlers.

102. Worker Structure
worker/
├── adapters/
├── capabilities/
├── recipes/
├── model_registry.py
├── identity_registry.py
├── recipe_executor.py
├── request_resolver.py
├── gpu_memory_manager.py
├── worker_state.py
└── worker_server.py

Model-specific hacks belong in adapters.

They must not leak into generic generation services.

103. Frontend Structure

Suggested:

src/
├── app/
├── routes/
├── components/
├── features/
│   ├── home/
│   ├── characters/
│   ├── create/
│   ├── templates/
│   ├── library/
│   ├── models/
│   ├── jobs/
│   └── settings/
├── api/
├── stores/
├── hooks/
├── lib/
├── styles/
└── types/

Use feature ownership.

Do not create one enormous components/ directory containing the entire application.

104. Core UI Components

Create reusable primitives:

AppShell
Navigation
PageHeader


ImageCard
CharacterCard
TemplateCard
PresetCard
AssetCard


PromptComposer
CharacterPicker
ReferencePicker
PresetChip
PresetBrowser


GenerationGallery
GenerationInspector
AdvancedGenerationDrawer


ModelCard
JobCard
RuntimeStatus


Dialog
Drawer
Popover
Tooltip
Toast
EmptyState
Skeleton
ProgressBar
105. Testing Strategy
Backend

Test:

CRUD;
character revisions;
reference promotion;
preset conflicts;
recipe resolution;
model capability matching;
job transitions;
storage behaviour;
API errors.
Worker

Test with mocks:

adapter resolution;
capability matching;
model load/unload;
OOM recovery;
cancelled jobs;
manifest generation.

Include at least one lightweight integration model/mock pipeline so CI does not require a 20 GB model.

Frontend

Test:

core interactions;
preset replacement;
generation submission;
queue progress;
error recovery;
character revision workflows.
End-to-end

At least:

Create character
→ add reference
→ generate
→ job completes
→ asset appears
→ approve
→ promote to reference
106. Mock Provider

Mandatory.

Create:

MockGenerationProvider

It should return deterministic placeholder images/jobs.

This allows UI/backend work without loading a real GPU model.

Do not make developers run full inference merely to test navigation.

107. Development Modes

Support:

mock
native
comfyui    future/optional

Environment configuration selects provider.

Mock should remain maintained permanently for tests.

108. Migrations

Database schema is managed exclusively by Alembic.

No:

CREATE TABLE IF NOT EXISTS

scattered throughout services.

Every schema change receives a migration.

109. Configuration

Separate:

Application Settings
User Settings
Runtime Settings
Developer Settings

Do not make environment variables the user's primary settings mechanism.

Environment variables are acceptable for development/diagnostics.

110. First Vertical Slice

This is Codex's first meaningful target.

Build:

Launch Character Studio
        ↓
Home
        ↓
Create Character
        ↓
Name character
        ↓
Import one identity image
        ↓
Character appears in library
        ↓
Open Create
        ↓
Choose Character Portrait
        ↓
Enter prompt
        ↓
Submit generation
        ↓
Mock worker initially
        ↓
Queue progress
        ↓
Result appears
        ↓
Approve result
        ↓
Generation manifest saved

Only after this works cleanly should real model inference be introduced.

111. Phase 0 — Foundation

Status: Implemented incrementally; the mock vertical slice and native-runtime foundation contracts are active.

Deliver:

monorepo;
Tauri shell;
React/Vite;
FastAPI;
SQLite;
SQLAlchemy;
Alembic;
localhost communication;
WebSocket;
process launch/shutdown;
logging;
testing infrastructure.

Acceptance:

Desktop launches backend automatically.
Frontend reports API ready.
WebSocket events work.
Closing app shuts services down cleanly.
112. Phase 1 — Application Shell

Build:

navigation;
Home;
Characters;
Create;
Templates;
Library;
Models;
Jobs;
Settings;
shared UI tokens/components.

Use mock data initially.

Acceptance:

all core navigation works;
visual language is consistent;
no Gradio-like control layout;
desktop resize behaves correctly.
113. Phase 2 — Character Domain

Implement:

Character;
references;
revisions;
Looks;
Outfits;
persistence;
import;
image thumbnails.

Acceptance:

Create character.
Add references.
Select primary.
Create revision.
Restore revision.
Create Look.
Create Outfit.
114. Phase 3 — Templates and Presets

Implement:

templates;
preset categories;
preset stacking;
conflict groups;
favourites;
custom templates;
Collections.

Acceptance:

Select template.
Stack compatible presets.
Conflicting preset replaces earlier selection.
Save user template.
Reload and reuse it.
115. Phase 4 — Jobs + Mock Generation

Implement:

generation request;
job database;
worker protocol;
mock worker;
progress events;
gallery result;
manifest.

Acceptance:

Submit.
See queue.
See progress.
Cancel.
Retry.
Receive image.
Manifest persists.

This is the first complete product vertical slice.

116. Phase 5 — Native Runtime Foundation

Implement:

worker runtime;
hardware detection;
CUDA detection;
runtime manifest;
model registry;
model adapter protocol;
identity adapter protocol;
GPU manager.

Do not immediately add multiple models.

Acceptance:

Worker starts.
GPU recognised.
Runtime reports status.
Dummy adapter loads/unloads.
Memory events reach UI.
117. Phase 6 — First Real Generation Adapter

Choose one supported image model path based on current compatibility/testing when implementation begins.

Do not prematurely hardcode the entire application to today's preferred model.

Build:

model manifest;
download/import;
validation;
load/unload;
generation;
seed;
dimensions;
output capture.

Diffusers' DiffusionPipeline and local pipeline loading provide a practical foundation, but Character Studio's adapter boundary must prevent the rest of the application from depending directly on Diffusers implementation details.

Acceptance:

Install/import supported model.
Verify it.
Generate real image.
Save output.
Regenerate with same seed.
Unload cleanly.
118. Phase 7 — First Identity Pipeline

Implement one robust identity/reference path.

Requirements:

one or more references;
Character Lock mapping;
character revision selection;
identity metadata in manifest;
comparison workflow through user review.

Acceptance:

Select Character.
Generate new portrait.
Identity reference conditioning is active.
User can approve/reject.
Approved output can become new reference revision.

Do not implement automatic biometric pass/fail in this phase.

119. Phase 8 — Model Manager

Build polished:

Installed;
Available;
Import;
external storage;
verify;
repair;
uninstall;
model details;
runtime compatibility.

Acceptance:

Broken installation can be detected.
Repair works.
Unsupported model is not falsely marked valid.
External model may be referenced without copy.
120. Phase 9 — Advanced Controls

Add:

model override;
seed;
supported sampler/scheduler;
steps;
LoRA;
dimensions;
reference strength;
performance mode.

Only expose applicable controls.

Acceptance:

Advanced is collapsed by default;
ordinary workflow remains simple;
reset to Auto works.
121. Phase 10 — Character Production Recipes

Expand:

Full Body
Character Scene
Expression Set
Character Sheet
Image Variation

Avoid adding ten mediocre recipes simultaneously.

Implement and test sequentially.

122. Phase 11 — Polish

Focus on:

installer;
first-run;
model setup;
errors;
repair;
performance;
galleries;
keyboard;
loading states;
crash recovery;
thumbnails;
disk cleanup;
documentation.

At this stage it should feel like a real desktop application.

123. Post-V1 Roadmap

Potential later phases:

Image editing
mask editor;
inpainting;
outfit editing;
hair editing;
background replacement.
Local AI assistance
prompt expansion;
template recommendations;
natural-language parameter interpretation.
Training
Character LoRA;
dataset preparation;
captioning;
training worker;
model comparison.
Video
image-to-video;
character animation;
shot continuation;
character reference video.
Automated consistency analysis
reference similarity;
duplicate detection;
optional identity-drift warnings.
Social AI Studio
discover Character Studio service;
browse characters;
generate media;
return assets.
124. Codex Implementation Rules

Codex must follow these rules throughout development.

Rule 1

Inspect existing code before adding parallel architecture.

Do not duplicate services/components because implementation exists under another name.

Rule 2

Implement vertically.

Prefer one feature working end-to-end over ten partial subsystems.

Rule 3

Do not redesign agreed architecture without documenting why.

If technical constraints require deviation:

explain;
propose change;
preserve intent.
Rule 4

Do not put inference into React, Tauri commands or FastAPI request handlers.

GPU work belongs to the worker.

Rule 5

Do not introduce Gradio or Streamlit.

Rule 6

Do not introduce a node graph.

Rule 7

Do not allow arbitrary custom-node/plugin dependencies.

Rule 8

Do not hardcode a single model family throughout the application.

Model-specific logic belongs in adapters.

Rule 9

Do not hardcode model filenames as capabilities.

Use manifests and adapters.

Rule 10

Do not expose every technical parameter simply because the backend supports it.

Primary UX remains creative.

Rule 11

Never silently change model, identity mode or quality after a generation request.

If recovery changes output semantics, ask the user.

Rule 12

Never silently promote generations to canonical identity references.

Rule 13

Every generation gets a manifest.

Rule 14

Every identity-set mutation creates or updates an explicit revision workflow.

Rule 15

Keep templates, presets and recipes distinct.

Rule 16

Use migrations.

Rule 17

Use structured error codes.

Rule 18

Make mock generation a permanent supported development mode.

Rule 19

Keep UI responsive while generation occurs.

Rule 20

User-created imagery should provide visual richness; the application chrome should remain restrained.

125. Decisions Codex Must Not Make Autonomously

Stop and request a product decision before:

changing the desktop framework;
replacing FastAPI;
embedding inference in the backend;
adopting a new database engine;
enabling arbitrary plugins;
introducing cloud inference;
adding telemetry;
uploading user images;
changing privacy boundaries;
changing Character identity semantics;
introducing automatic model training;
adding user accounts;
making ComfyUI mandatory.

Routine implementation choices do not require approval.

126. Definition of V1 Success

Character Studio V1 succeeds when a user can:

install and launch a polished desktop application;
create a persistent character;
provide canonical identity references;
create Looks and Outfits;
browse visual templates;
combine presets;
describe a new image naturally;
generate locally without ComfyUI;
see job progress;
approve or reject the result;
promote successful output into the character reference system;
reproduce a generation from its stored manifest;
install/verify/manage supported models through the application;
work without understanding checkpoints, nodes or Python environments;
use Advanced controls when they deliberately want lower-level access.

The user should be able to complete the normal flow without encountering terms such as:

CLIP Vision Encode
KSampler
conditioning node
custom_nodes
pipeline.py
CUDA command line
venv
pip install
workflow JSON

Those concepts may exist internally.

They are not the product.

127. Final Product Definition

The governing definition for all design and engineering decisions is:

Character Studio is a local-first creative application centred on persistent AI character identity. It combines natural-language creation, visual templates, reusable presets, curated character references and controlled native model inference behind a polished desktop experience. Models, adapters and generation pipelines are implementation tools rather than the primary interface. The system prioritises predictable operation, reproducibility and character consistency over unrestricted plugin flexibility.

The architectural formula is:

                 CHARACTER STUDIO
                        │
                        ▼
                    Character
            ┌───────────┼───────────┐
            ▼           ▼           ▼
         Identity      Looks       Outfits
            │
            ▼
         Template
            +
          Presets
            +
     Natural-language intent
            │
            ▼
          Recipe
            │
            ▼
    Capability Resolver
            │
       ┌────┴────┐
       ▼         ▼
    Identity    Model
    Adapter     Adapter
       └────┬────┘
            ▼
        Native Worker
            │
            ▼
            GPU
            │
            ▼
       Generated Asset
            │
    ┌───────┴─────────┐
    ▼                 ▼
 Approve            Reject
    │
    ▼
Character Library

And the UX formula is:

OpenAI-style simplicity + Higgsfield-style template discovery + Fooocus-style automation + DiffusionBee-style local productisation + selected A1111 power + ComfyUI-like modular capability hidden beneath the interface.

This remains the master governing specification for Character Studio. Codex should follow the executable checklist for current delivery status, preserve the architecture and non-negotiable principles above, and install the optional native runtime and verify a selected model artifact before enabling real text-to-image inference.
