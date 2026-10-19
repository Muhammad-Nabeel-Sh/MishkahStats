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
   reads `ENGINE_PORT=<port>` from stdout, and exposes it to the frontend.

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

## Option A — Browser dev (engine + frontend separately)

Use this when iterating on the frontend only.

```sh
# Terminal 1 — engine (fixed port 8765)
cd engine
.venv\Scripts\python main.py --port 8765

# Terminal 2 — frontend
cd frontend
npm run dev          # http://localhost:1420
```

In browser dev there is no injected `window.__ENGINE__`, so the frontend falls
back to `http://127.0.0.1:8765`. Open `http://localhost:1420`.

The engine also accepts `--data-dir <path>` and `--legacy-dir <path>` to point
at a different DuckDB file / legacy datasets folder.

---

## Option C — Production build

```sh
cd frontend && npm run build       # emits frontend/dist
cd ../desktop && npm run tauri build
```

---

## R-backed features

- Bundled runtime: `engine/r/win-x64/` (Windows), built with
  `scripts/build_r_bundle.ps1 -RHome <R install>` (see `engine/r/manifest.json`).
- Override the runtime location with `STATISTICS_R_HOME` if needed.
- The Tauri launcher also sets `STATISTICS_R_HOME` from the packaged
  `resources/r/<platform>` when present.
- Meta-analysis, survival/prediction, and publication-table features call R via
  the engine; if R is missing they return HTTP 503 and the UI degrades. The 95
  Python→R **standardized** tests instead fall back automatically to their
  Python implementation.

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

**Desktop window doesn't open.** Check the Tauri/Cargo output in the terminal.
Ensure the WebView2 runtime is installed on Windows. The first `cargo` build can
take several minutes.

**Frontend shows "engine unreachable".** The engine isn't running or the port
changed. In browser dev, confirm `http://127.0.0.1:8765/health` responds; in the
desktop shell, restart `npm run tauri dev`.

**R not detected.** Confirm `engine/r/<platform>/bin/Rscript` exists and
`GET /api/r/health` returns `r_available: true`. Rebuild the bundle with the
build script if not.
