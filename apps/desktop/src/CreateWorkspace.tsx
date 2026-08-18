import { useEffect, useRef, useState, type ChangeEvent } from "react";
import {
  connectJobEvents,
  createCharacter,
  fetchWorkerStatus,
  createOutfit,
  createReference,
  jobPreviewUrl,
  listCatalog,
  listCharacters,
  listCollections,
  listUserTemplates,
  listLooks,
  listOutfits,
  listReferences,
  loadModel,
  reviewReference,
  fetchModelRegistry,
  fetchLoraCatalog,
  saveJobAsTemplate,
  resolveCapabilities,
  startWorker,
  createUserPreset,
  createCollection,
  submitGeneration,
  type Catalog,
  referenceThumbnailUrl,
  outfitReferenceUrl,
  type Character,
  type GenerationJob,
  type UserTemplate,
  type Collection,
  type Look,
  type Outfit,
  type Reference,
  type ModelRegistry,
  type LoraCatalog,
} from "./api";
import "./create.css";

const PROMPT_EXAMPLES = [
  {
    title: "Editorial portrait",
    prompt: "A polished editorial portrait in soft morning light, natural expression, refined styling, subtle film grain, shallow depth of field.",
  },
  {
    title: "Cinematic street",
    prompt: "A cinematic street portrait at blue hour, warm shop lights, gentle rain, confident expression, realistic skin texture, 35mm photography.",
  },
  {
    title: "Fantasy character",
    prompt: "A heroic fantasy character portrait in an ancient forest, textured clothing, dramatic rim light, atmospheric mist, detailed concept art.",
  },
  {
    title: "Studio headshot",
    prompt: "A clean professional studio headshot, soft key light, neutral background, relaxed expression, crisp detail, natural colour grading.",
  },
] as const;

type CreateWorkspaceProps = {
  initialCharacterId: string | null;
};

