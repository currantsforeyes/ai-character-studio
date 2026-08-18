#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::env;
use std::path::PathBuf;
use std::process::{Child, Command, Stdio};
use std::sync::Mutex;

use tauri::{Manager, RunEvent};

struct BackendProcess(Mutex<Option<Child>>);

impl Default for BackendProcess {
    fn default() -> Self {
        Self(Mutex::new(None))
    }
}

impl BackendProcess {
    fn start(&self) -> Result<(), String> {
        let mut process = self.0.lock().map_err(|_| "Backend process lock was poisoned.")?;
        if let Some(child) = process.as_mut() {
            if child
                .try_wait()
                .map_err(|error| format!("Could not inspect the backend process: {error}"))?
                .is_none()
            {
                return Ok(());
            }
        }

        let project_root = project_root()?;
        let native_python = project_root.join(".venv-native").join("Scripts").join("python.exe");
        let fallback_python = project_root.join(".venv").join("Scripts").join("python.exe");
        let python = if native_python.is_file() {
            native_python
        } else {
            fallback_python
        };
        let backend_root = project_root.join("apps").join("backend");
        let alembic_config = backend_root.join("alembic.ini");

        if !python.is_file() {
            return Err(format!(
                "Character Studio virtual environment was not found at {}. Run scripts\\setup.ps1 first.",
                python.display()
            ));
        }

        let migration = Command::new(&python)
            .args([
                "-m",
                "alembic",
                "-c",
                &alembic_config.to_string_lossy(),
                "upgrade",
                "head",
            ])
            .current_dir(&project_root)
            .output()
            .map_err(|error| format!("Could not run database migrations: {error}"))?;
        if !migration.status.success() {
            return Err(format!(
                "Database migration failed: {}",
                String::from_utf8_lossy(&migration.stderr).trim()
            ));
        }

        let child = Command::new(&python)
            .args([
                "-m",
                "uvicorn",
                "character_studio_backend.main:app",
                "--app-dir",
                &backend_root.to_string_lossy(),
                "--host",
                "127.0.0.1",
                "--port",
                &backend_port(),
            ])
            .current_dir(&project_root)
            .env("PYTHONUNBUFFERED", "1")
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .spawn()
            .map_err(|error| format!("Could not start the Character Studio backend: {error}"))?;

        *process = Some(child);
        Ok(())
    }

    fn stop(&self) {
        if let Ok(mut process) = self.0.lock() {
            if let Some(mut child) = process.take() {
                let _ = child.kill();
                let _ = child.wait();
            }
        }
    }
}

fn project_root() -> Result<PathBuf, String> {
    if let Ok(configured) = env::var("CHARACTER_STUDIO_PROJECT_ROOT") {
        return Ok(PathBuf::from(configured));
    }

    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .parent()
        .and_then(|path| path.parent())
        .and_then(|path| path.parent())
        .map(PathBuf::from)
        .ok_or_else(|| "Could not determine the Character Studio project root.".to_string())
}

fn backend_port() -> String {
    env::var("CHARACTER_STUDIO_BACKEND_PORT").unwrap_or_else(|_| "8787".to_string())
}

fn main() {
    tauri::Builder::default()
        .manage(BackendProcess::default())
        .setup(|app| {
            app.state::<BackendProcess>()
                .start()
                .map_err(std::io::Error::other)?;
            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("error while building Character Studio")
        .run(|app_handle, event| {
            if let RunEvent::ExitRequested { .. } = event {
                app_handle.state::<BackendProcess>().stop();
            }
        });
}
