import { useEffect, useMemo, useState } from "react";
import { fetchHealth } from "./api";
import CreateWorkspace from "./CreateWorkspace";
import JobsWorkspace from "./JobsWorkspace";
import LibraryWorkspace from "./LibraryWorkspace";
import CharactersWorkspace from "./CharactersWorkspace";
import ModelsWorkspace from "./ModelsWorkspace";

const navItems = [
  { label: "Home", icon: "⌂" },
  { label: "Characters", icon: "◌" },
  { label: "Create", icon: "✦" },
  { label: "Library", icon: "▦" },
  { label: "Jobs", icon: "◷" },
  { label: "Models", icon: "◇" },
];

type ConnectionState = "checking" | "online" | "offline";
type ToolCard = {
  name: string;
  icon: string;
  description: string;
  action: string;
  route: "Characters" | "Create" | null;
};

const toolCards: ToolCard[] = [
  { name: "Character", icon: "◌", description: "Build a persistent character identity from reference images.", action: "Open characters", route: "Characters" },
  { name: "Image", icon: "✦", description: "Create a new image from a prompt, template and identity.", action: "Create an image", route: "Create" },
  { name: "Video", icon: "▣", description: "Turn a visual idea into a moving scene.", action: "Coming soon", route: null },
  { name: "Audio", icon: "◒", description: "Create sound and music for your projects.", action: "Coming soon", route: null },
  { name: "Edit Image", icon: "◇", description: "Refine, retouch or transform an existing image.", action: "Coming soon", route: null },
];


