import { useCallback, useEffect, useMemo, useState } from "react";
import {
  jobPreviewUrl,
  listCharacters,
  listLibrary,
  promoteJobToReference,
  referenceThumbnailUrl,
  reviewJob,
  type Character,
  type GenerationJob,
} from "./api";
import "./library.css";

function formatTime(value: string): string {
  return new Date(value).toLocaleString([], {
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

function LibraryWorkspace() {
  const [assets, setAssets] = useState<GenerationJob[]>([]);
  const [characters, setCharacters] = useState<Character[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [confirming, setConfirming] = useState(false);
  const [promotedJobId, setPromotedJobId] = useState<string | null>(null);

  const loadLibrary = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const nextAssets = await listLibrary();
      setAssets(nextAssets);
      setSelectedId((current) => current ?? nextAssets[0]?.id ?? null);
    } catch (loadError) {
      setError(loadError instanceof Error ? loadError.message : "Unable to load the Library.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadLibrary();
    void listCharacters().then(setCharacters).catch(() => undefined);
  }, [loadLibrary]);

  const selected = useMemo(
    () => assets.find((asset) => asset.id === selectedId) ?? assets[0] ?? null,
    [assets, selectedId],
  );
  const selectedCharacter = characters.find((character) => character.id === selected?.character_id) ?? null;

  function updateAsset(updated: GenerationJob) {
    setAssets((current) => current.map((asset) => asset.id === updated.id ? updated : asset));
  }

  async function handleReview(status: "kept" | "rejected") {
    if (!selected) return;
    setBusyAction(status);
    setError(null);
    try {
      updateAsset(await reviewJob(selected.id, status));
      setConfirming(false);
    } catch (reviewError) {
      setError(reviewError instanceof Error ? reviewError.message : "Unable to update the review state.");
    } finally {
      setBusyAction(null);
    }
  }

  async function handlePromote() {
    if (!selected) return;
    setBusyAction("promote");
    setError(null);
    try {
      await promoteJobToReference(selected.id, true);
      setPromotedJobId(selected.id);
      setConfirming(false);
    } catch (promoteError) {
      setError(promoteError instanceof Error ? promoteError.message : "Unable to promote this asset.");
    } finally {
      setBusyAction(null);
    }
  }

  return (
    <section className="library-workspace">
      <div className="library-toolbar">
        <div>
          <p className="eyebrow">Approved possibilities</p>
          <h2>Keep what feels like you.</h2>
          <p className="library-description">
            Review completed generations, inspect their recipe and deliberately promote one to identity.
          </p>
        </div>
        <button className="small-button outline" type="button" onClick={() => void loadLibrary()} disabled={loading}>
          {loading ? "Loading…" : "Refresh library"}
        </button>
      </div>

      {error && <div className="create-error">{error}</div>}

      {loading ? (
        <div className="library-empty"><strong>Opening the Library…</strong></div>
      ) : assets.length === 0 ? (
        <div className="library-empty">
          <div className="empty-orbit" aria-hidden="true"><span>▦</span></div>
          <strong>Your Library is waiting</strong>
          <span>Complete a generation and it will appear here for review.</span>
        </div>
      ) : (
        <div className="library-layout">
          <div className="library-grid" aria-label="Generated assets">
            {assets.map((asset) => (
              <button
                className={"library-card" + (asset.id === selected?.id ? " selected" : "")}
                key={asset.id}
                type="button"
                onClick={() => { setSelectedId(asset.id); setConfirming(false); }}
              >
                {asset.asset && <img src={jobPreviewUrl(asset.id) + "?v=" + encodeURIComponent(asset.updated_at)} alt="Generated character preview" />}
                <span className="library-card-footer">
                  <span className="library-card-prompt">{asset.prompt}</span>
                  <span className={"review-pill " + asset.asset?.review_status}>{asset.asset?.review_status}</span>
                </span>
              </button>
            ))}
          </div>

          {selected?.asset && (
            <aside className="library-inspector">
              <div className="inspector-heading">
                <div>
                  <p className="eyebrow">Generation inspector</p>
                  <h3>{selected.prompt}</h3>
                </div>
                <span className={"review-pill " + selected.asset.review_status}>{selected.asset.review_status}</span>
              </div>
              <div className="inspector-preview">
                <img src={jobPreviewUrl(selected.id) + "?v=" + encodeURIComponent(selected.updated_at)} alt="Selected generated preview" />
              </div>
              <div className="inspector-details">
                {selectedCharacter && <div className="inspector-character"><span>Character</span><div>{selectedCharacter.thumbnail_reference_id ? <img src={referenceThumbnailUrl(selectedCharacter.id, selectedCharacter.thumbnail_reference_id)} alt="" /> : <span className="inspector-character-fallback">{selectedCharacter.name.slice(0, 1).toUpperCase()}</span>}<strong>{selectedCharacter.name}</strong></div></div>}
                <div><span>Template</span><strong>{selected.template.replaceAll("_", " ")}</strong></div>
                <div><span>Seed</span><strong>{selected.seed ?? "Auto"}</strong></div>
                <div><span>Created</span><strong>{formatTime(selected.created_at)}</strong></div>
                <div><span>Job</span><strong>{selected.id.slice(0, 12)}</strong></div>
              </div>
              <div className="inspector-actions">
                <button className="small-button" type="button" onClick={() => void handleReview("kept")} disabled={busyAction !== null}>
                  {busyAction === "kept" ? "Keeping…" : "Keep asset"}
                </button>
                <button className="small-button outline danger" type="button" onClick={() => void handleReview("rejected")} disabled={busyAction !== null}>
                  {busyAction === "rejected" ? "Rejecting…" : "Reject"}
                </button>
              </div>
              {selected.asset.review_status === "kept" && (
                <div className="promotion-panel">
                  {promotedJobId === selected.id ? (
                    <p className="promotion-success">✓ Added as an approved identity reference.</p>
                  ) : confirming ? (
                    <>
                      <strong>Change canonical identity?</strong>
                      <p>This preview will become an approved reference for this character. Existing identity history stays intact.</p>
                      <div className="promotion-actions">
                        <button className="small-button" type="button" onClick={() => void handlePromote()} disabled={busyAction === "promote"}>{busyAction === "promote" ? "Promoting…" : "Confirm canonical change"}</button>
                        <button className="text-button" type="button" onClick={() => setConfirming(false)}>Cancel</button>
                      </div>
                    </>
                  ) : (
                    <button className="promotion-button" type="button" onClick={() => setConfirming(true)}>Promote to identity reference <span>→</span></button>
                  )}
                </div>
              )}
            </aside>
          )}
        </div>
      )}
    </section>
  );
}

export default LibraryWorkspace;
