# Running Statistics Desktop

Three ways to run the app. The **full desktop shell** is the normal way to use
it; the browser dev flow is for quick frontend iteration.

Prerequisites (one-time):

```sh
# Engine Python deps
cd engine
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt

# Frontend deps
cd ../frontend
npm install

# Desktop shell deps
cd ../desktop
npm install
```

The bundled R runtime lives at `engine/r/<platform>/` and is detected
automatically — **no system R install is required**. `/api/r/health` reports
`bundled: true`.

---

## Option B — Full desktop shell (recommended)

Tauri builds the frontend, launches the native window, and **spawns the Python
engine itself** (on a random port, injected into the frontend). You do **not**
start the engine manually.

```sh
cd desktop
npm run tauri dev
```

What happens:

1. `beforeDevCommand` runs `npm run dev --prefix ../frontend` (Vite on
   `http://localhost:1420`).
2. Cargo compiles the Tauri shell (first run is slower; later runs are cached).
3. A native **Statistics Desktop** window opens.
4. The shell spawns `engine/.venv/Scripts/python.exe main.py --auto-port`,
   reads `ENGINE_PORT=<port>` from stdout (printed once the dataset store is
   open), and exposes it to the frontend. If the engine prints
   `ENGINE_ERROR=<reason>` or exits instead, the app shows that reason.

To produce an installer instead of a dev build:

```sh
cd desktop
npm run tauri build
```

> Important: the desktop shell's engine uses the default DuckDB at
> `~/.statistics-desktop/datasets.duckdb`. If a standalone engine is already
> running on the default data dir, stop it first (see Troubleshooting) or it
> will fail to acquire the DuckDB lock.

---

## Option A — Browser dev (one command)

Needs no Rust or C++ tools.

```sh
cd frontend
npm run dev          # http://localhost:1420
```

The dev server also keeps the engine running on port 8765
(`frontend/engine-autostart.ts`): it starts one if none answers, starts it again
if it stops, and stops the engine it started when you stop the dev server. An
engine you started yourself is left alone, so to run one by hand (for example
with other flags), start it first:

```sh
cd engine
.venv\Scripts\python main.py --port 8765
```

In browser dev there is no injected `window.__ENGINE__`, so the frontend falls
back to `http://127.0.0.1:8765`. Open `http://localhost:1420`.

The engine also accepts `--data-dir <path>` and `--legacy-dir <path>` to point
at a different DuckDB file / legacy datasets folder.

---

## Option C — Production build (installer)

A release installer must run on a machine with no Python or R. It ships three
resource folders next to the app binary:

