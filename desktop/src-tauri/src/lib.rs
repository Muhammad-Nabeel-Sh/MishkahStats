// Mishkah Stats — Tauri shell.
// Spawns the Python engine sidecar, reads the port it announces on stdout,
// exposes it to the frontend via the `engine_config` command.

use std::io::{BufRead, BufReader};
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::sync::Mutex;
use std::time::{Duration, Instant};

use serde::Serialize;
use tauri::{Manager, State};

// camelCase so the webview receives `baseUrl` / `token` (frontend/src/main.ts).
#[derive(Clone, Serialize)]
#[serde(rename_all = "camelCase")]
struct EngineConfig {
    base_url: String,
    token: String,
}

struct EngineState {
    config: Mutex<Option<EngineConfig>>,
    /// Why the engine did not start, shown in the app.
    error: Mutex<Option<String>>,
    child: Mutex<Option<Child>>,
}

/// Where the engine sources and its Python interpreter live.
struct EngineLayout {
    dir: PathBuf,
    python: PathBuf,
    /// True when running from the installer's bundled resources.
    packaged: bool,
}

/// Resolve the engine and interpreter.
///
/// 1. ``STATISTICS_ENGINE_DIR`` / ``STATISTICS_PYTHON`` overrides.
/// 2. Packaged install: ``<resource_dir>/engine`` + ``<resource_dir>/python/<platform>``,
///    staged by ``scripts/build_engine_bundle.ps1``.
/// 3. Dev tree: ``engine/`` next to ``desktop/`` with its ``.venv``.
fn engine_layout(resource_dir: Option<&Path>) -> EngineLayout {
    let env_path = |name: &str| {
        std::env::var(name).ok().filter(|v| !v.trim().is_empty()).map(PathBuf::from)
    };
    let packaged_dir = resource_dir
        .map(|res| res.join("engine"))
        .filter(|dir| dir.join("main.py").is_file());
    let packaged = env_path("STATISTICS_ENGINE_DIR").is_none() && packaged_dir.is_some();

    let dir = env_path("STATISTICS_ENGINE_DIR")
        .or(packaged_dir)
        .unwrap_or_else(|| {
            // Dev fallback: desktop/src-tauri -> desktop -> repository root -> engine.
            // A compile-time path, so it is only used when nothing is bundled.
            let dev = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../engine");
            if dev.is_dir() { dev } else { PathBuf::from("engine") }
        });

    let bundled_python = resource_dir.map(|res| {
        let root = res.join("python").join(r_platform_key());
        if cfg!(windows) { root.join("python.exe") } else { root.join("bin").join("python3") }
    });
    let python = env_path("STATISTICS_PYTHON")
        .or(bundled_python.filter(|p| p.is_file()))
        .or_else(|| {
            [dir.join(".venv/Scripts/python.exe"), dir.join(".venv/bin/python")]
                .into_iter()
                .find(|p| p.is_file())
        })
        // Last resort: whatever `python` is on PATH.
        .unwrap_or_else(|| PathBuf::from("python"));

    EngineLayout { dir, python, packaged }
}