function CreateWorkspace({ initialCharacterId }: CreateWorkspaceProps) {
  const [characters, setCharacters] = useState<Character[]>([]);
  const [selectedCharacterId, setSelectedCharacterId] = useState("");
  const [catalog, setCatalog] = useState<Catalog | null>(null);
  const [savedTemplates, setSavedTemplates] = useState<UserTemplate[]>([]);
  const [collections, setCollections] = useState<Collection[]>([]);
  const [looks, setLooks] = useState<Look[]>([]);
  const [outfits, setOutfits] = useState<Outfit[]>([]);
  const [references, setReferences] = useState<Reference[]>([]);
  const [modelRegistry, setModelRegistry] = useState<ModelRegistry | null>(null);
  const [selectedModelId, setSelectedModelId] = useState("");
  const [selectedTemplateId, setSelectedTemplateId] = useState("character_portrait");
  const [selectedRecipeId, setSelectedRecipeId] = useState("");
  const [isTemplateBrowserOpen, setIsTemplateBrowserOpen] = useState(false);
  const [selectedPresetIds, setSelectedPresetIds] = useState<string[]>([]);
  const [selectedLookId, setSelectedLookId] = useState("");
  const [selectedOutfitId, setSelectedOutfitId] = useState("");
  const [selectedReferenceId, setSelectedReferenceId] = useState("");
  const [outfitReferenceData, setOutfitReferenceData] = useState<string | null>(null);
  const [outfitReferenceFileName, setOutfitReferenceFileName] = useState("");
  const [outfitReferenceInputKey, setOutfitReferenceInputKey] = useState(0);
  const [advancedOpen, setAdvancedOpen] = useState(false);
  const [identityStrength, setIdentityStrength] = useState<"balanced" | "strong">("balanced");
  const [aspectRatio, setAspectRatio] = useState<"1:1" | "3:4" | "4:3" | "16:9" | "9:16">("1:1");
  const [qualityProfile, setQualityProfile] = useState<"fast" | "high">("fast");
  const [steps, setSteps] = useState("");
  const [sampler, setSampler] = useState<"auto" | "euler" | "ddim" | "dpmpp_2m">("auto");
  const [sizeProfile, setSizeProfile] = useState<"auto" | "768" | "1024">("auto");
  const [loraPath, setLoraPath] = useState("");
  const [loraCatalog, setLoraCatalog] = useState<LoraCatalog | null>(null);
  const [isLoraLoading, setIsLoraLoading] = useState(false);
  const [loraScale, setLoraScale] = useState("0.8");
  const [characterName, setCharacterName] = useState("");
  const [referencePath, setReferencePath] = useState("");
  const [referenceData, setReferenceData] = useState<string | null>(null);
  const [referenceFileName, setReferenceFileName] = useState("");
  const [referenceInputKey, setReferenceInputKey] = useState(0);
  const [prompt, setPrompt] = useState("");
  const [seed, setSeed] = useState("");
  const [templateName, setTemplateName] = useState("");
  const [templateScope, setTemplateScope] = useState<"global" | "character">("character");
  const [presetName, setPresetName] = useState("");
  const [collectionName, setCollectionName] = useState("");
  const [job, setJob] = useState<GenerationJob | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isCreating, setIsCreating] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const closeEvents = useRef<(() => void) | null>(null);

  useEffect(() => {
    let mounted = true;
    void Promise.all([listCharacters(), listCatalog(), listUserTemplates(), listCollections(), fetchModelRegistry()])
      .then(([items, nextCatalog, nextTemplates, nextCollections, nextModelRegistry]) => {
        if (!mounted) return;
        setCharacters(items);
        setSelectedCharacterId(initialCharacterId && items.some((item) => item.id === initialCharacterId) ? initialCharacterId : items[0]?.id ?? "");
        setCatalog(nextCatalog);
        setSavedTemplates(nextTemplates);
        setCollections(nextCollections);
        setModelRegistry(nextModelRegistry);
        const nativeDefault = nextModelRegistry.models.find((entry) => entry.manifest.adapter_id === "torch-diffusion-adapter" && entry.status === "available");
        setSelectedModelId(nativeDefault?.manifest.id ?? "");
        setSelectedTemplateId(nextCatalog.templates[0]?.id ?? "character_portrait");
        setSelectedRecipeId("");
      })
      .catch((requestError: Error) => {
        if (mounted) setError(requestError.message);
      })
      .finally(() => {
        if (mounted) setIsLoading(false);
      });

    return () => {
      mounted = false;
      closeEvents.current?.();
    };
  }, [initialCharacterId]);

  useEffect(() => {
    let mounted = true;
    if (!selectedCharacterId) {
      setLooks([]);
      setOutfits([]);
      setReferences([]);
      setSelectedLookId("");
      setSelectedOutfitId("");
      setSelectedReferenceId("");
      return;
    }
    void Promise.all([
      listLooks(selectedCharacterId),
      listOutfits(selectedCharacterId),
      listReferences(selectedCharacterId),
    ])
      .then(([nextLooks, nextOutfits, nextReferences]) => {
        if (!mounted) return;
        setLooks(nextLooks);
        setOutfits(nextOutfits);
        setReferences(nextReferences);
        setSelectedLookId("");
        setSelectedOutfitId("");
        setSelectedReferenceId(nextReferences.find((reference) => reference.thumbnail_path)?.id ?? nextReferences[0]?.id ?? "");
      })
      .catch((requestError: Error) => {
        if (mounted) setError(requestError.message);
      });
    return () => {
      mounted = false;
    };
  }, [selectedCharacterId]);
  const activeModelId = selectedModelId || modelRegistry?.models.find((entry) => entry.manifest.adapter_id === "torch-diffusion-adapter" && entry.status === "available")?.manifest.id || "";

  useEffect(() => {
    let mounted = true;
    if (!activeModelId) {
      setLoraCatalog(null);
      setLoraPath("");
      return;
    }
    setIsLoraLoading(true);
    void fetchLoraCatalog(activeModelId)
      .then((nextCatalog) => {
        if (!mounted) return;
        setLoraCatalog(nextCatalog);
        setLoraPath((current) => nextCatalog.files.some((file) => file.path === current) ? current : "");
      })
      .catch((requestError: Error) => {
        if (mounted) {
          setLoraCatalog(null);
          setLoraPath("");
          setError(requestError.message);
        }
      })
      .finally(() => {
        if (mounted) setIsLoraLoading(false);
      });
    return () => {
      mounted = false;
    };
  }, [activeModelId]);

  const selectedTemplate = catalog?.templates.find((template) => template.id === selectedTemplateId);
  const selectedRecipe = catalog?.recipes.find((recipe) => recipe.id === selectedRecipeId);

  const selectedPresets = catalog?.presets.filter((preset) => selectedPresetIds.includes(preset.id)) ?? [];

  function applyTemplate(template: UserTemplate) {
    setSelectedTemplateId(template.template);
    setSelectedRecipeId("");
    setPrompt(template.prompt);
    setSelectedPresetIds(template.preset_ids);
    if (template.character_id && characters.some((character) => character.id === template.character_id)) {
      setSelectedCharacterId(template.character_id);
    }
    setError(null);
  }
  function handleRecipeChange(recipeId: string) {
    setSelectedRecipeId(recipeId);
    const recipe = catalog?.recipes.find((item) => item.id === recipeId);
    if (!recipe) return;
    setSelectedTemplateId(recipe.template_id);
    setAspectRatio(recipe.default_aspect_ratio);
    setQualityProfile(recipe.default_quality_profile);
    setSelectedPresetIds((current) => Array.from(new Set([...current, ...recipe.preset_ids])));
  }
  function handleTemplateChange(templateId: string) {
    setSelectedTemplateId(templateId);
    const recipe = catalog?.recipes.find((item) => item.id === selectedRecipeId);
    if (recipe && recipe.template_id !== templateId) {
      setSelectedRecipeId("");
    }
  }  function togglePreset(presetId: string) {
    if (!catalog) return;
    const preset = catalog.presets.find((item) => item.id === presetId);
    if (!preset) return;
    setSelectedPresetIds((current) => {
      if (current.includes(presetId)) {
        return current.filter((id) => id !== presetId);
      }
      const conflictingId = preset.conflict_group
        ? current.find((id) => catalog.presets.find((item) => item.id === id)?.conflict_group === preset.conflict_group)
        : undefined;
      return [...current.filter((id) => id !== conflictingId), presetId];
    });
  }
  const selectedCharacter = characters.find(
    (character) => character.id === selectedCharacterId,
  );
  const selectedCharacterReference = references.find(
    (reference) => reference.id === selectedReferenceId && reference.thumbnail_path,
  ) ?? references.find((reference) => reference.thumbnail_path) ?? null;
  const selectedCharacterThumbnailId = selectedCharacterReference?.id ?? selectedCharacter?.thumbnail_reference_id ?? null;

  async function handleCreateCharacter() {
    const name = characterName.trim();
    if (!name) {
      setError("Give the character a name first.");
      return;
    }

    setError(null);
    setIsCreating(true);
    try {
      const character = await createCharacter(name, "Created from the Character Studio Create workspace.");
      setCharacters((current) => [...current, character]);
      setSelectedCharacterId(character.id);
      setCharacterName("");
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Character creation failed.");
    } finally {
      setIsCreating(false);
    }
  }

  function handleReferenceFile(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) return;


    setError(null);
    setReferenceFileName(file.name);
    const localPath = (file as File & { path?: string }).path;
    setReferencePath(localPath ?? "");
    const reader = new FileReader();
    reader.onload = () => setReferenceData(typeof reader.result === "string" ? reader.result : null);
    reader.onerror = () => {
      setReferenceData(null);
      setError("Unable to read the selected image.");
    };
    reader.readAsDataURL(file);
  }

  function handleOutfitReferenceFile(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) return;


    setError(null);
    setOutfitReferenceFileName(file.name);
    const reader = new FileReader();
    reader.onload = () => setOutfitReferenceData(typeof reader.result === "string" ? reader.result : null);
    reader.onerror = () => {
      setOutfitReferenceData(null);
      setError("Unable to read the selected outfit image.");
    };
    reader.readAsDataURL(file);
  }

  async function handleAddOutfitReference() {
    if (!selectedCharacterId || !outfitReferenceData) {
      setError("Select a character and upload an outfit image first.");
      return;
    }
    const baseName = outfitReferenceFileName.replace(/\.[^/.]+$/, "").trim() || "Uploaded outfit";
    setError(null);
    try {
      const created = await createOutfit(
        selectedCharacterId,
        baseName.slice(0, 120),
        "Uploaded outfit reference for wardrobe guidance.",
        outfitReferenceData,
      );
      setOutfits((current) => [...current, created]);
      setSelectedOutfitId(created.id);
      setOutfitReferenceData(null);
      setOutfitReferenceFileName("");
      setOutfitReferenceInputKey((current) => current + 1);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Outfit reference import failed.");
    }
  }
  async function handleAddReference() {
    if (!selectedCharacterId || !referenceData) {
      setError("Select a character and upload a reference image first.");
      return;
    }

    setError(null);
    try {
      const created = await createReference(
        selectedCharacterId,
        referencePath.trim(),
        "Create workspace identity reference",
        referenceData,
      );
      const readyReference = await reviewReference(selectedCharacterId, created.id, "approved");
      setSelectedReferenceId(readyReference.id);
      setReferencePath("");
      setReferenceData(null);
      setReferenceFileName("");
      setReferenceInputKey((current) => current + 1);
      const [refreshedCharacters, refreshedReferences] = await Promise.all([
        listCharacters(),
        listReferences(selectedCharacterId),
      ]);
      setCharacters(refreshedCharacters);
      setReferences(refreshedReferences);
      setError(null);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Reference import failed.");
    }
  }
  async function handleSaveTemplate() {
    if (!job || job.status !== "complete" || !job.asset) {
      setError("Complete a generation before saving it as a template.");
      return;
    }
    if (!templateName.trim()) {
      setError("Name the template before saving it.");
      return;
    }
    try {
      const saved = await saveJobAsTemplate(job.id, templateName.trim(), templateScope, templateScope === "character" ? selectedCharacterId : null);
      setSavedTemplates((current) => [saved, ...current.filter((item) => item.id !== saved.id)]);
      setTemplateName("");
      setError(null);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Template save failed.");
    }
  }

  async function handleSavePreset() {
    if (!catalog || selectedPresetIds.length === 0 || !presetName.trim()) {
      setError("Choose at least one preset and name the saved stack.");
      return;
    }
    try {
      const saved = await createUserPreset(presetName.trim(), selectedPresetIds, catalog);
      setCatalog((current) => current ? { ...current, presets: [...current.presets, saved] } : current);
      setPresetName("");
      setError(null);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Preset save failed.");
    }
  }

  async function handleCreateCollection() {
    if (!catalog || !collectionName.trim()) {
      setError("Name the collection before saving it.");
      return;
    }
    try {
      const created = await createCollection(collectionName.trim(), "A recurring creative project collection.", selectedCharacterId || null, [selectedTemplateId], selectedPresetIds);
      setCollections((current) => [created, ...current]);
      setCollectionName("");
      setError(null);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Collection save failed.");
    }
  }
  async function waitForNativeWorker(runtimeId: string) {
    let status = await fetchWorkerStatus();
    if (status.state === "offline" || status.state === "failed") {
      status = await startWorker(runtimeId);
    }
    const deadline = Date.now() + 45_000;
    while (["starting", "restarting", "stopping"].includes(status.state) && Date.now() < deadline) {
      await new Promise((resolve) => window.setTimeout(resolve, 500));
      status = await fetchWorkerStatus();
    }
    if (status.state !== "ready") {
      throw new Error(status.message || "The native worker could not become ready.");
    }
    return status;
  }

  async function ensureNativeModelReady(modelId: string) {
    const entry = modelRegistry?.models.find((item) => item.manifest.id === modelId);
    if (!entry || entry.manifest.adapter_id !== "torch-diffusion-adapter") {
      throw new Error("Choose an available native diffusion model before generating.");
    }
    const worker = await waitForNativeWorker(entry.manifest.runtime_id);
    if (worker.model.state === "loaded" && worker.model.model_id === modelId) return;
    const capabilities = await resolveCapabilities(modelId);
    if (!capabilities.capable || !capabilities.model_id) {
      throw new Error(capabilities.reasons.join(" ") || "The selected native model is not ready.");
    }
    const executionMode = capabilities.execution_mode === "cuda" || capabilities.execution_mode === "cpu"
      ? capabilities.execution_mode
      : "auto";
    const lifecycle = await loadModel(capabilities.model_id, executionMode);
    if (lifecycle.state !== "loaded") {
      throw new Error(lifecycle.message || "The native model could not be loaded.");
    }
  }

  function resetAdvancedToAuto() {
    setSelectedModelId("");
    setIdentityStrength("balanced");
    setAspectRatio("1:1");
    setQualityProfile("fast");
    setSeed("");
    setSteps("");
    setSampler("auto");
    setSizeProfile("auto");
    setLoraPath("");
    setLoraScale("0.8");
  }

  async function handleSubmit() {
    if (!selectedCharacterId) {
      setError("Create or select a character before generating.");
      return;
    }
    if (!prompt.trim()) {
      setError("Describe the image you want to create.");
      return;
    }

    closeEvents.current?.();
    setError(null);
    setIsSubmitting(true);

    try {
      const nativeModel = modelRegistry?.models.find((entry) => entry.manifest.adapter_id === "torch-diffusion-adapter" && entry.status === "available");
      const generationModelId = activeModelId || nativeModel?.manifest.id || null;
      if (generationModelId && generationModelId !== "mock-portrait-v1") {
        await ensureNativeModelReady(generationModelId);
      } else if (!generationModelId) {
        throw new Error("No verified native model is available. Open Models to verify the local SDXL model first.");
      }
      const numericSeed = seed.trim() ? Number(seed) : null;
      const numericSteps = steps.trim() ? Number(steps) : null;
      const numericLoraScale = Number(loraScale);
      const submitted = await submitGeneration(
        selectedCharacterId,
        prompt.trim(),
        numericSeed !== null && Number.isFinite(numericSeed) ? numericSeed : null,
        selectedTemplateId,
        selectedRecipeId || null,
        selectedPresetIds,
        selectedLookId || null,
        selectedOutfitId || null,
        selectedReferenceId || null,
        identityStrength,
        aspectRatio,
        qualityProfile,
        numericSteps !== null && Number.isFinite(numericSteps) ? numericSteps : null,
        sampler,
        sizeProfile,
        loraPath.trim() || null,
        Number.isFinite(numericLoraScale) ? numericLoraScale : 0.8,
        generationModelId,
      );
      setJob(submitted);
      closeEvents.current = connectJobEvents(
        submitted.id,
        (nextJob) => {
          setJob(nextJob);
          if (nextJob.status === "complete" || nextJob.status === "failed" || nextJob.status === "cancelled") {
            setIsSubmitting(false);
          }
        },
        () => {
          setError("The job event stream disconnected. Refresh the job to check its status.");
          setIsSubmitting(false);
        },
      );
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Generation submission failed.");
      setIsSubmitting(false);
    }
  }

  const statusLabel = job?.status.replace("_", " ") ?? "Waiting for a request";
  const statusClass = job?.status.replace("_", "-") ?? "idle";

  return (
    <section className="create-workspace">
      <div className="create-intro">
        <div>
          <p className="eyebrow">{selectedTemplate?.name ?? "Creative template"}</p>
          <h2>Make a first impression.</h2>
          <p>Choose an identity, describe the moment and let the local model turn it into a reviewable image.</p>
        </div>
        <div className="template-chip"><span>✦</span> {selectedTemplate?.category ?? "Catalog"} · {catalog?.templates.length ?? 0} templates</div>
      </div>

      {error && <div className="create-error" role="alert">{error}</div>}

      <div className="create-grid">
        <div className="create-form-column">
          <section className="create-card">
            <div className="card-title-row">
              <div>
                <p className="eyebrow">01 · Identity</p>
                <h3>Who are we creating?</h3>
              </div>
              <span className="card-badge">Required</span>
            </div>

            {isLoading ? (
              <div className="loading-line">Loading characters from the local library…</div>
            ) : (
            <label className="field">
                <span>Character</span>
                <select
                  value={selectedCharacterId}
                  onChange={(event) => setSelectedCharacterId(event.target.value)}
                >
                  <option value="">{characters.length > 0 ? "Choose a character" : "No characters yet — create one below"}</option>
                  {characters.map((character) => (
                    <option key={character.id} value={character.id}>{character.name}</option>
                  ))}
                </select>
              </label>
            )}

            <div className="inline-create">
              <input
                value={characterName}
                onChange={(event) => setCharacterName(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === "Enter") void handleCreateCharacter();
                }}
                placeholder="New character name"
                aria-label="New character name"
              />
              <button type="button" className="small-button" onClick={() => void handleCreateCharacter()} disabled={isCreating}>
                {isCreating ? "Creating…" : "New character"}
              </button>
            </div>

            {selectedCharacter && (
              <div className="selected-character">
                {selectedCharacterThumbnailId ? (
                  <img
                    className="character-thumbnail"
                    src={referenceThumbnailUrl(selectedCharacter.id, selectedCharacterThumbnailId)}
                    alt={`${selectedCharacter.name} identity thumbnail`}
                  />
                ) : (
                  <div className="character-initial">{selectedCharacter.name.slice(0, 1).toUpperCase()}</div>
                )}
                <div>
                  <strong>{selectedCharacter.name}</strong>
                  <span>{selectedCharacter.references_count} identity reference{selectedCharacter.references_count === 1 ? "" : "s"}</span>
                </div>
                <span className="selected-check">✓</span>
              </div>
            )}

            <div className="reference-row">
              <div className="reference-upload-block">
                <div className="reference-upload-heading"><span>Reference image <em>optional</em></span><small>Upload one image to keep this character consistent.</small></div>
                <div className="create-upload-button"><span>{referenceFileName ? "Change image" : "Upload image"}</span><input key={referenceInputKey} type="file" accept="image/*" onChange={handleReferenceFile} aria-label="Upload character reference image" /></div>
                <small className="reference-file-name">{referenceFileName || "No image selected"}</small>
              </div>
              <button type="button" className="small-button outline" onClick={() => void handleAddReference()} disabled={!referenceData}>
                Add reference
              </button>
            </div>
            {referenceData && <div className="create-reference-preview"><img src={referenceData} alt="Selected character reference preview" /><span>Preview ready · click Add reference to save</span></div>}
            <div className="context-picker-grid">
              <label className="field">
                <span>Reference to guide this image</span>
                <select value={selectedReferenceId} onChange={(event) => setSelectedReferenceId(event.target.value)}>
                  <option value="">Use the character default reference</option>
                  {references.map((reference) => (
                    <option key={reference.id} value={reference.id}>{reference.label} · Ready to use</option>
                  ))}
                </select>
              </label>
              <label className="field">
                <span>Look</span>
                <select value={selectedLookId} onChange={(event) => setSelectedLookId(event.target.value)}>
                  <option value="">No Look selected · optional</option>
                  {looks.map((look) => <option key={look.id} value={look.id}>{look.name}</option>)}
                </select>
              </label>
              <label className="field">
                <span>Outfit reference <em>optional</em></span>
                <select value={selectedOutfitId} onChange={(event) => setSelectedOutfitId(event.target.value)}>
                  <option value="">No outfit reference</option>
                  {outfits.map((outfit) => <option key={outfit.id} value={outfit.id}>{outfit.name}{outfit.reference_thumbnail_path ? " · image" : ""}</option>)}
                </select>
              </label>
            </div>
            {selectedOutfitId && outfits.find((outfit) => outfit.id === selectedOutfitId)?.reference_thumbnail_path && (
              <div className="outfit-reference-selected">
                <img src={outfitReferenceUrl(selectedCharacterId, selectedOutfitId)} alt="Selected outfit reference" />
                <span>Wardrobe guidance only · the character reference still controls identity.</span>
              </div>
            )}
            <div className="outfit-upload-row">
              <div className="reference-upload-block">
                <div className="reference-upload-heading"><span>Upload outfit image <em>optional</em></span><small>Use a photo or design to guide clothing, colour and materials.</small></div>
                <div className="create-upload-button"><span>{outfitReferenceFileName ? "Change outfit image" : "Upload outfit image"}</span><input key={outfitReferenceInputKey} type="file" accept="image/*" onChange={handleOutfitReferenceFile} aria-label="Upload outfit reference image" /></div>
                <small className="reference-file-name">{outfitReferenceFileName || "No image selected"}</small>
              </div>
              <button type="button" className="small-button outline" onClick={() => void handleAddOutfitReference()} disabled={!outfitReferenceData}>Save and use</button>
            </div>
            {outfitReferenceData && <div className="create-reference-preview"><img src={outfitReferenceData} alt="Selected outfit reference preview" /><span>Preview ready · click Save and use to add it to this character.</span></div>}
            <small className="catalog-note">Character image = who. Outfit image = what they wear. Each source is kept separate.</small>          </section>

          <section className="create-card">
            <div className="card-title-row">
              <div>
                <p className="eyebrow">02 · Direction</p>
                <h3>Describe the image</h3>
              </div>
              <span className="card-badge">Creative</span>
            </div>
            {savedTemplates.length > 0 && (
              <div className="saved-resource-strip">
                <div className="preset-catalog-heading"><span>Saved templates</span><small>Reopen a durable creative starting point</small></div>
                <div className="active-preset-chips">
                  {savedTemplates.map((template) => (
                    <button className="active-preset-chip" type="button" key={template.id} onClick={() => applyTemplate(template)} title={template.description}>
                      {template.name}<span aria-hidden="true">↗</span>
                    </button>
                  ))}
                </div>
                <div className="advanced-controls-footer"><span>Leave fields on Auto unless the selected native adapter supports the override.</span><button type="button" className="advanced-reset" onClick={resetAdvancedToAuto}>Reset to Auto</button></div>
              </div>
            )}


            <label className="field">
              <span>Prompt</span>
              <textarea
                value={prompt}
                onChange={(event) => setPrompt(event.target.value)}
                placeholder="A quiet editorial portrait in soft morning light, looking just past the camera…"
                rows={5}
              />
            </label>
            <div className="prompt-examples" aria-label="Prompt examples">
              <div className="prompt-examples-heading">
                <span>Try an example</span>
                <small>Choose one, then edit it to fit your idea</small>
              </div>
              <div className="prompt-example-list">
                {PROMPT_EXAMPLES.map((example) => (
                  <button
                    type="button"
                    className="prompt-example"
                    key={example.title}
                    onClick={() => setPrompt(example.prompt)}
                  >
                    <strong>{example.title}</strong>
                    <span>{example.prompt}</span>
                  </button>
                ))}
              </div>
            </div>
            {savedTemplates.length === 0 && <p className="saved-resource-empty">No saved templates yet. Save a completed generation below to reuse it here.</p>}
            <div className="field-row">
              <label className="field">
                <span>Production recipe <em>optional</em></span>
                <select value={selectedRecipeId} onChange={(event) => handleRecipeChange(event.target.value)} disabled={!catalog}>
                  <option value="">No production recipe · choose manually</option>
                  {catalog?.recipes.map((recipe) => <option key={recipe.id} value={recipe.id}>{recipe.name} · {recipe.category}</option>)}
                </select>
                {selectedRecipe && <small className="recipe-note">{selectedRecipe.description} Defaults to {selectedRecipe.default_aspect_ratio} and {selectedRecipe.default_quality_profile} quality.</small>}
              </label>

              {selectedRecipe ? (
                <div className="linked-template-note">
                  <span>Template used</span>
                  <strong>{selectedTemplate?.name ?? selectedRecipe.template_id}</strong>
                  <small>Set automatically by this production recipe.</small>
                </div>
              ) : (
                <label className="field">
                  <span>Template <em>optional</em></span>
                  <select value={selectedTemplateId} onChange={(event) => handleTemplateChange(event.target.value)} disabled={!catalog}><option value="">Choose a template</option>{catalog?.templates.map((template) => <option key={template.id} value={template.id}>{template.name} · {template.category}</option>)}</select>
                </label>
              )}

            </div>
            <button type="button" className="template-browser-toggle" onClick={() => setIsTemplateBrowserOpen((current) => !current)} aria-controls="template-browser-panel">
              {isTemplateBrowserOpen ? "Hide template browser" : selectedRecipe ? "Browse templates · switch to manual mode" : "Browse templates"} <span aria-hidden="true">{isTemplateBrowserOpen ? "↑" : "→"}</span>
            </button>
            {isTemplateBrowserOpen && catalog && (
              <div className="template-browser" id="template-browser-panel">
                <div className="template-browser-grid">
                  {catalog.templates.map((template) => (
                    <button
                      type="button"
                      key={template.id}
                      className={"template-browser-card" + (template.id === selectedTemplateId ? " selected" : "")}
                      onClick={() => handleTemplateChange(template.id)}
                    >
                      <span className={"template-card-visual template-visual-" + template.id} aria-hidden="true"><span /></span>
                      <span className="template-card-category">{template.category}</span>
                      <strong>{template.name}</strong>
                      <span>{template.description}</span>
                    </button>
                  ))}
                </div>
                {selectedTemplate && (
                  <aside className="template-detail-drawer">
                    <div>
                      <p className="eyebrow">Template detail</p>
                      <h4>{selectedTemplate.name}</h4>
                      <p>{selectedTemplate.description}</p>
                    </div>
                    <div className="template-detail-meta">
                      <span>Inputs: {selectedTemplate.supported_inputs.join(" · ")}</span>
                      <span>Tags: {selectedTemplate.tags.join(" · ")}</span>
                    </div>
                    <button type="button" className="small-button" onClick={() => setIsTemplateBrowserOpen(false)}>Use this template</button>
                  </aside>
                )}
              </div>
            )}
            <div className="model-picker-panel">
              <label className="field">
                <span>Generation model <em>choose what runs</em></span>
                <select value={selectedModelId} onChange={(event) => setSelectedModelId(event.target.value)} disabled={!modelRegistry}>
                  <option value="">Auto · use the available native model</option>
                  {modelRegistry?.models.filter((entry) => entry.manifest.family !== "mock").map((entry) => (
                    <option value={entry.manifest.id} key={entry.manifest.id} disabled={entry.status !== "available"}>
                      {entry.manifest.name}{entry.manifest.model_format === "gguf" && entry.manifest.quantization ? ` · ${entry.manifest.quantization}` : ""} · {entry.status.replace("_", " ")}
                    </option>
                  ))}
                </select>
                <small>{modelRegistry?.models.find((entry) => entry.manifest.id === (selectedModelId || activeModelId))?.manifest.pipeline_family === "flux_kontext" ? "Kontext uses the selected character reference or outfit image to edit, relight or restyle the image." : "Native models run locally. GGUF choices are quantized FLUX variants and require the verified FLUX.1 schnell base pipeline; download both from Models before selecting one."}</small>
              </label>
            </div>
            <button type="button" className="advanced-toggle" onClick={() => setAdvancedOpen((current) => !current)} aria-expanded={advancedOpen} aria-controls="advanced-settings-panel">
              <span><strong>Advanced Settings</strong><small>Identity, output, sampling and LoRA</small></span>
              <span aria-hidden="true">{advancedOpen ? "⌃" : "⌄"}</span>
            </button>
            {advancedOpen && (
              <div className="advanced-settings" id="advanced-settings-panel">
                <div className="advanced-grid">

                  <label className="field">
                    <span>Identity strength</span>
                    <select value={identityStrength} onChange={(event) => setIdentityStrength(event.target.value as "balanced" | "strong")}>
                      <option value="balanced">Balanced</option>
                      <option value="strong">Strong identity</option>
                    </select>
                  </label>
                  <label className="field">
                    <span>Aspect ratio</span>
                    <select value={aspectRatio} onChange={(event) => setAspectRatio(event.target.value as "1:1" | "3:4" | "4:3" | "16:9" | "9:16")}>
                      <option value="1:1">Square · 1:1</option>
                      <option value="3:4">Portrait · 3:4</option>
                      <option value="4:3">Landscape · 4:3</option>
                      <option value="16:9">Cinematic · 16:9</option>
                      <option value="9:16">Tall · 9:16</option>
                    </select>
                  </label>
                  <label className="field">
                    <span>Quality profile</span>
                    <select value={qualityProfile} onChange={(event) => setQualityProfile(event.target.value as "fast" | "high")}>
                      <option value="fast">Fast preview</option>
                      <option value="high">High detail</option>
                    </select>
                  </label>
                  <label className="field">
                    <span>Steps <em>optional</em></span>
                    <input type="number" min="1" max="100" value={steps} onChange={(event) => setSteps(event.target.value)} placeholder="Auto" />
                  </label>
                  <label className="field">
                    <span>Sampler</span>
                    <select value={sampler} onChange={(event) => setSampler(event.target.value as "auto" | "euler" | "ddim" | "dpmpp_2m")}>
                      <option value="auto">Auto</option>
                      <option value="euler">Euler</option>
                      <option value="ddim">DDIM</option>
                      <option value="dpmpp_2m">DPM++ 2M</option>
                    </select>
                  </label>
                  <label className="field">
                    <span>Output size</span>
                    <select value={sizeProfile} onChange={(event) => setSizeProfile(event.target.value as "auto" | "768" | "1024")}>
                      <option value="auto">Auto · 768 baseline</option>
                      <option value="768">768px</option>
                      <option value="1024">1024px</option>
                    </select>
                  </label>
                  <label className="field">
                    <span>LoRA scale</span>
                    <input type="number" min="0" max="2" step="0.05" value={loraScale} onChange={(event) => setLoraScale(event.target.value)} />
                  </label>
                  <label className="field advanced-wide">
                    <span>LoRA file <em>optional</em></span>
                    <select value={loraPath} onChange={(event) => setLoraPath(event.target.value)} disabled={isLoraLoading || !activeModelId}>
                      <option value="">No LoRA · use the base model</option>
                      {loraCatalog?.files.map((file) => (
                        <option value={file.path} key={file.path}>{file.name}</option>
                      ))}
                    </select>
                    <small>{isLoraLoading ? "Scanning compatible files…" : loraCatalog?.message || "Choose a generation model to scan its LoRA folder."}</small>
                  </label>
                  <label className="field">
                    <span>Seed <em>optional</em></span>
                    <input
                      inputMode="numeric"
                      value={seed}
                      onChange={(event) => setSeed(event.target.value.replace(/[^0-9]/g, ""))}
                      placeholder="Auto"
                    />
                  </label>
                </div>
                <div className="advanced-controls-footer"><span>Leave fields on Auto unless the selected native adapter supports the override.</span><button type="button" className="advanced-reset" onClick={resetAdvancedToAuto}>Reset to Auto</button></div>
              </div>
            )}
          </section>

            {catalog && (
              <div className="preset-catalog">
                <div className="preset-catalog-heading"><span>Preset catalog</span><small>{catalog.presets.length} built-in creative presets</small></div>
                <div className="preset-grid">
                  {catalog.presets.map((preset) => {
                    const active = selectedPresetIds.includes(preset.id);
                    return (
                      <button className={"preset-card" + (active ? " selected" : "")} key={preset.id} type="button" aria-pressed={active} onClick={() => togglePreset(preset.id)} title={preset.description}>
                        <strong>{preset.name}</strong>
                        <span>{preset.category}</span>
                      </button>
                    );
                  })}
                </div>
                {selectedPresets.length > 0 && (
                  <div className="active-preset-chips">
                    {selectedPresets.map((preset) => <button className="active-preset-chip" type="button" key={preset.id} onClick={() => togglePreset(preset.id)}>{preset.name}<span aria-hidden="true">×</span></button>)}
                  </div>
                )}
                <small className="catalog-note">Conflicting presets replace the earlier choice; active selections are included in the resolved generation request.</small>
                 <div className="resource-actions">
                   <input value={presetName} onChange={(event) => setPresetName(event.target.value)} placeholder="Name this preset stack" aria-label="Saved preset name" />
                   <button type="button" className="small-button outline" onClick={() => void handleSavePreset()} disabled={selectedPresetIds.length === 0}>Save preset</button>
                 </div>
                 <div className="resource-actions">
                   <input value={collectionName} onChange={(event) => setCollectionName(event.target.value)} placeholder="Name a recurring collection" aria-label="Collection name" />
                   <button type="button" className="small-button outline" onClick={() => void handleCreateCollection()}>Save collection</button>
                 </div>
                 {collections.length > 0 && <small className="catalog-note">{collections.length} collection{collections.length === 1 ? "" : "s"} saved locally.</small>}
              </div>
            )}
          <button className="generate-button" type="button" onClick={() => void handleSubmit()} disabled={isSubmitting || !selectedCharacterId} aria-busy={isSubmitting}>
            <span className="generate-star">✦</span>
            {isSubmitting ? "Generating image…" : "Generate " + (selectedRecipe?.name ?? "image").toLowerCase()}
            <span className="generate-arrow">→</span>
          </button>
        </div>

        <aside className="create-result-column">
          <section className={"result-card " + statusClass}>
            <div className="result-heading">
              <div>
                <p className="eyebrow">03 · Review</p>
                <h3>Your result</h3>
              </div>
              <span className={"job-status " + statusClass} aria-live="polite">
                <span className="status-dot" />
                {statusLabel}
              </span>
            </div>

            {job?.status === "complete" && job.asset ? (
              <div className="result-preview">
                <img src={jobPreviewUrl(job.id) + "?v=" + encodeURIComponent(job.updated_at)} alt="Generated character portrait" />
                <div className="result-success"><span>✓</span> Preview ready for review</div>
              </div>
            ) : (
              <div className="empty-result">
                <div className="empty-orbit" aria-hidden="true"><span>✦</span></div>
                <strong>{job ? job.message : "Your portrait will appear here"}</strong>
                <span>{job ? "The local model is keeping you updated." : "Choose a character and generate to see your image here."}</span>
              </div>
            )}

            {job && (
              <div className="job-progress" role="status" aria-live="polite">
                <div className="progress-label"><span>{job.message}</span><strong>{job.progress}%</strong></div>
                <div className="job-progress-track" role="progressbar" aria-label="Generation progress" aria-valuemin={0} aria-valuemax={100} aria-valuenow={job.progress}><span style={{ width: job.progress + "%" }} /></div>
                <code>Job {job.id.slice(0, 12)} · seed {job.asset?.seed ?? job.seed ?? "auto"}</code>
              </div>
            )}
            {job && (
              <details className="generation-data" open>
                <summary>Prompt data used</summary>
                <div className="generation-data-body">
                  <div className="generation-prompt">
                    <span>Prompt</span>
                    <p>{job.prompt}</p>
                  </div>
                  <div className="generation-data-grid">
                    <div><span>Recipe</span><strong>{catalog?.recipes.find((recipe) => recipe.id === job.recipe_id)?.name ?? job.recipe_id ?? "None"}</strong></div>
                    <div><span>Template</span><strong>{catalog?.templates.find((template) => template.id === job.template)?.name ?? job.template}</strong></div>
                    <div><span>Presets</span><strong>{job.preset_ids.length ? job.preset_ids.map((id) => catalog?.presets.find((preset) => preset.id === id)?.name ?? id).join(" · ") : "None"}</strong></div>
                    <div><span>Identity strength</span><strong>{job.identity_strength}</strong></div>
                    <div><span>Output</span><strong>{job.aspect_ratio} · {job.quality_profile}</strong></div>
                    <div><span>Seed</span><strong>{job.seed ?? "Auto"}</strong></div>
                    <div><span>Size</span><strong>{job.size_profile}</strong></div>
                  </div>
                  <small className="generation-data-note">This is the exact request submitted for the result. Once complete, save it below as a reusable template.</small>
                </div>
              </details>
            )}          </section>
          {job?.status === "complete" && job.asset && (
            <section className="create-card resource-card">
              <div className="card-title-row">
                <div>
                  <p className="eyebrow">04 · Reuse</p>
                  <h3>Keep this direction</h3>
                </div>
                <span className="card-badge">Saved locally</span>
              </div>
              <div className="resource-actions">
                <input value={templateName} onChange={(event) => setTemplateName(event.target.value)} placeholder="Name this template" aria-label="Template name" />
                <select value={templateScope} onChange={(event) => setTemplateScope(event.target.value as "global" | "character")}>
                  <option value="character">This character</option>
                  <option value="global">Global</option>
                </select>
                <button type="button" className="small-button" onClick={() => void handleSaveTemplate()}>Save template</button>
              </div>
              <small className="catalog-note">Only the template, prompt and resolved creative preset IDs are saved; provider or model details are not.</small>
            </section>
          )}        </aside>
      </div>
    </section>
  );
}

export default CreateWorkspace;