import { useCallback, useEffect, useRef, useState } from "react";
import {
  cancelJob,
  connectJobEvents,
  jobPreviewUrl,
  listCharacters,
  listJobs,
  referenceThumbnailUrl,
  retryJob,
  type Character,
  type GenerationJob,
} from "./api";
import "./jobs.css";

const activeStatuses = new Set([
  "queued",
  "preparing",
  "generating",
  "post_processing",
]);

function formatStatus(status: GenerationJob["status"]): string {
  return status.replace("_", " ");
}

function formatTime(value: string): string {
  return new Date(value).toLocaleString([], {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

function JobsWorkspace() {
  const [jobs, setJobs] = useState<GenerationJob[]>([]);
  const [characters, setCharacters] = useState<Character[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busyJobId, setBusyJobId] = useState<string | null>(null);
  const sockets = useRef(new Map<string, () => void>());

  const updateJob = useCallback((nextJob: GenerationJob) => {
    setJobs((current) => {
      const exists = current.some((job) => job.id === nextJob.id);
      if (!exists) return [nextJob, ...current];
      return current.map((job) => (job.id === nextJob.id ? nextJob : job));
    });
  }, []);

  const watchJob = useCallback((job: GenerationJob) => {
    if (!activeStatuses.has(job.status) || sockets.current.has(job.id)) return;
    const close = connectJobEvents(
      job.id,
      (nextJob) => {
        updateJob(nextJob);
        if (!activeStatuses.has(nextJob.status)) {
          sockets.current.get(nextJob.id)?.();
          sockets.current.delete(nextJob.id);
        }
      },
      () => {
        sockets.current.delete(job.id);
      },
    );
    sockets.current.set(job.id, close);
  }, [updateJob]);

  const loadJobs = useCallback(async (isRefresh = false) => {
    if (isRefresh) setRefreshing(true);
    else setLoading(true);
    setError(null);
    try {
      const nextJobs = await listJobs();
      setJobs(nextJobs);
      nextJobs.forEach(watchJob);
    } catch (loadError) {
      setError(loadError instanceof Error ? loadError.message : "Unable to load jobs.");
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, [watchJob]);

  useEffect(() => {
    void loadJobs();
    void listCharacters().then(setCharacters).catch(() => undefined);
    return () => {
      sockets.current.forEach((close) => close());
      sockets.current.clear();
    };
  }, [loadJobs]);

  async function handleCancel(job: GenerationJob) {
    setBusyJobId(job.id);
    setError(null);
    try {
      const updated = await cancelJob(job.id);
      updateJob(updated);
    } catch (cancelError) {
      setError(cancelError instanceof Error ? cancelError.message : "Unable to cancel job.");
    } finally {
      setBusyJobId(null);
    }
  }

  async function handleRetry(job: GenerationJob) {
    setBusyJobId(job.id);
    setError(null);
    try {
      const retried = await retryJob(job.id);
      updateJob(retried);
      watchJob(retried);
    } catch (retryError) {
      setError(retryError instanceof Error ? retryError.message : "Unable to retry job.");
    } finally {
      setBusyJobId(null);
    }
  }

  return (
    <section className="jobs-workspace">
      <div className="jobs-toolbar">
        <div>
          <p className="eyebrow">Generation queue</p>
          <h2>Every idea, in motion.</h2>
          <p className="jobs-description">
            Monitor local generations, recover interrupted work and keep the creative thread visible.
          </p>
        </div>
        <button className="small-button outline" type="button" onClick={() => void loadJobs(true)} disabled={refreshing}>
          {refreshing ? "Refreshing…" : "Refresh jobs"}
        </button>
      </div>

      {error && <div className="create-error">{error}</div>}

      {loading ? (
        <div className="jobs-empty"><strong>Loading the local queue…</strong></div>
      ) : jobs.length === 0 ? (
        <div className="jobs-empty">
          <div className="empty-orbit" aria-hidden="true"><span>◷</span></div>
          <strong>No generations yet</strong>
          <span>Start from Create and your local job will appear here with live progress.</span>
        </div>
      ) : (
        <div className="jobs-list">
          {jobs.map((job) => {
            const character = characters.find((item) => item.id === job.character_id);
            const isActive = activeStatuses.has(job.status);
            const isRetryable = job.status === "failed" || job.status === "cancelled" || job.status === "interrupted";
            return (
              <article className="job-card" key={job.id}>
                <div className="job-card-main">
                  <div className="job-card-heading">
                    <div>
                      <p className="eyebrow">{job.template.replaceAll("_", " ")}</p>
                      <h3>{job.prompt}</h3>
                    </div>
                    <span className={"job-status " + job.status}>
                      <span className="status-dot" />
                      {formatStatus(job.status)}
                    </span>
                  </div>
                  <div className="job-meta">
                    <span>Job {job.id.slice(0, 8)}</span>
                    <span className="job-identity">
                      {character?.thumbnail_reference_id ? <img src={referenceThumbnailUrl(character.id, character.thumbnail_reference_id)} alt="" /> : <span className="job-identity-fallback">{character?.name?.slice(0, 1).toUpperCase() ?? "?"}</span>}
                      <span>{character?.name ?? `Character ${job.character_id.slice(0, 8)}`}</span>
                    </span>
                    <span>{formatTime(job.updated_at)}</span>
                    {job.seed !== null && <span>Seed {job.seed}</span>}
                  </div>
                  <div className="job-progress">
                    <div className="progress-label"><span>{job.message}</span><strong>{job.progress}%</strong></div>
                    <div className="job-progress-track"><span style={{ width: `${job.progress}%` }} /></div>
                    {job.error && <p className="job-error">{job.error}</p>}
                  </div>
                  <div className="job-actions">
                    {isActive && <button className="small-button danger" type="button" onClick={() => void handleCancel(job)} disabled={busyJobId === job.id}>Cancel</button>}
                    {isRetryable && <button className="small-button" type="button" onClick={() => void handleRetry(job)} disabled={busyJobId === job.id}>{busyJobId === job.id ? "Retrying…" : "Retry"}</button>}
                  </div>
                </div>
                {job.asset && (
                  <div className="job-thumbnail">
                    <img src={jobPreviewUrl(job.id) + "?v=" + encodeURIComponent(job.updated_at)} alt="Generated preview" />
                  </div>
                )}
              </article>
            );
          })}
        </div>
      )}
    </section>
  );
}

export default JobsWorkspace;