/// Drop the Windows extended-length prefix (``\\?\C:\...`` -> ``C:\...``,
/// ``\\?\UNC\server\share`` -> ``\\server\share``). Tauri's ``resource_dir``
/// returns such paths, and they leak into the engine's ``sys.executable``, its
/// working directory and ``STATISTICS_R_HOME``; Rscript then fails to start R
/// ("The system cannot find the path specified").
fn strip_verbatim(path: PathBuf) -> PathBuf {
    let s = path.to_string_lossy();
    if let Some(rest) = s.strip_prefix(r"\\?\UNC\") {
        return PathBuf::from(format!(r"\\{rest}"));
    }
    if let Some(rest) = s.strip_prefix(r"\\?\") {
        let b = rest.as_bytes();
        if b.len() >= 2 && b[0].is_ascii_alphabetic() && b[1] == b':' {
            return PathBuf::from(rest);
        }
    }
    path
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
fn r_home(resource_dir: Option<&Path>, engine_dir: &Path) -> Option<String> {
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
    let candidate = engine_dir.join("r").join(key);
    if candidate.is_dir() {
        Some(candidate.to_string_lossy().into_owned())
    } else {
        None
    }
}

/// Per-launch secret the engine requires as `Authorization: Bearer <token>`
/// (engine/security.py). 256 bits from the OS CSPRNG, hex-encoded.
fn new_engine_token() -> Result<String, String> {
    let mut buf = [0u8; 32];
    getrandom::getrandom(&mut buf).map_err(|e| format!("failed to generate engine token: {e}"))?;
    Ok(buf.iter().map(|b| format!("{b:02x}")).collect())
}

fn spawn_engine(layout: &EngineLayout, r_home: Option<String>) -> Result<(Child, EngineConfig), String> {
    let token = new_engine_token()?;
    let mut cmd = Command::new(&layout.python);
    cmd.args(["main.py", "--auto-port"])
        .current_dir(&layout.dir)
        // Passed by environment, not argv, so it is not visible in process lists.
        .env("MISHKAH_TOKEN", &token)
        .stdout(Stdio::piped())
        .stderr(Stdio::inherit());
    if let Some(home) = r_home {
        cmd.env("STATISTICS_R_HOME", home);
    }
    if layout.packaged {
        // The install directory is read-only: no __pycache__ next to the sources,
        // and ignore any user-site packages so the pinned environment is used.
        cmd.env("PYTHONDONTWRITEBYTECODE", "1").env("PYTHONNOUSERSITE", "1");
    }
    #[cfg(windows)]
    {
        // No console window for the engine in release builds.
        use std::os::windows::process::CommandExt;
        if layout.packaged {
            cmd.creation_flags(0x0800_0000); // CREATE_NO_WINDOW
        }
    }

    let mut child = cmd.spawn().map_err(|e| format!("failed to spawn engine: {e}"))?;

    let stdout = child
        .stdout
        .take()
        .ok_or_else(|| "engine stdout unavailable".to_string())?;
    let mut reader = BufReader::new(stdout);
    let mut line = String::new();

    // Engine prints ENGINE_PORT=<port> once its dataset store is open, or
    // ENGINE_ERROR=<reason> if it cannot open it. Give up fast if the child dies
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
        if let Some(reason) = line.trim().strip_prefix("ENGINE_ERROR=") {
            let _ = child.kill();
            let _ = child.wait();
            return Err(reason.to_string());
        }
        if let Some(port) = line.trim().strip_prefix("ENGINE_PORT=") {
            return Ok((
                child,
                EngineConfig {
                    base_url: format!("http://127.0.0.1:{port}"),
                    token: token.clone(),
                },
            ));
        }
    }
    let _ = child.kill();
    let _ = child.wait();
    Err("The analysis engine stopped while starting. Run the app from a terminal to see why.".to_string())
}

#[tauri::command]
fn engine_config(state: State<'_, EngineState>) -> Option<EngineConfig> {
    state.config.lock().unwrap().clone()
}

#[tauri::command]
fn engine_error(state: State<'_, EngineState>) -> Option<String> {
    state.error.lock().unwrap().clone()
}

/// Stop the engine and every process it started (R workers, for instance).
/// On Windows a plain kill leaves the grandchildren running, which would hold
/// files open while the installer replaces them.
fn stop_engine_tree(mut child: Child) {
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        // By full path, so a PATH entry can't shadow it.
        let taskkill = std::env::var("SystemRoot")
            .map(|root| format!(r"{root}\System32\taskkill.exe"))
            .unwrap_or_else(|_| "taskkill".to_string());
        let _ = Command::new(taskkill)
            .args(["/PID", &child.id().to_string(), "/T", "/F"])
            .creation_flags(0x0800_0000) // CREATE_NO_WINDOW
            .status();
    }
    // Also when taskkill failed, so wait() below can't block on a live process.
    let _ = child.kill();
    let _ = child.wait();
}

/// Stop the engine held in the app state, if any. Safe to call twice.
fn stop_engine_in_state(app: &tauri::AppHandle) {
    if let Some(state) = app.try_state::<EngineState>() {
        let child = state.child.lock().unwrap().take();
        if let Some(child) = child {
            stop_engine_tree(child);
        }
    }
}

/// Called by the frontend before an update is installed, so the installer can
/// replace the engine's files.
#[tauri::command]
fn stop_engine(app: tauri::AppHandle) {
    stop_engine_in_state(&app);
}

/// How this copy of the app was installed: "nsis", "msi", "app", "deb", or
/// "dev" for a build that no bundler produced.
#[tauri::command]
fn install_kind() -> &'static str {
    kind_name(tauri::utils::platform::bundle_type())
}

fn kind_name(bundle: Option<tauri::utils::config::BundleType>) -> &'static str {
    use tauri::utils::config::BundleType;
    match bundle {
        Some(BundleType::Nsis) => "nsis",
        Some(BundleType::Msi) => "msi",
        Some(BundleType::App) => "app",
        Some(BundleType::Deb) => "deb",
        _ => "dev",
    }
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

