// Mishkah Stats — Tauri shell.
// Spawns the Python engine sidecar, reads the port it announces on stdout,
// exposes it to the frontend via the `engine_config` command.

use std::io::{BufRead, BufReader};
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Mutex;
use std::time::{Duration, Instant};

use serde::Serialize;
use tauri::{Emitter, Manager, State};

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
    /// True while the engine is being started (on a background thread, so the
    /// window can show the splash screen meanwhile).
    starting: AtomicBool,
    /// The app is closing: an engine that finishes starting now is stopped.
    exiting: AtomicBool,
}

/// A `.mishkah` project the app was asked to open (double-click, "Open with"),
/// waiting for the frontend to read it.
struct OpenedProject {
    /// Path given by the OS, not yet taken by the frontend.
    pending: Mutex<Option<PathBuf>>,
    /// Path the frontend took; only this file can be read by `opened_project_bytes`.
    taken: Mutex<Option<PathBuf>>,
}

/// The first `.mishkah` file among the arguments after the program name.
/// Windows and Linux pass a double-clicked file as an argument.
fn project_arg<I, S>(args: I) -> Option<PathBuf>
where
    I: IntoIterator<Item = S>,
    S: Into<std::ffi::OsString>,
{
    args.into_iter().skip(1).map(|a| PathBuf::from(a.into())).find(|p| {
        p.extension()
            .and_then(|e| e.to_str())
            .is_some_and(|e| e.eq_ignore_ascii_case("mishkah"))
    })
}

/// Queue a project to open and tell a running frontend about it.
fn queue_project(app: &tauri::AppHandle, path: PathBuf) {
    let state: State<'_, OpenedProject> = app.state();
    *state.pending.lock().unwrap() = Some(strip_verbatim(path));
    let _ = app.emit("project-opened", ());
    if let Some(win) = app.get_webview_window("main") {
        let _ = win.unminimize();
        let _ = win.set_focus();
    }
}

/// The file name of the project waiting to be opened, if any. Taking it moves
/// it to `taken`, so it is opened once.
#[tauri::command]
fn take_opened_project(state: State<'_, OpenedProject>) -> Option<String> {
    let path = state.pending.lock().unwrap().take()?;
    let name = path.file_name().map(|n| n.to_string_lossy().into_owned());
    *state.taken.lock().unwrap() = Some(path);
    name
}

