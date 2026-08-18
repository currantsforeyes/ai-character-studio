import { useCallback, useEffect, useMemo, useState, type ChangeEvent, type FormEvent } from "react";
import {
  createCharacter,
  createReference,
  createLook,
  createOutfit,
  listCharacters,
  listReferences,
  listLooks,
  listOutfits,
  listRevisions,
  referenceThumbnailUrl,
  outfitReferenceUrl,
  restoreRevision,
  reviewReference,

  type Character,
  type CharacterRevision,
  type Look,
  type Outfit,
  type Reference,
} from "./api";
import "./characters.css";

type CharactersWorkspaceProps = {
  onCreateGeneration: (characterId: string) => void;
};

function initials(name: string): string {
  return name
    .split(/\s+/)
    .map((part) => part[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();
}

function formatDate(value: string): string {
  return new Date(value).toLocaleDateString([], { month: "short", day: "numeric", year: "numeric" });
}

function CharactersWorkspace({ onCreateGeneration }: CharactersWorkspaceProps) {
  const [characters, setCharacters] = useState<Character[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [references, setReferences] = useState<Reference[]>([]);
  const [selectedReferenceId, setSelectedReferenceId] = useState("");
  const [revisions, setRevisions] = useState<CharacterRevision[]>([]);
  const [looks, setLooks] = useState<Look[]>([]);
  const [outfits, setOutfits] = useState<Outfit[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadingReferences, setLoadingReferences] = useState(false);
  const [loadingRevisions, setLoadingRevisions] = useState(false);
  const [loadingLooksAndOutfits, setLoadingLooksAndOutfits] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showCreate, setShowCreate] = useState(false);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [referencePath, setReferencePath] = useState("");
  const [referenceLabel, setReferenceLabel] = useState("Identity reference");
  const [thumbnailData, setThumbnailData] = useState<string | null>(null);
  const [thumbnailFileName, setThumbnailFileName] = useState("");
  const [thumbnailInputKey, setThumbnailInputKey] = useState(0);
  const [lookName, setLookName] = useState("");
  const [lookDescription, setLookDescription] = useState("");
  const [lookHair, setLookHair] = useState("");
  const [lookMakeup, setLookMakeup] = useState("");
  const [lookStylingNotes, setLookStylingNotes] = useState("");
  const [lookOutfitId, setLookOutfitId] = useState("");
  const [outfitName, setOutfitName] = useState("");
  const [outfitDescription, setOutfitDescription] = useState("");
  const [outfitReferenceData, setOutfitReferenceData] = useState<string | null>(null);
  const [outfitReferenceFileName, setOutfitReferenceFileName] = useState("");
  const [outfitReferenceInputKey, setOutfitReferenceInputKey] = useState(0);
  const [busy, setBusy] = useState<string | null>(null);

  const selectedReference = references.find((reference) => reference.id === selectedReferenceId) ?? null;

  const selected = useMemo(
    () => characters.find((character) => character.id === selectedId) ?? characters[0] ?? null,
    [characters, selectedId],
  );

  const loadCharacters = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const nextCharacters = await listCharacters();
      setCharacters(nextCharacters);
      setSelectedId((current) => current ?? nextCharacters[0]?.id ?? null);
    } catch (loadError) {
      setError(loadError instanceof Error ? loadError.message : "Unable to load characters.");
    } finally {
      setLoading(false);
    }
  }, []);

  const loadReferences = useCallback(async (characterId: string) => {
    setLoadingReferences(true);
    try {
      const nextReferences = await listReferences(characterId);
      setReferences(nextReferences);
      setSelectedReferenceId((current) => current && nextReferences.some((reference) => reference.id === current)
        ? current
        : nextReferences.find((reference) => reference.thumbnail_path)?.id ?? nextReferences[0]?.id ?? "");
    } catch (loadError) {
      setError(loadError instanceof Error ? loadError.message : "Unable to load references.");
    } finally {
      setLoadingReferences(false);
    }
  }, []);

  const loadRevisions = useCallback(async (characterId: string) => {
    setLoadingRevisions(true);
    try {
      setRevisions(await listRevisions(characterId));
    } catch (loadError) {
      setError(loadError instanceof Error ? loadError.message : "Unable to load character revisions.");
    } finally {
      setLoadingRevisions(false);
    }
  }, []);
  const loadLooksAndOutfits = useCallback(async (characterId: string) => {
    setLoadingLooksAndOutfits(true);
    try {
      const [nextLooks, nextOutfits] = await Promise.all([
        listLooks(characterId),
        listOutfits(characterId),
      ]);
      setLooks(nextLooks);
      setOutfits(nextOutfits);
    } catch (loadError) {
      setError(loadError instanceof Error ? loadError.message : "Unable to load Looks and Outfits.");
    } finally {
      setLoadingLooksAndOutfits(false);
    }
  }, []);
  useEffect(() => {
    void loadCharacters();
  }, [loadCharacters]);

  useEffect(() => {
    if (selected?.id) {
      void loadReferences(selected.id);
      void loadRevisions(selected.id);
      void loadLooksAndOutfits(selected.id);
      void loadRevisions(selected.id);
    } else {
      setReferences([]);
      setRevisions([]);
    }
  }, [loadReferences, loadRevisions, loadLooksAndOutfits, selected?.id]);

  async function handleCreateOutfit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selected || !outfitName.trim()) return;
    setBusy("outfit");
    setError(null);
    try {
      const created = await createOutfit(selected.id, outfitName.trim(), outfitDescription.trim(), outfitReferenceData);
      setOutfits((current) => [...current, created]);
      setOutfitName("");
      setOutfitDescription("");
      setOutfitReferenceData(null);
      setOutfitReferenceFileName("");
      setOutfitReferenceInputKey((current) => current + 1);
    } catch (createError) {
      setError(createError instanceof Error ? createError.message : "Unable to create outfit.");
    } finally {
      setBusy(null);
    }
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
  async function handleCreateLook(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selected || !lookName.trim()) return;
    setBusy("look");
    setError(null);
    try {
      const created = await createLook(
        selected.id,
        lookName.trim(),
        lookDescription.trim(),
        lookHair.trim(),
        lookMakeup.trim(),
        lookStylingNotes.trim(),
        lookOutfitId || null,
      );
      setLooks((current) => [...current, created]);
      setLookName("");
      setLookDescription("");
      setLookHair("");
      setLookMakeup("");
      setLookStylingNotes("");
      setLookOutfitId("");
    } catch (createError) {
      setError(createError instanceof Error ? createError.message : "Unable to create Look.");
    } finally {
      setBusy(null);
    }
  }
  async function handleCreateCharacter(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!name.trim()) return;
    setBusy("create");
    setError(null);
    try {
      const created = await createCharacter(name.trim(), description.trim());
      setCharacters((current) => [...current, created]);
      setSelectedId(created.id);
      setName("");
      setDescription("");
      setShowCreate(false);
    } catch (createError) {
      setError(createError instanceof Error ? createError.message : "Unable to create character.");
    } finally {
      setBusy(null);
    }
  }

  async function handleAddReference(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selected || !thumbnailData) return;
    setBusy("reference");
    setError(null);
    try {
      const created = await createReference(selected.id, referencePath.trim(), referenceLabel.trim() || "Identity reference", thumbnailData);
      const readyReference = await reviewReference(selected.id, created.id, "approved");
      const refreshedReferences = await listReferences(selected.id);
      setReferences(refreshedReferences);
      setSelectedReferenceId(created.id);
      setCharacters((current) => current.map((character) => character.id === selected.id
        ? { ...character, references_count: character.references_count + 1, thumbnail_reference_id: readyReference.id }
        : character));
      setReferencePath("");
      setThumbnailData(null);
      setThumbnailFileName("");
      setThumbnailInputKey((current) => current + 1);
    } catch (referenceError) {
      setError(referenceError instanceof Error ? referenceError.message : "Unable to add reference.");
    } finally {
      setBusy(null);
    }
  }

  function handleReferenceFile(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) return;


    setError(null);
    setThumbnailFileName(file.name);
    const localPath = (file as File & { path?: string }).path;
    setReferencePath(localPath ?? "");
    const reader = new FileReader();
    reader.onload = () => {
      setThumbnailData(typeof reader.result === "string" ? reader.result : null);
    };
    reader.onerror = () => {
      setThumbnailData(null);
      setError("Unable to read the selected image.");
    };
    reader.readAsDataURL(file);
  }


  async function handleRestoreRevision(revision: CharacterRevision) {
    if (!selected || revision.is_current) return;
    setBusy("restore:" + revision.id);
    setError(null);
    try {
      await restoreRevision(selected.id, revision.id);
      await Promise.all([loadReferences(selected.id), loadRevisions(selected.id)]);
    } catch (restoreError) {
      setError(restoreError instanceof Error ? restoreError.message : "Unable to restore this character revision.");
    } finally {
      setBusy(null);
    }
  }
  return (
    <section className="characters-workspace">
      <div className="characters-toolbar">
        <div>
          <p className="eyebrow">Persistent identity</p>
          <h2>Characters with a thread.</h2>
          <p className="characters-description">Keep names, references and approved identity anchors together before you create something new.</p>
        </div>
        <button className="primary-button" type="button" onClick={() => setShowCreate(true)}><span aria-hidden="true">＋</span>New character</button>
      </div>

      {error && <div className="create-error">{error}</div>}

      {loading ? (
        <div className="characters-empty"><strong>Loading your characters…</strong></div>
      ) : characters.length === 0 ? (
        <div className="characters-empty">
          <div className="empty-orbit" aria-hidden="true"><span>◌</span></div>
          <strong>No characters yet</strong>
          <span>Create an identity to give your generations a consistent home.</span>
          <button className="secondary-button" type="button" onClick={() => setShowCreate(true)}>Create first character <span>→</span></button>
        </div>
      ) : (
        <div className="characters-layout">
          <div className="character-picker-row">
            <label className="field"><span>Character</span><select value={selected?.id ?? ""} onChange={(event) => setSelectedId(event.target.value)}><option value="">Select a character</option>{characters.map((character) => <option key={character.id} value={character.id}>{character.name}</option>)}</select></label>
            <span className="character-picker-count">{characters.length} saved</span>
          </div>
          {selected && (
            <div className="character-detail">
              <div className="detail-hero">
                {selected.thumbnail_reference_id ? <img className="detail-avatar detail-avatar-image" src={referenceThumbnailUrl(selected.id, selected.thumbnail_reference_id)} alt={`${selected.name} identity thumbnail`} /> : <div className="detail-avatar">{initials(selected.name)}</div>}
                <div className="detail-copy"><p className="eyebrow">Character identity</p><h3>{selected.name}</h3><p>{selected.description || "No description yet. Add an identity reference to start shaping this character."}</p></div>
                <button className="secondary-button" type="button" onClick={() => onCreateGeneration(selected.id)}>Create with {selected.name} <span>→</span></button>
              </div>

              <div className="detail-section">
                <div className="section-heading"><div><p className="eyebrow">Reference images</p><h4>Choose a reference</h4></div><span>{references.length} total</span></div>
                {loadingReferences ? <div className="loading-line">Loading references…</div> : references.length === 0 ? <div className="reference-empty">No reference images yet. Upload one below.</div> : (
                  <>
                    <label className="field reference-picker"><span>Active reference</span><select value={selectedReferenceId} onChange={(event) => setSelectedReferenceId(event.target.value)}><option value="">No reference selected</option>{references.map((reference) => <option key={reference.id} value={reference.id}>{reference.label} · Ready to use</option>)}</select></label>
                    {selectedReference && <div className="reference-selected-card">
                      {selectedReference.thumbnail_path ? <img className="reference-thumb image" src={referenceThumbnailUrl(selected.id, selectedReference.id)} alt="" /> : <div className="reference-thumb" aria-hidden="true">{initials(selectedReference.label)}</div>}
                      <div className="reference-copy"><strong>{selectedReference.label}</strong><span>Ready to use</span><small>Added {formatDate(selectedReference.created_at)}</small></div>
                      <span className="canonical-badge">Selected</span>
                    </div>}
                  </>
                )}
              </div>

              <div className="revision-section">
                <div className="section-heading"><div><p className="eyebrow">Identity history</p><h4>Revisions</h4></div><span>{revisions.length} saved</span></div>
                {loadingRevisions ? <div className="loading-line">Loading revisions…</div> : revisions.length === 0 ? <div className="revision-empty">Canonical changes will create the first revision snapshot.</div> : <div className="revision-list">
                  {revisions.map((revision) => (
                    <div className="revision-card" key={revision.id}>
                      <div className="revision-copy"><strong>Revision {revision.revision_number}</strong><span>{revision.canonical_reference_label || "No canonical reference"} · {formatDate(revision.created_at)}</span></div>
                      {revision.is_current ? <span className="canonical-badge">Current</span> : <button className="small-button outline" type="button" onClick={() => void handleRestoreRevision(revision)} disabled={busy !== null}>{busy === "restore:" + revision.id ? "Restoring…" : "Restore"}</button>}
                    </div>
                  ))}
                </div>}
              </div>
              <div className="look-outfit-grid">
                <section className="asset-panel">
                  <div className="section-heading"><div><p className="eyebrow">Presentation presets</p><h4>Looks</h4></div><span>{looks.length} saved</span></div>
                  {loadingLooksAndOutfits ? <div className="loading-line">Loading Looks and Outfits…</div> : looks.length === 0 ? <div className="asset-empty">No Looks yet. Save a presentation style for this character.</div> : <div className="asset-list">
                    {looks.map((look) => (
                      <div className="asset-card" key={look.id}>
                        <div className="asset-card-copy"><strong>{look.name}</strong><span>{look.description || "Presentation style"}</span><small>{look.default_outfit_id ? "Default outfit: " + (outfits.find((outfit) => outfit.id === look.default_outfit_id)?.name || "Saved outfit") : "No default outfit"}</small></div>
                      </div>
                    ))}
                  </div>}
                  <form className="asset-create-form" onSubmit={handleCreateLook}>
                    <label className="field"><span>Name</span><input value={lookName} onChange={(event) => setLookName(event.target.value)} placeholder="e.g. Editorial" required /></label>
                    <label className="field"><span>Description</span><input value={lookDescription} onChange={(event) => setLookDescription(event.target.value)} placeholder="A visual direction for this character" /></label>
                    <div className="asset-form-row"><label className="field"><span>Hair</span><input value={lookHair} onChange={(event) => setLookHair(event.target.value)} placeholder="Sleek swept-back" /></label><label className="field"><span>Makeup</span><input value={lookMakeup} onChange={(event) => setLookMakeup(event.target.value)} placeholder="Soft graphic liner" /></label></div>
                    <label className="field"><span>Styling notes</span><input value={lookStylingNotes} onChange={(event) => setLookStylingNotes(event.target.value)} placeholder="Lighting, mood or styling direction" /></label>
                    <label className="field"><span>Default outfit</span><select value={lookOutfitId} onChange={(event) => setLookOutfitId(event.target.value)}><option value="">None</option>{outfits.map((outfit) => <option key={outfit.id} value={outfit.id}>{outfit.name}</option>)}</select></label>
                    <button className="small-button" type="submit" disabled={busy !== null || !lookName.trim()}>{busy === "look" ? "Saving…" : "Save Look"}</button>
                  </form>
                </section>

                <section className="asset-panel">
                  <div className="section-heading"><div><p className="eyebrow">Reusable wardrobe</p><h4>Outfits</h4></div><span>{outfits.length} saved</span></div>
                  {loadingLooksAndOutfits ? <div className="loading-line">Loading outfits…</div> : outfits.length === 0 ? <div className="asset-empty">No Outfits yet. Save a wardrobe idea to reuse across Looks.</div> : <div className="asset-list">
                    {outfits.map((outfit) => (
                      <div className="asset-card outfit-card" key={outfit.id}>{outfit.reference_thumbnail_path && <img className="outfit-thumb" src={outfitReferenceUrl(selected.id, outfit.id)} alt={`${outfit.name} outfit reference`} />}<div className="asset-card-copy"><strong>{outfit.name}</strong><span>{outfit.description || "Reusable wardrobe preset"}</span><small>{outfit.reference_thumbnail_path ? "Image reference saved" : (outfit.tags.length ? outfit.tags.join(" · ") : "No image reference")}</small></div></div>
                    ))}
                  </div>}
                  <form className="asset-create-form" onSubmit={handleCreateOutfit}>
                    <label className="field"><span>Name</span><input value={outfitName} onChange={(event) => setOutfitName(event.target.value)} placeholder="e.g. Black Stage Outfit" required /></label>
                    <label className="field"><span>Description</span><input value={outfitDescription} onChange={(event) => setOutfitDescription(event.target.value)} placeholder="A reusable wardrobe direction" /></label>
                    <div className="outfit-upload-field"><span>Reference outfit image <em>optional · thumbnail created automatically</em></span><div className="upload-button"><span>{outfitReferenceFileName ? "Change outfit image" : "Upload outfit image"}</span><input key={outfitReferenceInputKey} type="file" accept="image/*" onChange={handleOutfitReferenceFile} aria-label="Upload outfit reference image" /></div><em>{outfitReferenceFileName || "Choose a local outfit image"}</em></div>
                    {outfitReferenceData && <div className="reference-upload-preview"><img src={outfitReferenceData} alt="Selected outfit preview" /><span>Preview ready · it will be saved with this outfit.</span></div>}
                    <button className="small-button" type="submit" disabled={busy !== null || !outfitName.trim()}>{busy === "outfit" ? "Saving…" : "Save Outfit"}</button>
                  </form>
                </section>
              </div>
              <form className="reference-form" onSubmit={handleAddReference}>
                <div className="section-heading"><div><p className="eyebrow">Reference images</p><h4>Upload an image</h4></div><span>Local only</span></div>
                <div className="reference-form-grid"><label className="field"><span>Label</span><input value={referenceLabel} onChange={(event) => setReferenceLabel(event.target.value)} placeholder="Identity reference" /></label><div className="field file-field upload-field"><span>Reference image <em>thumbnail created automatically</em></span><div className="upload-button"><span>{thumbnailFileName ? "Change image" : "Upload image"}</span><input key={thumbnailInputKey} type="file" accept="image/*" onChange={handleReferenceFile} aria-label="Upload reference image" /></div><em>{thumbnailFileName || "Choose a local image"}</em></div></div>
                {thumbnailData && <div className="reference-upload-preview"><img src={thumbnailData} alt="Selected reference preview" /><span>Preview ready · stored locally on save</span></div>}
                <div className="reference-form-footer"><span>Upload an image and the app creates its thumbnail automatically. The original local path is stored when available; otherwise the managed local copy is used for native identity processing.</span><button className="small-button" type="submit" disabled={busy !== null || !thumbnailData}>{busy === "reference" ? "Adding…" : "Add reference"}</button></div>
              </form>
            </div>
          )}
        </div>
      )}

      {showCreate && <div className="dialog-backdrop" role="presentation" onMouseDown={(event) => { if (event.currentTarget === event.target) setShowCreate(false); }}><form className="create-dialog" onSubmit={handleCreateCharacter}><div className="dialog-heading"><div><p className="eyebrow">New identity</p><h3>Name your character.</h3></div><button className="dialog-close" type="button" onClick={() => setShowCreate(false)} aria-label="Close">×</button></div><label className="field"><span>Name</span><input autoFocus value={name} onChange={(event) => setName(event.target.value)} placeholder="e.g. Amara Vale" required /></label><label className="field"><span>Description <em>optional</em></span><textarea value={description} onChange={(event) => setDescription(event.target.value)} placeholder="A short creative anchor for this identity." /></label><div className="dialog-actions"><button className="text-button" type="button" onClick={() => setShowCreate(false)}>Cancel</button><button className="primary-button" type="submit" disabled={busy === "create"}>{busy === "create" ? "Creating…" : "Create character"}</button></div></form></div>}
    </section>
  );
}

export default CharactersWorkspace;