#[cfg(test)]
mod tests {
    use super::{kind_name, strip_verbatim};
    use std::path::PathBuf;
    use tauri::utils::config::BundleType;

    #[test]
    fn kind_names() {
        assert_eq!(kind_name(Some(BundleType::Nsis)), "nsis");
        assert_eq!(kind_name(Some(BundleType::Msi)), "msi");
        assert_eq!(kind_name(Some(BundleType::App)), "app");
        assert_eq!(kind_name(Some(BundleType::Deb)), "deb");
        assert_eq!(kind_name(Some(BundleType::Rpm)), "dev");
        assert_eq!(kind_name(None), "dev");
    }

    /// Count running PING.EXE processes started with the marker count argument.
    #[cfg(windows)]
    fn marker_pings() -> usize {
        let out = std::process::Command::new("powershell")
            .args([
                "-NoProfile",
                "-Command",
                "(Get-CimInstance Win32_Process -Filter \"Name='PING.EXE'\" | Where-Object { $_.CommandLine -like '*-n 37 127.0.0.1*' } | Measure-Object).Count",
            ])
            .output()
            .expect("powershell runs");
        String::from_utf8_lossy(&out.stdout).trim().parse().unwrap_or(0)
    }

    #[cfg(windows)]
    #[test]
    #[ignore = "spawns real processes; run with --ignored"]
    fn stop_engine_tree_ends_children() {
        use std::os::windows::process::CommandExt;
        let child = std::process::Command::new("cmd")
            .raw_arg("/c \"start /b ping -n 37 127.0.0.1 & ping -n 37 127.0.0.1\"")
            .creation_flags(0x0800_0000)
            .stdout(std::process::Stdio::null())
            .spawn()
            .expect("cmd starts");
        std::thread::sleep(std::time::Duration::from_secs(2));
        assert!(marker_pings() >= 1, "the child pings should be running before the stop");
        super::stop_engine_tree(child);
        std::thread::sleep(std::time::Duration::from_secs(1));
        assert_eq!(marker_pings(), 0, "stop_engine_tree left child processes running");
    }

    #[test]
    fn strips_extended_length_prefixes() {
        let p = |s: &str| PathBuf::from(s);
        assert_eq!(strip_verbatim(p(r"\\?\C:\Users\a\Mishkah Stats")), p(r"C:\Users\a\Mishkah Stats"));
        assert_eq!(strip_verbatim(p(r"\\?\UNC\server\share\app")), p(r"\\server\share\app"));
        assert_eq!(strip_verbatim(p(r"C:\plain")), p(r"C:\plain"));
        // Device paths that are not drive letters are left alone.
        assert_eq!(strip_verbatim(p(r"\\?\Volume{abc}\x")), p(r"\\?\Volume{abc}\x"));
    }
}

pub fn run() {
    tauri::Builder::default()
        // The updater exits the process itself when it installs, which skips
        // RunEvent::Exit, and its Builder has no before-exit hook; the frontend
        // calls `stop_engine` first.
        .plugin(tauri_plugin_updater::Builder::new().build())
        .plugin(tauri_plugin_process::init())
        // Opens the About screen's links in the system browser.
        .plugin(tauri_plugin_opener::init())
        .manage(EngineState {
            config: Mutex::new(None),
            error: Mutex::new(None),
            child: Mutex::new(None),
        })
        .setup(|app| {
            let handle = app.handle().clone();
            #[cfg(target_os = "windows")]
            disable_browser_accelerators(&handle);
            let resource_dir = app.path().resource_dir().ok().map(strip_verbatim);
            let layout = engine_layout(resource_dir.as_deref());
            let r_home = r_home(resource_dir.as_deref(), &layout.dir);
            match spawn_engine(&layout, r_home) {
                Ok((child, config)) => {
                    let state: State<'_, EngineState> = handle.state();
                    *state.config.lock().unwrap() = Some(config);
                    *state.child.lock().unwrap() = Some(child);
                }
                Err(e) => {
                    eprintln!("engine spawn failed: {e}");
                    let state: State<'_, EngineState> = handle.state();
                    *state.error.lock().unwrap() = Some(e);
                }
            }
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![engine_config, engine_error, stop_engine, install_kind])
        .build(tauri::generate_context!())
        .expect("error while building tauri application")
        .run(|app_handle, event| {
            // Kill the engine sidecar when the shell exits so no orphan python
            // process keeps the port / DuckDB lock held.
            if matches!(event, tauri::RunEvent::Exit) {
                stop_engine_in_state(app_handle);
            }
        });
}
