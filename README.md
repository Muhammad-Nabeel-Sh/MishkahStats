# Statistics Desktop

Cross-platform desktop statistics application (SPSS-like: Data Editor → Analysis Dialogs → Output Viewer),
migrating the Streamlit mini-apps in `../Statistics WebApp` to Tauri + Svelte + Python/DuckDB.

See `MIGRATION_PLAN.md` in the Streamlit repo for the full phased plan.

## Layout

```
engine/     Python FastAPI sidecar: DuckDB datasets + statistical computations
frontend/   Svelte 5 + TypeScript UI (Data Editor, dialogs, Output Viewer)
desktop/    Tauri 2 shell (spawns engine, native window, packaging)
shared/     JSON schemas (result contract)
scripts/    dev utilities + golden comparison vs legacy Streamlit app
```

## Dev quickstart

```sh
# 1. Engine (once)
cd engine
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python main.py --port 8765

# 2. Frontend (browser-only dev)
cd frontend
npm install
npm run dev            # http://localhost:1420

# 3. Full desktop shell (once Rust deps are cached)
cd desktop
npm install            # @tauri-apps/cli
npx tauri dev          # spawns engine + frontend, opens native window
```

The engine reads built-in datasets from the legacy repo's `datasets/` folder (read-only).
Override with env var `STATSDESKTOP_LEGACY_DATASETS`.
