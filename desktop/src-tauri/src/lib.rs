// Statistics Desktop — Tauri shell.
// Spawns the Python engine sidecar, reads the port it announces on stdout,
// exposes it to the frontend via the `engine_config` command.

use std::io::{BufRead, BufReader};
use std::process::{Child, Command, Stdio};
use std::sync::Mutex;
use std::time::{Duration, Instant};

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
    // Production/packaged builds: the operator (or wrapper) points the engine
    // at the bundled Python runtime/resources via STATISTICS_ENGINE_DIR.
    // It must never be resolved from CARGO_MANIFEST_DIR at runtime in a
    // packaged build, so that compile-time path is only a dev fallback.
    if let Ok(dir) = std::env::var("STATISTICS_ENGINE_DIR") {
        if !dir.trim().is_empty() {
            return dir;
        }
    }
    // Dev fallback: desktop/src-tauri -> desktop -> StatisticsDesktop -> engine
    let dev = format!("{}/../../engine", env!("CARGO_MANIFEST_DIR"));
    let dev = std::path::Path::new(&dev);
    if dev.is_dir() {
        dev.to_string_lossy().into_owned()
    } else {
        // Last resort: a relative "engine" folder next to the binary.
        "engine".to_string()
    }
}

fn r_platform_key() -> &'static str {
    match (std::env::consts::OS, std::env::consts::ARCH) {
        ("windows", _) => "win-x64",
        ("macos", "aarch64") => "macos-arm64",
        ("macos", _) => "macos-x64",
        _ => "linux-x64",
    }
}

/// Locate the bundled R runtime.
///
/// Resolution order:
/// 1. ``STATISTICS_R_HOME`` (explicit override / CI dev runs).
/// 2. ``<resource_dir>/r/<platform>`` (packaged Tauri resource bundle).
/// 3. ``<engine_dir>/r/<platform>`` (dev tree / portable installs).
///
/// Returns ``None`` when no runtime is present, in which case the engine
/// reports ``r_available: false`` and the UI degrades gracefully.
fn r_home(resource_dir: Option<&std::path::Path>) -> Option<String> {
    if let Ok(dir) = std::env::var("STATISTICS_R_HOME") {
        if !dir.trim().is_empty() {
            return Some(dir);
        }
    }
    let key = r_platform_key();
    if let Some(res) = resource_dir {
        let candidate = res.join("r").join(key);
        if candidate.is_dir() {
            return Some(candidate.to_string_lossy().into_owned());
        }
    }
    let candidate = std::path::Path::new(&engine_dir()).join("r").join(key);
    if candidate.is_dir() {
        Some(candidate.to_string_lossy().into_owned())
    } else {
        None
    }
}

fn python_exe() -> String {
    let venv = format!("{}/.venv/Scripts/python.exe", engine_dir());
    if std::path::Path::new(&venv).exists() {
        venv
    } else {
        let bin = format!("{}/bin/python", engine_dir());
        if std::path::Path::new(&bin).exists() {
            bin
        } else {
            // Fall back to whatever `python` is on PATH (macOS/Linux venv, or
            // a system interpreter for packaged builds).
            "python".to_string()
        }
    }
}

fn spawn_engine(r_home: Option<String>) -> Result<(Child, EngineConfig), String> {
    let mut cmd = Command::new(python_exe());
    cmd.args(["main.py", "--auto-port"])
        .current_dir(engine_dir())
        .stdout(Stdio::piped())
        .stderr(Stdio::inherit());
    if let Some(home) = r_home {
        cmd.env("STATISTICS_R_HOME", home);
    }

    let mut child = cmd.spawn().map_err(|e| format!("failed to spawn engine: {e}"))?;

    let stdout = child
        .stdout
        .take()
        .ok_or_else(|| "engine stdout unavailable".to_string())?;
    let mut reader = BufReader::new(stdout);
    let mut line = String::new();

    // Engine prints ENGINE_PORT=<port> first. Give up fast if the child dies
    // (e.g., missing dependency) instead of hanging on an empty stdout.
    let start = Instant::now();
    let timeout = Duration::from_secs(30);
    loop {
        if start.elapsed() > timeout {
            let _ = child.kill();
            let _ = child.wait();
            return Err("timed out waiting for the engine to announce a port".to_string());
        }
        match child.try_wait() {
            Ok(Some(status)) => {
                return Err(format!("engine exited before announcing a port (status {status})"))
            }
            Ok(None) => {}
            Err(e) => return Err(format!("failed polling engine status: {e}")),
        }
        line.clear();
        let n = reader
            .read_line(&mut line)
            .map_err(|e| format!("failed reading engine stdout: {e}"))?;
        if n == 0 {
            break; // stdout closed (engine died or never wrote a port line)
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

/// WebView2 reserves Ctrl+S/Ctrl+P/F12 etc. as browser accelerators and
/// swallows them before the page sees the key. Disable them so in-app
/// shortcuts (Ctrl+S = save & sync) work like a native editor.
#[cfg(target_os = "windows")]
fn disable_browser_accelerators(app: &tauri::AppHandle) {
    use tauri::Manager;
    use webview2_com::Microsoft::Web::WebView2::Win32::ICoreWebView2Settings3;
    use windows::core::Interface;

    for window in app.webview_windows().values() {
        let _ = window.with_webview(|platform| {
            let controller = platform.controller();
            unsafe {
                if let Ok(core) = controller.CoreWebView2() {
                    if let Ok(settings) = core.Settings() {
                        if let Ok(settings3) = settings.cast::<ICoreWebView2Settings3>() {
                            let _ = settings3.SetAreBrowserAcceleratorKeysEnabled(false);
                        }
                    }
                }
            }
        });
    }
}

pub fn run() {
    tauri::Builder::default()
        .manage(EngineState {
            config: Mutex::new(None),
            child: Mutex::new(None),
        })
        .setup(|app| {
            let handle = app.handle().clone();
            #[cfg(target_os = "windows")]
            disable_browser_accelerators(&handle);
            let resource_dir = app.path().resource_dir().ok();
            let r_home = r_home(resource_dir.as_deref());
            match spawn_engine(r_home) {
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
        .build(tauri::generate_context!())
        .expect("error while building tauri application")
        .run(|app_handle, event| {
            // Kill the engine sidecar when the shell exits so no orphan python
            // process keeps the port / DuckDB lock held.
            if matches!(event, tauri::RunEvent::Exit) {
                if let Some(state) = app_handle.try_state::<EngineState>() {
                    if let Some(child) = state.child.lock().unwrap().take() {
                        let mut child = child;
                        let _ = child.kill();
                        let _ = child.wait();
                    }
                }
            }
        });
}