| Resource | Contents | Staged by |
|---|---|---|
| `r/<platform>` | bundled R + pinned library | `scripts/build_r_bundle.ps1` → `engine/r/<platform>` |
| `python/<platform>` | relocatable CPython ([python-build-standalone](https://github.com/astral-sh/python-build-standalone/releases)) with `engine/requirements.txt` installed | `scripts/build_engine_bundle.ps1` |
| `engine` | engine sources and data (no `.venv`, tests, caches, local DuckDB files) | `scripts/build_engine_bundle.ps1` |

```powershell
# 1. R runtime (once per platform)
./scripts/build_r_bundle.ps1 -RHome "C:\Program Files\R\R-4.6.1"

# 2. Python + engine staging, then the installer (tauri build with the
#    release resources overlay desktop/src-tauri/tauri.bundle.conf.json)
./scripts/build_engine_bundle.ps1 `
    -PythonUrl   <...-x86_64-pc-windows-msvc-install_only.tar.gz URL> `
    -PythonSha256 <its published sha256>
```

A full interpreter is shipped instead of a frozen executable because the script
runner starts user code with `sys.executable`. At launch the shell
(`lib.rs::engine_layout`) prefers `STATISTICS_ENGINE_DIR` / `STATISTICS_PYTHON`,
then the packaged resources, then the dev tree (`engine/.venv`).

Plain `npm run tauri build` (without the overlay) still works for local
testing, but that build only runs on a machine that has this repository's
`engine/.venv`.

### Engine security

The shell generates a random token per launch and passes it to the engine in
`STATSDESKTOP_TOKEN`; every request must send `Authorization: Bearer <token>`.
The engine also rejects foreign `Origin`s and non-loopback `Host` headers
(`engine/security.py`). Running the engine by hand (`python main.py`) without a
token is browser-dev mode: only the Vite origin `http://localhost:1420` is
allowed. Add origins with `STATSDESKTOP_ALLOWED_ORIGINS` (comma-separated).

---

## R-backed features

- Bundled runtime: `engine/r/win-x64/` (Windows), built with
  `scripts/build_r_bundle.ps1 -RHome <R install>` (`build_r_bundle.sh` on
  macOS/Linux).
- **Locked library.** Packages are installed from the dated CRAN snapshot in
  `engine/r/manifest.json` (`cran_snapshot`, served by Posit Package Manager
  with binaries for every platform) by `scripts/install_r_packages.R`. The
  exact result, every package and version, is `engine/r/r-lock.json`; a
  bundle build (and CI) fails unless its library matches the lock. To move to
  a newer snapshot: change the date, rebuild with `-WriteLock`
  (`--write-lock`), which regenerates the lock and syncs the manifest
  (`scripts/sync_r_manifest.py`), then rerun the tests and the validation
  dossier.
- **macOS:** the Package Manager/CRAN binary of `gdtools` (used by `flextable`
  for Word/PowerPoint tables) links against XQuartz's X11 libraries
  (`/opt/X11/lib`). Install XQuartz (`brew install --cask xquartz`) to build or
  run the macOS bundle; CI does the same.
- Override the runtime location with `STATISTICS_R_HOME` if needed.
- Analyses run on a job queue with `STATISTICS_JOB_WORKERS` workers (default
  `min(4, CPUs)`) and can be cancelled from the analysis dialog. R calls stop
  after `STATISTICS_R_TIMEOUT` seconds (default 1800) as a safety net only.
- The Tauri launcher also sets `STATISTICS_R_HOME` from the packaged
  `resources/r/<platform>` when present.
- Meta-analysis, survival/prediction, and publication-table features call R via
  the engine; if R is missing they return HTTP 503 and the UI degrades. The 95
  Python→R **standardized** tests instead fall back to their Python
  implementation. Every result's `provenance` records which engine ran, and a
  fallback after an R *error* adds a visible warning to the result.

---

## Preset datasets

`engine/data/datasets/` contains the bundled illustrative datasets (one per
analysis domain), described by `engine/data/datasets.json` with provenance,
license and `recommended_for`. They are auto-registered at engine startup and
appear on the Data page with their source/license. Analysis pages have a
**Load example** button that selects the recommended dataset.

Regenerate / refresh them (needs the bundled R runtime for the R-package
exports and network for the UCI downloads):

```sh
python scripts/fetch_datasets.py
```

This rewrites the CSVs and `engine/data/datasets/LICENSES.md`.

---

## Tests

```sh
# Engine (pytest) — R-backed tests run when the bundled runtime is present
cd engine
.venv\Scripts\python -m pytest

# Frontend (vitest)
cd frontend
npm test
```

---

## Troubleshooting

**Stale engine / 404 on new endpoints.** An old engine process may still hold a
port. Find and stop it, then restart:

```powershell
netstat -ano | findstr :8765           # note the PID
Stop-Process -Id <PID> -Force
```

**`Cannot open file ... datasets.duckdb ... used by another process`.** Two
engines are sharing the default data dir. Stop the standalone engine before
starting the desktop shell (or give one of them a different `--data-dir`).

**``linker `link.exe` not found``.** Rust needs the MSVC linker. Open Visual Studio
Installer, choose Modify on your Build Tools, and add **Desktop development with
C++** (VS Code does not provide it).

**Desktop window doesn't open.** Check the Tauri/Cargo output in the terminal.
Ensure the WebView2 runtime is installed on Windows. The first `cargo` build can
take several minutes.

**Frontend shows "engine unreachable".** The engine isn't running or the port
changed. In browser dev, read the `[engine]` lines in the `npm run dev` terminal
and confirm `http://127.0.0.1:8765/health` responds; in the desktop shell, restart
`npm run tauri dev`. If the desktop shell's engine could not start at all, the
banner gives the reason instead (usually another engine holding the dataset store).

**R not detected.** Confirm `engine/r/<platform>/bin/Rscript` exists and
`GET /api/r/health` returns `r_available: true`. Rebuild the bundle with the
build script if not.