/// The bytes of the project last taken by `take_opened_project`.
#[tauri::command]
fn opened_project_bytes(state: State<'_, OpenedProject>) -> Result<tauri::ipc::Response, String> {
    let path = state.taken.lock().unwrap().take().ok_or("No project is waiting to be opened.")?;
    std::fs::read(&path)
        .map(tauri::ipc::Response::new)
        .map_err(|e| format!("Could not read {}: {e}", path.display()))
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

/// Whether the engine is still starting; the frontend waits until it is not.
#[tauri::command]
fn engine_starting(state: State<'_, EngineState>) -> bool {
    state.starting.load(Ordering::SeqCst)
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
        state.exiting.store(true, Ordering::SeqCst);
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

/// Asks where to save an export and writes it there. The webview sends the
/// file's bytes as the raw request body and the suggested file name,
/// URI-encoded, in the `x-file-name` header. Returns the chosen path, or
/// `None` when the user cancels.
#[tauri::command]
async fn save_export(
    app: tauri::AppHandle,
    request: tauri::ipc::Request<'_>,
) -> Result<Option<String>, String> {
    use tauri_plugin_dialog::DialogExt;
    let tauri::ipc::InvokeBody::Raw(bytes) = request.body() else {
        return Err("save_export expects the file's bytes as the request body".into());
    };
    let name = request
        .headers()
        .get("x-file-name")
        .and_then(|v| v.to_str().ok())
        .map(decode_uri_component)
        .filter(|n| !n.trim().is_empty())
        .unwrap_or_else(|| "export".into());
    let mut dialog = app.dialog().file().set_file_name(&name);
    if let Some(ext) = extension_of(&name) {
        dialog = dialog.add_filter(format!("{} file", ext.to_uppercase()), &[ext]);
    }
    let Some(chosen) = dialog.blocking_save_file() else {
        return Ok(None);
    };
    let path = chosen.into_path().map_err(|e| e.to_string())?;
    std::fs::write(&path, bytes)
        .map_err(|e| format!("Could not save {}: {e}", path.display()))?;
    Ok(Some(path.display().to_string()))
}

/// The extension after the last dot, if it is a plain short one ("csv", "png").
fn extension_of(name: &str) -> Option<&str> {
    let (stem, ext) = name.rsplit_once('.')?;
    let plain = !stem.is_empty()
        && (1..=8).contains(&ext.len())
        && ext.chars().all(|c| c.is_ascii_alphanumeric());
    plain.then_some(ext)
}

/// Reverses JavaScript's `encodeURIComponent`.
fn decode_uri_component(s: &str) -> String {
    let b = s.as_bytes();
    let mut out = Vec::with_capacity(b.len());
    let mut i = 0;
    while i < b.len() {
        if b[i] == b'%' && i + 2 < b.len() {
            let hex = std::str::from_utf8(&b[i + 1..i + 3]).ok();
            if let Some(byte) = hex.and_then(|h| u8::from_str_radix(h, 16).ok()) {
                out.push(byte);
                i += 3;
                continue;
            }
        }
        out.push(b[i]);
        i += 1;
    }
    String::from_utf8_lossy(&out).into_owned()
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
    use super::{kind_name, project_arg, strip_verbatim};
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
    fn decodes_uri_components() {
        assert_eq!(super::decode_uri_component("my%20data.csv"), "my data.csv");
        assert_eq!(super::decode_uri_component("%D8%A8%D9%8A%D8%A7%D9%86%D8%A7%D8%AA.csv"), "بيانات.csv");
        assert_eq!(super::decode_uri_component("100%"), "100%");
        assert_eq!(super::decode_uri_component("a%zzb"), "a%zzb");
        assert_eq!(super::decode_uri_component("%é.csv"), "%é.csv");
    }

    #[test]
    fn finds_the_project_argument() {
        assert_eq!(project_arg(["app.exe"]), None);
        assert_eq!(project_arg(["app.exe", "--flag", "notes.txt"]), None);
        assert_eq!(
            project_arg(["app.exe", r"C:\Users\a\My Study.MISHKAH"]),
            Some(PathBuf::from(r"C:\Users\a\My Study.MISHKAH"))
        );
        // The program itself is never taken, even with that extension.
        assert_eq!(project_arg(["x.mishkah", "b.mishkah"]), Some(PathBuf::from("b.mishkah")));
    }

    #[test]
    fn finds_plain_extensions() {
        assert_eq!(super::extension_of("data.csv"), Some("csv"));
        assert_eq!(super::extension_of("figure_6x4in.svg"), Some("svg"));
        assert_eq!(super::extension_of("v1.2 notes"), None);
        assert_eq!(super::extension_of(".hidden"), None);
        assert_eq!(super::extension_of("noext"), None);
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
        // Must be the first plugin. A second launch (double-clicking a project
        // while the app is open) hands its arguments to this instance and exits,
        // so a second engine never starts.
        .plugin(tauri_plugin_single_instance::init(|app, argv, _cwd| {
            if let Some(path) = project_arg(argv) {
                queue_project(app, path);
            } else if let Some(win) = app.get_webview_window("main") {
                let _ = win.unminimize();
                let _ = win.set_focus();
            }
        }))
        // The updater exits the process itself when it installs, which skips
        // RunEvent::Exit, and its Builder has no before-exit hook; the frontend
        // calls `stop_engine` first.
        .plugin(tauri_plugin_updater::Builder::new().build())
        .plugin(tauri_plugin_process::init())
        // Opens the About screen's links in the system browser.
        .plugin(tauri_plugin_opener::init())
        // The save-as dialog for exports (`save_export`).
        .plugin(tauri_plugin_dialog::init())
        .manage(EngineState {
            config: Mutex::new(None),
            error: Mutex::new(None),
            child: Mutex::new(None),
            starting: AtomicBool::new(true),
            exiting: AtomicBool::new(false),
        })
        .manage(OpenedProject {
            pending: Mutex::new(project_arg(std::env::args_os()).map(strip_verbatim)),
            taken: Mutex::new(None),
        })
        .setup(|app| {
            let handle = app.handle().clone();
            #[cfg(target_os = "windows")]
            disable_browser_accelerators(&handle);
            let resource_dir = app.path().resource_dir().ok().map(strip_verbatim);
            let layout = engine_layout(resource_dir.as_deref());
            let r_home = r_home(resource_dir.as_deref(), &layout.dir);
            // Started off the main thread: waiting here for the engine to report
            // its port (several seconds) kept the window black, with no splash.
            std::thread::spawn(move || {
                let started = spawn_engine(&layout, r_home);
                let state: State<'_, EngineState> = handle.state();
                match started {
                    Ok((child, config)) => {
                        // Checked under the child lock, which closing also takes
                        // after setting `exiting`, so the engine is never left behind.
                        let mut slot = state.child.lock().unwrap();
                        if state.exiting.load(Ordering::SeqCst) {
                            drop(slot);
                            stop_engine_tree(child);
                        } else {
                            *state.config.lock().unwrap() = Some(config);
                            *slot = Some(child);
                        }
                    }
                    Err(e) => {
                        eprintln!("engine spawn failed: {e}");
                        *state.error.lock().unwrap() = Some(e);
                    }
                }
                state.starting.store(false, Ordering::SeqCst);
            });
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![
            engine_config,
            engine_starting,
            engine_error,
            stop_engine,
            install_kind,
            save_export,
            take_opened_project,
            opened_project_bytes
        ])
        .build(tauri::generate_context!())
        .expect("error while building tauri application")
        .run(|app_handle, event| {
            // Kill the engine sidecar when the shell exits so no orphan python
            // process keeps the port / DuckDB lock held.
            if matches!(event, tauri::RunEvent::Exit) {
                stop_engine_in_state(app_handle);
            }
            // macOS passes a double-clicked file as an Opened event, not an argument.
            #[cfg(any(target_os = "macos", target_os = "ios"))]
            if let tauri::RunEvent::Opened { urls } = &event {
                if let Some(path) = urls.iter().filter_map(|u| u.to_file_path().ok()).find(|p| {
                    p.extension().and_then(|e| e.to_str()).is_some_and(|e| e.eq_ignore_ascii_case("mishkah"))
                }) {
                    queue_project(app_handle, path);
                }
            }
        });
}
