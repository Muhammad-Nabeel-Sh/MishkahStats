# Dead Code & Unnecessary Files — Full Audit Report

> Read-only audit performed 2026-12-16. No files were changed as part of the audit itself.
> This page documents the findings so they can be acted on (or deliberately ignored) one by one.

## 1. Dead source code (git-tracked, would need a commit to remove)

### Engine (Python)

| Item | Evidence |
|---|---|
| `engine\r_modules\survival.py` | Whole module is dead. The only `r_modules` import anywhere is `meta_analysis` in `routers\meta.py` (lines 43, 57, 80). `survival.py`'s 13 R-action wrappers are all reachable directly via `r_bridge.run_r`, so nothing loses function if it goes. |
| `engine\analyzer.py` line 417 — `def _diag(...)` | Never called anywhere in the repo; the registry uses the explicit constants defined below it (`DIAG_DV`, `DIAG_GROUP`, `DIAG_PRED`, `DIAG_PREDS2`, lines 431–439). |

> **Structural warning:** `engine\tests\` is *not* a test suite — it is the
> production statistics library (~30 modules imported by `analyzer.py` via
> `from tests.quality import ...`, `from tests.preparation import ...`, etc.).
> Only `engine\tests_auto\` is actual pytest code. Do not prune `engine\tests\`
> by name. Also, all `*_methods.py`/`*_details.py` pairs are alive via the
> dynamic registries `r_registry_extra.py` and `r_migration.py`, including
> `registry_details_legacy.py` (merged field-by-field into
> `registry_details.py` lines 1965–1969).

### Frontend (Svelte/TS)

| Item | Evidence |
|---|---|
| `frontend\src\lib\components\OldLogo.svelte` | Never imported; only mention is a comment in `Logo.svelte` line 3. Its own header says "kept for reference (not used)". Tracked in git, so removal requires a git delete. |
| `frontend\src\lib\api.ts` — ~31 unused API wrappers | `getRecommendedDataset`, `replaceDataset`, `getCalculators`, the whole epi suite (`epiCumulativeIncidence` … `epiKMCompeting`), and the R/automation/report wrappers (`getRActions`, `rCompute`, `reportCompute`, `runScript`, `getScriptSdk`, `scriptBatch`, `getPipeline`, `runPipeline`, `getOutputEntries`, …). Each appears only at its own definition — no page, component, test, or e2e spec calls them. Possibly deliberate "future surface" — judgment call. |
| `frontend\src\lib\health.ts` — `stopHealthPolling` (line 19) | Defined, never called (nothing ever stops health polling). |
| `frontend\src\lib\report\store.ts` — `addTable` (line 158) | Never called; pages use `addTablesFromResult` / `addFigure`. |
| `frontend\src\lib\components\SplashScreen.svelte` — `tagline` prop | No caller ever passes it (only the prop is dead, not the component). |

### Desktop (Tauri)

| Item | Evidence |
|---|---|
| `serde_json = "1"` in `desktop\src-tauri\Cargo.toml` (line 18) | Never used in `src\` (only `serde::Serialize`); `git log -S "serde_json"` shows it was never used. create-tauri-app template leftover. Verify with a build before removing, in case a Tauri macro expansion references it. |
| `desktop\src-tauri\icons\android\` (38 files) + `icons\ios\` (24 files) | No mobile target exists: no `bundle.android`/`bundle.ios` config, no `gen\android` project, no doc mentions. Raw `tauri icon` output for platforms the app doesn't build. |
| `icons\Square*Logo.png` (9 files) + `icons\StoreLogo.png` | Windows-Store (MSIX) icons; bundle targets are NSIS/MSI/DMG/DEB and `bundle.icon` lists only 32/128/128@2x/.icns/.ico. |
| Minor: `icons\64x64.png`, `icons\icon.png` | Not in the `bundle.icon` list (conventional `tauri icon` output; low risk, but standard to keep). |

### One-off scripts (`scripts\`) — migration/dev scaffolding, referenced by nothing

| Item | Evidence |
|---|---|
| `scripts\compare_batch1.py` … `compare_batch5.py` | Superseded — golden checks now live in `engine\tests_auto\test_golden_batch1.py` ("promoted from scripts/compare_batch1.py"). No CI/doc references. |
| `scripts\compare_factor.py` | Zero external references. |
| `scripts\compare_legacy.py` | Only a docstring mention in `engine\tests\parametric.py` line 5; nothing executes it. |
| `scripts\compare_streamlit.py` | Hard-codes an external checkout (`D:\Projects\Statistics WebApp`, line 12); cannot run standalone; unreferenced. |
| `scripts\export_finder_data.py` | Same — one-off export from the legacy webapp; unreferenced. |
| `scripts\migrate_legacy_definitions.py` | Referenced only in provenance comments (`engine\finder.py` line 13; header of the *generated* `engine\registry_details_legacy.py`). Judgment call: keep until that provenance header no longer matters. |

All other scripts (`build_engine_bundle.ps1/.sh`, `build_r_bundle.ps1/.sh`,
`relocate_r.sh`, `linux_deb_depends.sh`, `make_latest_json.py`,
`generate_validation_dossier.py`, `generate_third_party_notices.py`,
`generate_power_reference.R`, `generate_power_extra_reference.R`,
`install_r_packages.R`, `fetch_datasets.py`, `release_versions.py`,
`sync_r_manifest.py`) are wired into CI workflows, docs, bundle scripts, or
tests — **keep**.

### Tracked assets with no references

| Item | Evidence |
|---|---|
| `assets\logo\old-logo-1024.png`, `assets\logo\old-logo.svg` | Superseded brand mark, unreferenced. |
| `assets\logo\logo-01-bell-histogram.svg`, `logo-02-sigma-curve.svg`, `logo-03-scatter-trend.svg`, `logo-04-boxplot.svg`, `assets\logo\preview.html` | Design exploration; only referenced by each other (the four SVGs appear only inside `preview.html`, and nothing references `preview.html`). |
| `assets\logo\app-icon-1024.png` + root `icon-source.png` | Both unreferenced icon sources; likely redundant with each other — keep one (probably `icon-source.png`, the conventional `tauri icon` input). |
| `website\old-logo.svg` | Unreferenced within `website\` (index.html/app.js use `logo.svg`). |

## 2. Untracked artifacts & caches (safe to delete locally, no commit needed)

| Item | Notes |
|---|---|
| `.devdata2\` … `.devdata11\` (~66 MB) | Stale `datasets.duckdb`(+`.wal`) copies, nothing references them. ⚠️ Keep `.devdata\engine` — it is the `--data-dir` used by the `engine-dev` config in `.claude\launch.json`. |
| `engine\Rplots.pdf` | Stray R default-graphics output (4.4 KB), git-ignored. |
| `Tidy vs Wide\` | Ignored via a *local* `.git\info\exclude` entry (line 9, not `.gitignore`); contains `Long.csv`/`Wide.csv`. The only mention (`engine\tests_auto\test_prep_reshape.py` docstring) uses inline DataFrames, not this folder. Delete the folder and the exclude entry. |
| `frontend\.devbuild.log`, `frontend\dev-server.log` | Stale build log / crashed dev-server session; both ignored and untracked. |
| Root `node_modules\` | Contains only a stray `.vite` cache; no root `package.json` exists. |
| `engine\.e2e-data\` | Stale DuckDB store; Playwright uses `os.tmpdir()/mishkah-stats-e2e`, not this folder. |
| `.superpowers\`, all `__pycache__\`, `engine\.pytest_cache\` | Ignored working files/caches. |
| Regenerable — delete only to reclaim space: `engine\r\win-x64\` (~1 GB, rebuilt by `scripts\build_r_bundle.ps1`), `desktop\src-tauri\target\` & `bundle-resources\`, `engine\data\datasets.duckdb`(+`.wal`), `frontend\dist\`. | |

## 3. Space reclamation — biggest win

`.claude\worktrees\` is **~9.8 GB** of stale worktrees, 4 registered under this
repo (two already dangling — directories gone, registrations remain). Remove
via git, not plain delete:

```bash
git worktree remove .claude/worktrees/infallible-blackburn-29db1d
git worktree remove .claude/worktrees/release-0.9.0
git worktree prune   # cleans up the two dangling registrations
```

(An external `D:\Projects\StatisticsDesktop-gbr` worktree also exists —
separate from this folder, decide separately.)

## 4. Looks dead but is alive — do NOT remove

- `frontend\engine-autostart.ts` (imported by `vite.config.ts`), `frontend\src\lib\result-contract.ts` (generated + imported), `frontend\src\lib\markdown.js`/`markdown.d.ts`, `frontend\dist\` (Tauri `frontendDist` target), loose `*.test.ts` files outside `__tests__` (vitest default glob collects them)
- All `engine` `*_details.py`/`*_methods.py` pairs, `registry_details_legacy.py` (merged into `registry_details.py`), `pipeline_examples.py` (served at `/api/pipelines/examples`), `script_examples_r.py`, the `graph_builder_*` family, `cdisc.py` (dynamically imported via `__import__("cdisc")` in `analyzer.py` line 830), `engine\tests\` package (production code), `lilliefors.py`, `quality_methods.py`, `reshape_groups.py`
- `shared\result.schema.json`, `shared\format_vectors.json`, `shared\summary_tests.json`, `engine\release_defaults.json`, `engine\validation_tiers.json` (all consumed by code/tests/build scripts — verified)
- All `engine\r_scripts\*.R` (auto-sourced by `dispatch.R` lines 8–10, invoked by action id, not filename)
- `paper\` (referenced by `docs\ROADMAP.md`), `website\` (referenced by docs + `engine\tests_auto\test_website_numbers.py`), `assets\logo\logo.svg` (master file named in `Logo.svelte`)
- `desktop\src-tauri\tauri.bundle.conf.json` (passed via `--config` by both bundle scripts), `capabilities\default.json`, `desktop\package.json` — all wired in
- `engine\tests\__init__.py`, `engine\validation\__init__.py`, `engine\routers\__init__.py`, `engine\r_modules\__init__.py`, `engine\scripting\__init__.py` — functional package markers, keep (including `r_modules\__init__.py` even if `survival.py` is deleted)

**Minor notes:**

- Playwright e2e (`frontend\test:e2e`, `frontend\e2e\data-tables.spec.ts`) is
  never run by any CI workflow — CI runs only vitest + the production build.
  Not a dead-file issue, but the e2e suite is currently unexercised in CI.
- `.gitignore` lists three generated `tauri.*.conf.json` variants
  (`tauri.linux-deps.conf.json`, `tauri.no-updater.conf.json`,
  `tauri.update-test.conf.json`) that do not currently exist — they are
  build-time outputs, so the entries are intentional.
- `desktop\src-tauri\gen\schemas\*` is tracked but auto-regenerated by
  `tauri-build` on every build (normal to keep; noted only).

## Bottom line

The codebase is remarkably clean. The full inventory of actionable findings:

- **Engine:** 2 items — `engine\r_modules\survival.py` (dead module) and
  `analyzer.py:417 _diag` (dead function)
- **Frontend:** 1 dead component (`OldLogo.svelte`), 3 dead exports
  (`stopHealthPolling`, `addTable`, `SplashScreen.tagline` prop), ~31 unused
  API wrappers in `api.ts`
- **Desktop:** mobile/store icon leftovers (`icons\android\`, `icons\ios\`,
  `Square*Logo.png`, `StoreLogo.png`) and an unused `serde_json` Cargo
  dependency
- **Scripts:** 8 orphaned one-off/migration harnesses (`compare_batch1–5.py`,
  `compare_factor.py`, `compare_legacy.py`, `compare_streamlit.py`,
  `export_finder_data.py`, and — judgment call —
  `migrate_legacy_definitions.py`)
- **Assets:** a handful of orphaned logo/icon files (old logos, design
  exploration SVGs, duplicate icon sources)
- **Local disk:** ~10.5 GB of deletable artifacts (mostly
  `.claude\worktrees\` at ~9.8 GB, plus `.devdata2–11`, `engine\r\win-x64\`,
  stray logs/caches)
