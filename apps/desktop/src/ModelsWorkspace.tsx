import { useEffect, useState } from "react";
import {
  fetchCapabilities,
  fetchIdentityAdapters,
  fetchModelArtifact,
  fetchModelDownload,
  fetchModelRegistry,
  resolveCapabilities,
  fetchRuntimeRegistry,
  fetchWorkerStatus,
  importModelArtifact,
  referenceModelArtifact,
  loadModel,
  restartWorker,
  startModelDownload,
  startWorker,
  stopWorker,
  unloadModel,
  verifyModelArtifact,
  repairModelArtifact,
  disableModelArtifact,
  uninstallModelArtifact,
  type CapabilityResolution,
  type IdentityAdapterRegistry,
  type ModelArtifactManifest,
  type ModelDownloadResponse,
  type ModelRegistry,
  type RuntimeEntry,
  type RuntimeRegistry,
  type WorkerStatus,
} from "./api";
import "./models.css";

type ModelView = "installed" | "available" | "imported" | "shared";

function statusLabel(status: RuntimeEntry["status"]): string {
  return status === "not_configured" ? "Not configured" : status === "available" ? "Available" : "Unavailable";
}

function nativeIdentifier(value: string | null | undefined, fallback: string): string {
  return !value || value === "mock-runtime" || value === "mock-portrait-v1" || value === "mock-adapter" ? fallback : value;
}

