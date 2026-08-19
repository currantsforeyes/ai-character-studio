use std::env;
use std::fs::{self, File, OpenOptions};
use std::io::{Read, Write};
use std::net::{SocketAddr, TcpListener, TcpStream};
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::sync::Mutex;
use std::thread;
use std::time::{Duration, Instant};

use tauri::path::BaseDirectory;
use tauri::{AppHandle, Manager};

const BACKEND_HOST: &str = "127.0.0.1";
const BACKEND_START_TIMEOUT: Duration = Duration::from_secs(60);
const BACKEND_POLL_INTERVAL: Duration = Duration::from_millis(150);

#[derive(Default)]
pub(crate) struct BackendProcess(Mutex<Option<Child>>);

impl BackendProcess {
    pub(crate) fn start(&self, app: &AppHandle) -> Result<(), String> {
        let mut process = self
            .0
            .lock()
            .map_err(|_| "Backend process lock was poisoned.")?;

        if let Some(child) = process.as_mut() {
            if child
                .try_wait()
                .map_err(|error| format!("Could not inspect the backend process: {error}"))?
                .is_none()
            {
                return Ok(());
            }
        }

        let port = backend_port()?;
        ensure_port_available(port)?;

        let runtime = packaged_runtime_executable(app)?;
        let mut command = match runtime {
            Some(executable) => packaged_backend_command(&executable, port)?,
            None => development_backend_command(port)?,
        };
        let (stdout, stderr, log_path) = backend_log_stdio(app)?;
        command.stdout(stdout).stderr(stderr);
        hide_console(&mut command);

        let mut child = command
            .spawn()
            .map_err(|error| format!("Could not start the Character Studio backend: {error}"))?;

        if let Err(error) = wait_for_backend(&mut child, port) {
            terminate_process_tree(&mut child);
            return Err(format!("{error} Backend log: {}", log_path.display()));
        }

        *process = Some(child);
        Ok(())
    }

    pub(crate) fn stop(&self) {
        if let Ok(mut process) = self.0.lock() {
            if let Some(mut child) = process.take() {
                terminate_process_tree(&mut child);
            }
        }
    }
}

fn packaged_runtime_executable(app: &AppHandle) -> Result<Option<PathBuf>, String> {
    if let Ok(configured) = env::var("CHARACTER_STUDIO_RUNTIME_EXECUTABLE") {
        let executable = PathBuf::from(configured);
        if !executable.is_file() {
            return Err(format!(
                "The configured Character Studio runtime was not found at {}.",
                executable.display()
            ));
        }
        return Ok(Some(executable));
    }

    if cfg!(debug_assertions) {
        return Ok(None);
    }

    let relative_runtime =
        Path::new("character-studio-runtime").join("character-studio-runtime.exe");
    let executable = app
        .path()
        .resolve(&relative_runtime, BaseDirectory::Resource)
        .map_err(|error| format!("Could not resolve the packaged runtime resource: {error}"))?;
    if executable.is_file() {
        Ok(Some(executable))
    } else {
        Err(format!(
            "The packaged Character Studio runtime is missing at {}. Run scripts\\build-windows-desktop.ps1 to stage it before building.",
            executable.display()
        ))
    }
}

fn packaged_backend_command(executable: &Path, port: u16) -> Result<Command, String> {
    let working_directory = executable
        .parent()
        .ok_or_else(|| "The packaged runtime has no parent directory.".to_string())?;
    let mut command = Command::new(executable);
    command
        .args([
            "backend",
            "--host",
            BACKEND_HOST,
            "--port",
            &port.to_string(),
        ])
        .current_dir(working_directory)
        .env("PYTHONUNBUFFERED", "1");
    Ok(command)
}

fn development_backend_command(port: u16) -> Result<Command, String> {
    let project_root = project_root()?;
    let native_python = project_root
        .join(".venv-native")
        .join("Scripts")
        .join("python.exe");
    let fallback_python = project_root
        .join(".venv")
        .join("Scripts")
        .join("python.exe");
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

    let mut migration = Command::new(&python);
    migration
        .args([
            "-m",
            "alembic",
            "-c",
            &alembic_config.to_string_lossy(),
            "upgrade",
            "head",
        ])
        .current_dir(&project_root);
    hide_console(&mut migration);
    let migration = migration
        .output()
        .map_err(|error| format!("Could not run database migrations: {error}"))?;
    if !migration.status.success() {
        return Err(format!(
            "Database migration failed: {}",
            String::from_utf8_lossy(&migration.stderr).trim()
        ));
    }

    let mut command = Command::new(&python);
    command
        .args([
            "-m",
            "uvicorn",
            "character_studio_backend.main:app",
            "--app-dir",
            &backend_root.to_string_lossy(),
            "--host",
            BACKEND_HOST,
            "--port",
            &port.to_string(),
        ])
        .current_dir(project_root)
        .env("PYTHONUNBUFFERED", "1");
    Ok(command)
}