function App() {
  const [activeNav, setActiveNav] = useState("Home");
  const [createCharacterId, setCreateCharacterId] = useState<string | null>(null);


  const [connectionState, setConnectionState] =
    useState<ConnectionState>("checking");


  useEffect(() => {
    let mounted = true;
    const checkHealth = async () => {
      try {
        await fetchHealth();
        if (mounted) setConnectionState("online");
      } catch {
        if (mounted) setConnectionState("offline");
      }
    };

    void checkHealth();
    const interval = window.setInterval(() => void checkHealth(), 5000);
    return () => {
      mounted = false;
      window.clearInterval(interval);
    };
  }, []);

  function openCreate(characterId: string | null = null) {
    setCreateCharacterId(characterId);
    setActiveNav("Create");
  }

  const pageCopy = useMemo(() => {
    const copy = {
      Home: {
        eyebrow: "Creative workspace",
        title: "Bring a character to life.",
        description: "Build a persistent identity once, then explore portraits, scenes and visual directions without losing the thread.",
      },
      Create: {
        eyebrow: "Image generation",
        title: "Create",
        description: "Combine a character, creative direction and a local model to produce a new image.",
      },
      Library: {
        eyebrow: "Generated work",
        title: "Library",
        description: "Review completed images, keep the strongest results and promote them into character references.",
      },
      Jobs: {
        eyebrow: "Generation queue",
        title: "Jobs",
        description: "Follow active generations, inspect failures and retry or cancel queued work.",
      },
      Models: {
        eyebrow: "Local AI runtime",
        title: "Models",
        description: "Install and manage the models, adapters and worker used for private on-device generation.",
      },
    };

    return copy[activeNav as keyof typeof copy] ?? copy.Home;
  }, [activeNav]);

  const statusLabel =
    connectionState === "online"
      ? "Backend online"
      : connectionState === "offline"
        ? "Backend offline"
        : "Checking backend";

  return (
    <div className={"app-shell app-" + activeNav.toLowerCase()}>
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark" aria-hidden="true"><span /></div>
          <div>
            <strong>Character</strong>
            <span>Studio</span>
          </div>
        </div>

        <nav className="primary-nav" aria-label="Primary navigation">
          <p className="nav-label">Workspace</p>
          {navItems.map((item) => (
            <button
              className={"nav-item" + (activeNav === item.label ? " active" : "")}
              key={item.label}
              onClick={() => { setCreateCharacterId(null); setActiveNav(item.label); }}
              type="button"
              aria-current={activeNav === item.label ? "page" : undefined}
            >
              <span className="nav-icon" aria-hidden="true">{item.icon}</span>
              {item.label}
              {item.label === "Create" && <span className="nav-kicker">New</span>}
            </button>
          ))}
        </nav>

        <div className="sidebar-footer">
          <button className="runtime-mini" type="button" onClick={() => setActiveNav("Models")} aria-label="Open models and runtime">
            <span className={"status-dot " + connectionState} />
            <div>
              <span className="runtime-title">{statusLabel}</span>
              <span className="runtime-subtitle">Local runtime</span>
            </div>
            <span className="runtime-chevron">›</span>
          </button>
          <button className="settings-link" type="button" onClick={() => setActiveNav("Models")}>
            <span aria-hidden="true">⚙</span>
            Runtime settings
          </button>
        </div>
      </aside>

      <main className="main-content">
        <header className="topbar">
          <div className="breadcrumbs">
            <span>Character Studio</span>
            <span className="breadcrumb-separator">/</span>
            <strong>{activeNav}</strong>
          </div>
          <div className="topbar-actions">
            <span className="privacy-pill">
              <span className="lock-icon" aria-hidden="true">⌁</span>
              Local only
            </span>
            <span className="avatar-button" aria-label="Local Character Studio profile">CS</span>
          </div>
        </header>

        <div className="content-frame">
          {activeNav !== "Characters" && activeNav !== "Home" && <section className="page-intro">
            <div>
              <p className="eyebrow">{pageCopy.eyebrow}</p>
              <h1>{pageCopy.title}</h1>
              <p className="page-description">{pageCopy.description}</p>
            </div>
            {(activeNav === "Library" || activeNav === "Jobs") && (
              <button className="primary-button" onClick={() => openCreate()} type="button">
              <span aria-hidden="true">✦</span>
                Create image
              </button>
            )}
          </section>}

          {connectionState === "offline" && (
            <section className="connection-banner" role="status">
              <div>
                <strong>The local backend is unavailable.</strong>
                <span>Character Studio will reconnect automatically when the runtime is ready.</span>
              </div>
              <button type="button" onClick={() => setActiveNav("Models")}>Open runtime settings</button>
            </section>
          )}

          {activeNav === "Home" ? (
            <>
              <section className="toolhub-heading">
                <div>
                  <p className="eyebrow">Creative workspace</p>
                  <h1>What would you like to make?</h1>
                  <p>Choose a tool to start a new creative project.</p>
                </div>
                <span className="toolhub-local">Local tools · private by default</span>
              </section>

              <section className="tool-reference-grid" aria-label="Creative tools">
                {toolCards.map((tool) => (
                  <button
                    className={"tool-reference-card" + (tool.route ? " available" : " upcoming")}
                    key={tool.name}
                    type="button"
                    disabled={!tool.route}
                    onClick={() => tool.route === "Create" ? openCreate() : tool.route ? setActiveNav(tool.route) : undefined}
                  >
                    <span className="tool-card-icon" aria-hidden="true">{tool.icon}</span>
                    <span className="tool-card-copy">
                      <strong>{tool.name}</strong>
                      <span>{tool.description}</span>
                    </span>
                    <span className="tool-card-action">{tool.action}{tool.route && <span aria-hidden="true">→</span>}</span>
                  </button>
                ))}
              </section>

              <p className="toolhub-note">Start with Character to keep a consistent identity, or choose Image to go straight to generation.</p>
            </>
          ) : activeNav === "Create" ? (
            <CreateWorkspace initialCharacterId={createCharacterId} />
          ) : activeNav === "Characters" ? (
            <CharactersWorkspace onCreateGeneration={(characterId) => openCreate(characterId)} />
          ) : activeNav === "Library" ? (
            <LibraryWorkspace />
          ) : activeNav === "Jobs" ? (
            <JobsWorkspace />
          ) : activeNav === "Models" ? (
            <ModelsWorkspace />
          ) : (
            <section className="placeholder-card">
              <div className="placeholder-icon" aria-hidden="true">✦</div>
              <p className="eyebrow">Shell ready</p>
              <h2>{activeNav} is next in the build sequence.</h2>
              <p>
                The navigation and visual language are in place. This surface
                will connect to the persistent character workflow as it lands.
              </p>
              <button className="secondary-button" onClick={() => setActiveNav("Home")} type="button">
                Back to home
                <span aria-hidden="true">→</span>
              </button>
            </section>
          )}
        </div>
      </main>
    </div>
  );
}

export default App;