export default function ModelsWorkspace() {
  const [registry, setRegistry] = useState<RuntimeRegistry | null>(null);
  const [modelRegistry, setModelRegistry] = useState<ModelRegistry | null>(null);
  const [identityRegistry, setIdentityRegistry] = useState<IdentityAdapterRegistry | null>(null);
  const [capabilities, setCapabilities] = useState<CapabilityResolution | null>(null);
  const [worker, setWorker] = useState<WorkerStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [modelBusy, setModelBusy] = useState(false);
  const [artifact, setArtifact] = useState<ModelArtifactManifest | null>(null);
  const [artifactModelId, setArtifactModelId] = useState("native-image-placeholder");
  const [artifactSourcePath, setArtifactSourcePath] = useState("");
  const [artifactBusy, setArtifactBusy] = useState(false);
  const [downloadBusy, setDownloadBusy] = useState(false);
  const [downloadStatus, setDownloadStatus] = useState<ModelDownloadResponse | null>(null);
  const [modelView, setModelView] = useState<ModelView>("installed");
  const [selectedModelId, setSelectedModelId] = useState("");
  const [artifactsByModel, setArtifactsByModel] = useState<Record<string, ModelArtifactManifest | null>>({});

  useEffect(() => {
    let mounted = true;
    const load = async () => {
      try {
        const [runtimeRegistry, workerStatus, models, identities, capabilityPlan] = await Promise.all([
          fetchRuntimeRegistry(),
          fetchWorkerStatus(),
          fetchModelRegistry(),
          fetchIdentityAdapters(),
          fetchCapabilities(),
        ]);
        if (!mounted) return;
        setRegistry(runtimeRegistry);
        setModelRegistry(models);
        setIdentityRegistry(identities);
        setCapabilities(capabilityPlan);
        setWorker(workerStatus);
        setError(null);
      } catch (reason: unknown) {
        if (mounted) setError(reason instanceof Error ? reason.message : "Runtime registry unavailable.");
      }
    };
    void load();
    const interval = window.setInterval(() => {
      void fetchWorkerStatus().then((status) => {
        if (mounted) setWorker(status);
      }).catch(() => undefined);
    }, 2000);
    return () => {
      mounted = false;
      window.clearInterval(interval);
    };
  }, []);

  useEffect(() => {
    const candidates = modelRegistry?.models.filter((entry) => entry.manifest.artifact_kind !== "none") ?? [];
    if (candidates.length === 0) {
      setArtifactsByModel({});
      return;
    }
    let mounted = true;
    void Promise.all(
      candidates.map(async (entry) => {
        try {
          return [entry.manifest.id, await fetchModelArtifact(entry.manifest.id)] as const;
        } catch {
          return [entry.manifest.id, null] as const;
        }
      }),
    ).then((records) => {
      if (!mounted) return;
      const next = Object.fromEntries(records) as Record<string, ModelArtifactManifest | null>;
      setArtifactsByModel(next);
      const selected = next[artifactModelId] ?? next[candidates[0].manifest.id] ?? null;
      setArtifact(selected);
    });
    return () => {
      mounted = false;
    };
  }, [modelRegistry, artifactModelId]);

  useEffect(() => {
    let mounted = true;
    void fetchModelDownload(artifactModelId).then((status) => {
      if (mounted) setDownloadStatus(status);
    }).catch(() => {
      if (mounted) setDownloadStatus(null);
    });
    return () => {
      mounted = false;
    };
  }, [artifactModelId]);

  const runWorkerAction = async (action: "start" | "restart" | "stop") => {
    setBusy(true);
    try {
      const status = action === "start"
        ? await startWorker(registry?.default_runtime_id ?? "mock-runtime")
        : action === "restart"
          ? await restartWorker()
          : await stopWorker();
      setWorker(status);
      setError(null);
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : "Worker command failed.");
    } finally {
      setBusy(false);
    }
  };

  const runModelSelection = async (modelId: string) => {
    setSelectedModelId(modelId);
    setBusy(true);
    try {
      setCapabilities(await resolveCapabilities(modelId || null));
      setError(null);
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : "Model capability resolution failed.");
    } finally {
      setBusy(false);
    }
  };

  const runModelAction = async (action: "load" | "unload") => {
    setModelBusy(true);
    try {
      const executionMode = capabilities?.execution_mode === "cpu" || capabilities?.execution_mode === "cuda"
        ? capabilities.execution_mode
        : "auto";
      const lifecycle = action === "load"
        ? await loadModel(capabilities?.model_id ?? null, executionMode)
        : await unloadModel();
      setWorker((current) => current ? { ...current, model: lifecycle } : current);
      setError(null);
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : "Model lifecycle command failed.");
    } finally {
      setModelBusy(false);
    }
  };

  const runModelDownload = async (modelId: string = artifactModelId) => {
    const targetModelId = modelId;
    setArtifactModelId(targetModelId);
    setDownloadBusy(true);
    setError(null);
    try {
      let status = await startModelDownload(targetModelId);
      setDownloadStatus(status);
      while (status.state === "downloading") {
        await new Promise((resolve) => window.setTimeout(resolve, 1500));
        status = await fetchModelDownload(targetModelId);
        setDownloadStatus(status);
      }
      if (status.state === "complete" && status.artifact) {
        setArtifact(status.artifact);
        setArtifactsByModel((current) => ({ ...current, [targetModelId]: status.artifact }));
        setModelRegistry(await fetchModelRegistry());
      } else if (status.state === "failed") {
        throw new Error(status.message);
      }
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : "Model download failed.");
    } finally {
      setDownloadBusy(false);
    }
  };

  const runArtifactAction = async (action: "import" | "reference" | "verify" | "repair" | "disable" | "uninstall") => {
    setArtifactBusy(true);
    try {
      if ((action === "disable" || action === "uninstall") && !window.confirm(action === "disable" ? "Disable this artifact? It will no longer be eligible for loading." : "Uninstall this managed artifact? External source files will not be changed.")) {
        return;
      }
      const result = action === "import"
        ? await importModelArtifact(artifactModelId, artifactSourcePath)
        : action === "reference"
          ? await referenceModelArtifact(artifactModelId, artifactSourcePath)
          : action === "verify"
            ? await verifyModelArtifact(artifactModelId)
            : action === "repair"
              ? await repairModelArtifact(artifactModelId)
              : action === "disable"
                ? await disableModelArtifact(artifactModelId)
                : await uninstallModelArtifact(artifactModelId);
      const nextArtifact = action === "uninstall" ? null : result as ModelArtifactManifest;
      setArtifact(nextArtifact);
      setArtifactsByModel((current) => ({ ...current, [artifactModelId]: nextArtifact }));
      setModelRegistry(await fetchModelRegistry());
      setError(null);
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : "Artifact workflow failed.");
    } finally {
      setArtifactBusy(false);
    }
  };

  const modelEntries = modelRegistry?.models.filter((entry) => entry.manifest.family !== "mock") ?? [];
  const filteredModels = modelEntries.filter((entry) => {
    const artifactStatus = artifactsByModel[entry.manifest.id]?.status;
    if (modelView === "available") return entry.status !== "available";
    if (modelView === "imported") return artifactStatus === "imported" || artifactStatus === "verified";
    if (modelView === "shared") return entry.manifest.source === "shared";
    return entry.status === "available";
  });
  const visibleRuntimeEntries = registry?.runtimes.filter((entry) => entry.manifest.kind !== "mock") ?? [];
  const visibleAdapterEntries = modelRegistry?.adapter_registry.adapters.filter((entry) => entry.manifest.family !== "mock") ?? [];
  const modelViewCounts: Record<ModelView, number> = {
    installed: modelEntries.filter((entry) => entry.status === "available").length,
    available: modelEntries.filter((entry) => entry.status !== "available").length,
    imported: modelEntries.filter((entry) => {
      const status = artifactsByModel[entry.manifest.id]?.status;
      return status === "imported" || status === "verified";
    }).length,
    shared: modelEntries.filter((entry) => entry.manifest.source === "shared").length,
  };
  const downloadableModels = modelEntries.filter((entry) =>
    Boolean(entry.manifest.download_repo_id) && artifactsByModel[entry.manifest.id]?.status !== "verified",
  );
  const quickDownloadModel = downloadableModels[0] ?? null;

  return (
    <section className="models-workspace">
      <div className="models-heading">
        <div>
          <p className="eyebrow">Runtime foundation</p>
          <h2>Models and runtimes</h2>
          <p>Inspect local execution paths and control the isolated worker. Model loading is worker-owned and lifecycle-safe; Generate starts the verified native model when it is needed.</p>
        </div>
        <div className="models-heading-actions">
          <button
            type="button"
            className="download-model-button"
            onClick={() => quickDownloadModel ? void runModelDownload(quickDownloadModel.manifest.id) : undefined}
            disabled={downloadBusy || !quickDownloadModel}
          >
            {downloadBusy && quickDownloadModel && artifactModelId === quickDownloadModel.manifest.id
              ? "Downloading…"
              : quickDownloadModel
                ? `Download ${quickDownloadModel.manifest.name}`
                : "All models downloaded"}
          </button>
          <span className="models-badge">Local registry</span>
        </div>
      </div>

      {error ? <div className="models-notice error">{error}</div> : null}
      {!registry && !error ? <div className="models-notice">Detecting model and runtime data…</div> : null}

      {worker ? (
        <section className="worker-control">
          <div>
            <span className="runtime-kind">Isolated worker</span>
            <h3>{worker.state[0].toUpperCase() + worker.state.slice(1)}</h3>
            <p>{worker.message}</p>
          </div>
          <div className="worker-actions">
            <span className={"runtime-state " + worker.state}>{nativeIdentifier(worker.runtime_id, "No native runtime")}</span>
            <button type="button" onClick={() => void runWorkerAction("start")} disabled={busy || ["starting", "ready", "busy"].includes(worker.state)}>Start</button>
            <button type="button" onClick={() => void runWorkerAction("restart")} disabled={busy}>Restart</button>
            <button type="button" onClick={() => void runWorkerAction("stop")} disabled={busy || worker.state === "offline"}>Stop</button>
          </div>
        </section>
      ) : null}

      {worker?.model ? (
        <section className="worker-control model-control">
          <div>
            <span className="runtime-kind">Worker model lifecycle</span>
            <h3>{nativeIdentifier(worker.model.model_id, "No native model loaded")}</h3>
            <p>{worker.model.message}</p>
          </div>
          <div className="worker-actions">
            <span className={"runtime-state " + worker.model.state}>{worker.model.state}</span>
            <button
              type="button"
              onClick={() => void runModelAction("load")}
              disabled={busy || modelBusy || worker.state !== "ready" || !capabilities?.capable || ["loading", "loaded", "unloading"].includes(worker.model.state)}
            >
              Load selected
            </button>
            <button
              type="button"
              onClick={() => void runModelAction("unload")}
              disabled={busy || modelBusy || worker.model.state !== "loaded"}
            >
              Unload
            </button>
          </div>
        </section>
      ) : null}

      {modelRegistry ? (
        <section className="artifact-panel" id="model-download-panel">
          <div className="models-subheading">
            <div>
              <p className="eyebrow">Native artifact workflow</p>
              <h3>Import and verify locally</h3>
            </div>
            <span>{artifact?.status ?? "Not imported"}</span>
          </div>
          <p className="artifact-help">Import a model file or folder, then verify its SHA-256 before any native load is allowed. GGUF entries use one selected quantized checkpoint file; Diffusers entries use a model folder.</p>
          <div className="artifact-controls">
            <select value={artifactModelId} onChange={(event) => setArtifactModelId(event.target.value)} disabled={artifactBusy}>
              {modelRegistry.models.filter((entry) => entry.manifest.artifact_kind !== "none").map((entry) => (
                <option value={entry.manifest.id} key={entry.manifest.id}>{entry.manifest.name}</option>
              ))}
            </select>
            <input value={artifactSourcePath} onChange={(event) => setArtifactSourcePath(event.target.value)} placeholder={modelRegistry.models.find((entry) => entry.manifest.id === artifactModelId)?.manifest.model_format === "gguf" ? "C:\\path\\to\\model.gguf" : "C:\\path\\to\\model-folder"} disabled={artifactBusy} />
            <button type="button" onClick={() => void runArtifactAction("import")} disabled={artifactBusy || !artifactSourcePath.trim()}>Copy and import</button>
            <button type="button" onClick={() => void runArtifactAction("reference")} disabled={artifactBusy || !artifactSourcePath.trim() || modelRegistry.models.find((entry) => entry.manifest.id === artifactModelId)?.manifest.model_format === "gguf"}>Reference folder</button>
            <button type="button" onClick={() => void runArtifactAction("verify")} disabled={artifactBusy || !artifact}>Verify</button>
            <button type="button" onClick={() => void runModelDownload()} disabled={downloadBusy || artifactBusy || !modelRegistry.models.find((entry) => entry.manifest.id === artifactModelId)?.manifest.download_repo_id || artifact?.status === "verified"}>
              {downloadBusy ? "Downloading…" : artifact?.status === "verified" ? "Already downloaded" : "Download model"}
            </button>
          </div>
'          {artifact ? (
            <div className="artifact-lifecycle-actions">
              <button type="button" onClick={() => void runArtifactAction("repair")} disabled={artifactBusy || artifact.status === "verified"}>Repair / re-verify</button>
              <button type="button" onClick={() => void runArtifactAction("disable")} disabled={artifactBusy || artifact.status === "disabled"}>Disable</button>
              <button type="button" className="artifact-danger" onClick={() => void runArtifactAction("uninstall")} disabled={artifactBusy}>Uninstall</button>
            </div>
          ) : null}
'          {artifact ? (
            <div className="artifact-meta">
              <span className={"runtime-state " + artifact.status}>{artifact.status}</span>
              <span>{artifact.file_count} file{artifact.file_count === 1 ? "" : "s"}</span>
              <span>{artifact.size_bytes.toLocaleString()} bytes</span>
              <span className="artifact-hash">sha256: {artifact.sha256}</span>
            </div>
          ) : null}
          <small className="runtime-message">{downloadStatus?.state === "downloading" ? downloadStatus.message : artifact?.message ?? "No local artifact is registered for the selected model."}</small>
        </section>
      ) : null}

      {capabilities ? (
        <section className={"capability-card " + (capabilities.capable ? "capable" : "blocked")}>
          <div className="capability-heading">
            <div>
              <span className="runtime-kind">Deterministic capability plan</span>
              <h3>{capabilities.capable ? "Ready for the selected path" : "Path requires attention"}</h3>
            </div>
            <span className="runtime-state">{capabilities.execution_mode.toUpperCase()}</span>
          </div>
          <div className="capability-meta">
            <span>Model: {nativeIdentifier(capabilities.model_id, "None")}</span>
            <span>Runtime: {nativeIdentifier(capabilities.runtime_id, "None")}</span>
            <span>Adapter: {nativeIdentifier(capabilities.model_adapter_id, "None")}</span>
            {capabilities.identity_adapter_id ? <span>Identity: {capabilities.identity_adapter_id}</span> : null}
          </div>
          <div className="capability-meta">
            <span>Memory: {capabilities.memory_preflight.passed ? "Passed" : "Blocked"}</span>
            <span>{capabilities.memory_preflight.message}</span>
            {capabilities.memory_preflight.gpu_name ? <span>GPU: {capabilities.memory_preflight.gpu_name}</span> : null}
          </div>
          {capabilities.reasons.length > 0 ? (
            <ul className="capability-messages">{capabilities.reasons.map((reason) => <li key={reason}>{reason}</li>)}</ul>
          ) : null}
          {capabilities.warnings.length > 0 ? (
            <small className="runtime-message">{capabilities.warnings.join(" ")}</small>
          ) : null}
        </section>
      ) : null}

      {registry ? (
        <>
          <div className="runtime-summary-grid">
            <article className="runtime-summary-card">
              <span>Default path</span>
              <strong>{registry.default_runtime_id === "mock-runtime" ? "No native runtime" : registry.default_runtime_id ?? "None"}</strong>
              <small>Selected deterministically from available manifests.</small>
            </article>
            <article className="runtime-summary-card">
              <span>Execution signal</span>
              <strong>{registry.hardware.recommended_execution.toUpperCase()}</strong>
              <small>{registry.hardware.gpu_available ? registry.hardware.gpus[0]?.name : "CPU-only detection"}</small>
            </article>
            <article className="runtime-summary-card">
              <span>CUDA</span>
              <strong>{registry.hardware.cuda_available ? "Detected" : "Not detected"}</strong>
              <small>{registry.hardware.cuda_version ?? "No driver CUDA version reported"}</small>
            </article>
            <article className="runtime-summary-card">
              <span>Adapter protocol</span>
              <strong>{visibleAdapterEntries.filter((entry) => entry.status === "available").length} ready</strong>
              <small>{visibleAdapterEntries.length} registered descriptors</small>
            </article>
            <article className="runtime-summary-card">
              <span>Identity protocol</span>
              <strong>{identityRegistry?.adapters.filter((entry) => entry.status === "available").length ?? 0} ready</strong>
              <small>{identityRegistry?.adapters.length ?? 0} registered descriptors</small>
            </article>
          </div>

          <div className="runtime-manifest-list">
            {visibleRuntimeEntries.map((entry) => (
              <article className="runtime-manifest-card" key={entry.manifest.id}>
                <div className="runtime-manifest-topline">
                  <div>
                    <span className="runtime-kind">{entry.manifest.kind} · {entry.manifest.provider_id}</span>
                    <h3>{entry.manifest.name}</h3>
                  </div>
                  <span className={"runtime-state " + entry.status}>{statusLabel(entry.status)}</span>
                </div>
                <p>{entry.manifest.description}</p>
                <div className="runtime-manifest-meta">
                  <span>v{entry.manifest.version}</span>
                  <span>{entry.manifest.execution_modes.join(" / ")}</span>
                  <span>{entry.manifest.capabilities.join(" · ")}</span>
                </div>
                <small className="runtime-message">{entry.message}</small>
              </article>
            ))}
          </div>

          {modelRegistry ? (
            <section className="model-manifest-section">
              <div className="models-subheading">
                <div>
                  <p className="eyebrow">Model manifests</p>
                  <h3>Execution-ready paths</h3>
                </div>
                <div className="model-selection-control">
                  <label htmlFor="model-override-select">Active model</label>
                  <select id="model-override-select" value={selectedModelId} onChange={(event) => void runModelSelection(event.target.value)} disabled={busy}>
                    <option value="">Auto · default available model</option>
                    {modelEntries.map((entry) => (
                      <option value={entry.manifest.id} key={entry.manifest.id} disabled={entry.status !== "available"}>
                        {entry.manifest.name}{entry.manifest.model_format === "gguf" && entry.manifest.quantization ? ` · ${entry.manifest.quantization}` : ""} · {entry.status.replace("_", " ")}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
                            <div className="model-view-tabs" role="tablist" aria-label="Model views">
                {(["installed", "available", "imported", "shared"] as ModelView[]).map((view) => (
                  <button
                    type="button"
                    key={view}
                    className={"model-view-tab" + (modelView === view ? " active" : "")}
                    onClick={() => setModelView(view)}
                    role="tab"
                    aria-selected={modelView === view}
                  >
                    {view[0].toUpperCase() + view.slice(1)} <span>{modelViewCounts[view]}</span>
                  </button>
                ))}
              </div><div className="runtime-manifest-list">
                {filteredModels.map((entry) => (
                  <article className="runtime-manifest-card" key={entry.manifest.id}>
                    <div className="runtime-manifest-topline">
                      <div>
                        <span className="runtime-kind">{entry.manifest.family} · {entry.manifest.model_format.toUpperCase()} · {entry.manifest.source}</span>
                        <h3>{entry.manifest.name}</h3>
                      </div>
                      <span className={"runtime-state " + entry.status}>{statusLabel(entry.status)}</span>
                    </div>
                    <p>{entry.manifest.description}</p>
                    <div className="runtime-manifest-meta">
                      <span>runtime: {entry.manifest.runtime_id}</span>
                      <span>v{entry.manifest.version}</span>
                      <span>{entry.manifest.artifact_kind}</span>{entry.manifest.pipeline_family !== "auto" ? <span>pipeline: {entry.manifest.pipeline_family}</span> : null}
                      <span>{entry.manifest.precision_modes.join(" / ")}</span>{entry.manifest.quantization ? <span>{entry.manifest.quantization}</span> : null}
                      {entry.manifest.artifact_kind !== "none" ? <span>artifact: {artifactsByModel[entry.manifest.id]?.status ?? "not imported"}</span> : null}
                    </div>
                    <small className="runtime-message">{entry.message}</small>
                    {entry.manifest.download_repo_id ? (
                      <div className="worker-actions">
                        <button
                          type="button"
                          onClick={() => void runModelDownload(entry.manifest.id)}
                          disabled={downloadBusy || artifactBusy || artifactsByModel[entry.manifest.id]?.status === "verified"}
                        >
                          {downloadBusy && artifactModelId === entry.manifest.id
                            ? "Downloading…"
                            : artifactsByModel[entry.manifest.id]?.status === "verified"
                              ? "Downloaded"
                              : "Download model"}
                        </button>
                      </div>
                    ) : null}
                  </article>
                ))}
              </div>
            </section>
          ) : null}

          {modelRegistry ? (
            <section className="model-manifest-section">
              <div className="models-subheading">
                <div>
                  <p className="eyebrow">Adapter protocol</p>
                  <h3>Model-family boundaries</h3>
                </div>
                <span>{visibleAdapterEntries.length} registered</span>
              </div>
              <div className="runtime-manifest-list">
                {visibleAdapterEntries.map((entry) => (
                  <article className="runtime-manifest-card" key={entry.manifest.id}>
                    <div className="runtime-manifest-topline">
                      <div>
                        <span className="runtime-kind">{entry.manifest.family} · {entry.manifest.runtime_id}</span>
                        <h3>{entry.manifest.name}</h3>
                      </div>
                      <span className={"runtime-state " + entry.status}>{statusLabel(entry.status)}</span>
                    </div>
                    <p>{entry.manifest.description}</p>
                    <div className="runtime-manifest-meta">
                      <span>v{entry.manifest.version}</span>
                      <span>{entry.manifest.capabilities.join(" · ")}</span>
                    </div>
                    <small className="runtime-message">{entry.message}</small>
                  </article>
                ))}
              </div>
            </section>
          ) : null}

          {identityRegistry ? (
            <section className="model-manifest-section">
              <div className="models-subheading">
                <div>
                  <p className="eyebrow">Identity protocol</p>
                  <h3>Reference-conditioning boundaries</h3>
                </div>
                <span>{identityRegistry.adapters.length} registered</span>
              </div>
              <div className="runtime-manifest-list">
                {identityRegistry.adapters.map((entry) => (
                  <article className="runtime-manifest-card" key={entry.manifest.id}>
                    <div className="runtime-manifest-topline">
                      <div>
                        <span className="runtime-kind">{entry.manifest.family} · {entry.manifest.runtime_id}</span>
                        <h3>{entry.manifest.name}</h3>
                      </div>
                      <span className={"runtime-state " + entry.status}>{statusLabel(entry.status)}</span>
                    </div>
                    <p>{entry.manifest.description}</p>
                    <div className="runtime-manifest-meta">
                      <span>v{entry.manifest.version}</span>
                      <span>{entry.manifest.supported_strengths.join(" / ")}</span>
                      <span>{entry.manifest.capabilities.join(" · ")}</span>
                    </div>
                    <small className="runtime-message">{entry.message}</small>
                  </article>
                ))}
              </div>
            </section>
          ) : null}
        </>
      ) : null}
    </section>
  );
}
