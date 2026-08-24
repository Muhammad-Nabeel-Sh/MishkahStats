// Statistics Desktop — Tauri shell.
// Spawns the Python engine sidecar, reads the port it announces on stdout,
// exposes it to the frontend via the `engine_config` command.

use std::io::{BufRead, BufReader};
use std::process::{Child, Command, Stdio};
use std::sync::Mutex;

use serde::Serialize;
use tauri::{Manager, State};

#[derive(Clone, Serialize)]
struct EngineConfig {
    base_url: String,
    token: String,
}

struct EngineState {
    config: Mutex<Option<EngineConfig>>,
    #[allow(dead_code)]
    child: Mutex<Option<Child>>,
}

fn engine_dir() -> String {
    // desktop/src-tauri -> desktop -> StatisticsDesktop -> engine
    format!("{}/../../engine", env!("CARGO_MANIFEST_DIR"))
}

fn python_exe() -> String {
    let venv = format!("{}/.venv/Scripts/python.exe", engine_dir());
    if std::path::Path::new(&venv).exists() {
        venv
    } else {
        "python".to_string()
    }
}

fn spawn_engine() -> Result<(Child, EngineConfig), String> {
    let mut cmd = Command::new(python_exe());
    cmd.args(["main.py", "--auto-port"])
        .current_dir(engine_dir())
        .stdout(Stdio::piped())
        .stderr(Stdio::inherit());

    let mut child = cmd.spawn().map_err(|e| format!("failed to spawn engine: {e}"))?;

    let stdout = child
        .stdout
        .take()
        .ok_or_else(|| "engine stdout unavailable".to_string())?;
    let mut reader = BufReader::new(stdout);
    let mut line = String::new();

    // Engine prints ENGINE_PORT=<port> first.
    for _ in 0..100 {
        line.clear();
        let n = reader
            .read_line(&mut line)
            .map_err(|e| format!("failed reading engine stdout: {e}"))?;
        if n == 0 {
            break;
        }
        if let Some(port) = line.trim().strip_prefix("ENGINE_PORT=") {
            return Ok((
                child,
                EngineConfig {
                    base_url: format!("http://127.0.0.1:{port}"),
                    token: "dev".to_string(), // real auth in Phase 6
                },
            ));
        }
    }
    Err("engine did not announce a port".to_string())
}

#[tauri::command]
fn engine_config(state: State<'_, EngineState>) -> Option<EngineConfig> {
    state.config.lock().unwrap().clone()
}

pub fn run() {
    tauri::Builder::default()
        .manage(EngineState {
            config: Mutex::new(None),
            child: Mutex::new(None),
        })
        .setup(|app| {
            let handle = app.handle().clone();
            match spawn_engine() {
                Ok((child, config)) => {
                    let state: State<'_, EngineState> = handle.state();
                    *state.config.lock().unwrap() = Some(config);
                    *state.child.lock().unwrap() = Some(child);
                }
                Err(e) => {
                    eprintln!("engine spawn failed: {e}");
                }
            }
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![engine_config])
        .run(tauri::generate_context!())
        .expect("error while running tauri application");
}
