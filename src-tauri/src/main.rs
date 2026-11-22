// Desktop shell: spawns the FastAPI backend as a sidecar process on startup
// and loads the frontend (dev server in development, bundled static build
// in production — see tauri.conf.json's build.devUrl / frontendDist).
//
// UNVERIFIED: Rust/cargo isn't installed in the environment this was
// written in, so this has not been compiled. Before relying on it: install
// the Rust toolchain + `cargo install tauri-cli`, package the backend with
// PyInstaller into src-tauri/binaries/fruit-backend-<target-triple>(.exe),
// then `cargo tauri dev` to verify the sidecar spawns and the window loads.
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use tauri_plugin_shell::process::CommandEvent;
use tauri_plugin_shell::ShellExt;

fn main() {
    tauri::Builder::default()
        .plugin(tauri_plugin_shell::init())
        .setup(|app| {
            let shell = app.handle().shell();
            let sidecar = shell
                .sidecar("fruit-backend")
                .expect("failed to resolve fruit-backend sidecar binary");
            let (mut events, _child) = sidecar.spawn().expect("failed to spawn fruit-backend sidecar");

            tauri::async_runtime::spawn(async move {
                while let Some(event) = events.recv().await {
                    match event {
                        CommandEvent::Stdout(line) => {
                            print!("[backend] {}", String::from_utf8_lossy(&line));
                        }
                        CommandEvent::Stderr(line) => {
                            eprint!("[backend] {}", String::from_utf8_lossy(&line));
                        }
                        CommandEvent::Error(err) => {
                            eprintln!("[backend] sidecar error: {err}");
                        }
                        _ => {}
                    }
                }
            });

            Ok(())
        })
        .run(tauri::generate_context!())
        .expect("error while running the Tauri application");
}