fn backend_log_stdio(app: &AppHandle) -> Result<(Stdio, Stdio, PathBuf), String> {
    let log_dir = app
        .path()
        .app_log_dir()
        .map_err(|error| format!("Could not locate the application log directory: {error}"))?;
    fs::create_dir_all(&log_dir)
        .map_err(|error| format!("Could not create {}: {error}", log_dir.display()))?;
    let log_path = log_dir.join("backend.log");
    let stdout = open_log(&log_path)?;
    let stderr = stdout
        .try_clone()
        .map_err(|error| format!("Could not duplicate {}: {error}", log_path.display()))?;
    Ok((Stdio::from(stdout), Stdio::from(stderr), log_path))
}

fn open_log(path: &Path) -> Result<File, String> {
    OpenOptions::new()
        .create(true)
        .append(true)
        .open(path)
        .map_err(|error| format!("Could not open {}: {error}", path.display()))
}

fn ensure_port_available(port: u16) -> Result<(), String> {
    TcpListener::bind((BACKEND_HOST, port))
        .map(|listener| drop(listener))
        .map_err(|error| {
            format!(
                "Character Studio cannot use http://{BACKEND_HOST}:{port} because the port is unavailable: {error}"
            )
        })
}

fn wait_for_backend(child: &mut Child, port: u16) -> Result<(), String> {
    let deadline = Instant::now() + BACKEND_START_TIMEOUT;
    let address = SocketAddr::from(([127, 0, 0, 1], port));

    loop {
        if let Some(status) = child
            .try_wait()
            .map_err(|error| format!("Could not inspect the backend process: {error}"))?
        {
            return Err(format!(
                "The Character Studio backend exited before it became ready ({status})."
            ));
        }
        if health_check(address) {
            return Ok(());
        }
        if Instant::now() >= deadline {
            return Err(format!(
                "The Character Studio backend did not become ready within {} seconds.",
                BACKEND_START_TIMEOUT.as_secs()
            ));
        }
        thread::sleep(BACKEND_POLL_INTERVAL);
    }
}

fn health_check(address: SocketAddr) -> bool {
    let Ok(mut stream) = TcpStream::connect_timeout(&address, Duration::from_millis(250)) else {
        return false;
    };
    let timeout = Some(Duration::from_millis(500));
    if stream.set_read_timeout(timeout).is_err() || stream.set_write_timeout(timeout).is_err() {
        return false;
    }
    let request = format!(
        "GET /api/v1/health HTTP/1.1\r\nHost: {}:{}\r\nConnection: close\r\n\r\n",
        address.ip(),
        address.port()
    );
    if stream.write_all(request.as_bytes()).is_err() {
        return false;
    }

    let mut response = String::new();
    stream.read_to_string(&mut response).is_ok()
        && response
            .lines()
            .next()
            .is_some_and(|status| status.contains(" 200 "))
}

fn backend_port() -> Result<u16, String> {
    let configured =
        env::var("CHARACTER_STUDIO_BACKEND_PORT").unwrap_or_else(|_| "8787".to_string());
    configured
        .parse::<u16>()
        .ok()
        .filter(|port| *port != 0)
        .ok_or_else(|| {
            format!(
                "CHARACTER_STUDIO_BACKEND_PORT must be a number between 1 and 65535, received '{configured}'."
            )
        })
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

fn terminate_process_tree(child: &mut Child) {
    #[cfg(windows)]
    {
        let mut taskkill = Command::new("taskkill");
        taskkill.args(["/PID", &child.id().to_string(), "/T", "/F"]);
        hide_console(&mut taskkill);
        let _ = taskkill.status();
    }

    let _ = child.kill();
    let _ = child.wait();
}

#[cfg(windows)]
fn hide_console(command: &mut Command) {
    use std::os::windows::process::CommandExt;
    const CREATE_NO_WINDOW: u32 = 0x0800_0000;
    command.creation_flags(CREATE_NO_WINDOW);
}

#[cfg(not(windows))]
fn hide_console(_command: &mut Command) {}
