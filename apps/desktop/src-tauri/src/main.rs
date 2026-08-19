#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

mod backend_process;

use backend_process::BackendProcess;
use tauri::{Manager, RunEvent};

fn main() {
    tauri::Builder::default()
        .manage(BackendProcess::default())
        .setup(|app| {
            app.state::<BackendProcess>()
                .start(app.handle())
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
