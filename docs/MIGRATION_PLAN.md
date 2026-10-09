# Statistics WebApp → Desktop Migration Plan

> **Status as of 2026-10-09: migration COMPLETE — retained as history.**
> All analysis batches (parametric, nonparametric, categorical, regression,
> survival, diagnostic, agreement), the specialty modules (factor analysis,
> distributions, graph explorer/builder, tabulation, diagnostics, study designs,
> finder, glossary) and the Excel-style data editor shipped; the registry now
> holds **227 analyses** (182 Python + 45 R-backed). The legacy Streamlit
> fallback is retired. **Remaining work** is Phase 6 (packaging, signing,
> auto-update) plus a few deferred polish items (true syntax replay, grid paging
> beyond the loaded windows, merge/multi-sheet UI) — sequenced **after Phase R7
> and Meta Phase 3–5**. See `docs/competitive_audit.md`,
> `docs/MISSING_TESTS.md`, and `docs/R_INTEGRATION_ROADMAP.md` for current state.

**Goal:** Turn the Streamlit mini-apps collection into a cross-platform desktop application
(Windows / macOS / Linux) with SPSS-like UX: **Data Editor → Analysis Dialogs → Output Viewer**,
capable of handling very large datasets.

**Historical starting state:** 10 Streamlit apps, ~40k lines of UI+compute, 71 statistical tests
(registry in `features/widgets/__init__.py`), compute on `scipy` / `statsmodels` / `scikit-learn`,
all charts in Plotly.

---

## 1. Target Architecture

```
┌─────────────────────────── Tauri desktop shell (Rust, ~10-20 MB) ───────────────────────────┐
│                                                                                              │
│  ┌──────────────────────────  Frontend (Svelte 5 + TypeScript)  ──────────────────────────┐  │
│  │  Data Editor (UNIVER/Perspective grid + Variable View)                                 │  │
│  │  Analyze dialogs (variable pickers: Dependent / Factor / Covariate)                    │  │
│  │  Output Viewer (navigator tree + result stream)                                        │  │
│  │  Calculators (optional: proxied legacy Streamlit)                                      │  │
│  └──────────────────────────────────────────┬──────────────────────────────────────────────┘  │
│                                             │ HTTP / WebSocket (localhost)                    │
│  ┌──────────────────────────────────────────▼──────────────────────────────────────────────┐  │
│  │  Python engine (FastAPI sidecar, spawned by Tauri)                                      │  │
│  │  • DuckDB — dataset storage, queries over millions of rows, zero-copy Arrow out         │  │
│  │  • pyreadstat — .sav import/export (SPSS compatibility)                                 │  │
│  │  • Stats compute — ported from features/widgets/*, scipy/statsmodels/sklearn            │  │
│  │  • Result renderer — emits JSON blocks (text, APA tables, Plotly figures)               │  │
│  └──────────────────────────────────────────────────────────────────────────────────────────┘  │
└──────────────────────────────────────────────────────────────────────────────────────────────┘
```

### Stack decisions

| Layer | Choice | Rationale |
|---|---|---|
| Shell | **Tauri 2.x** | Tiny binary, WebView2/WKWebView/WebKitGTK (all pre-installed), auto-updater, CI-friendly |
| Frontend | **Svelte 5 + TypeScript** | Reactive (fast), small, Tauri first-class support (React is acceptable alternative) |
| Data grid | **Perspective** (browse/scale) + **UNIVER** (cell editing/formulas) | Decision spike in Phase 1; Perspective is Arrow-native and handles 10M+ rows; UNIVER is the best open-source Excel-grade editor |
| Charts | **Plotly.js** | Existing Python code already emits Plotly figure dicts — reuse unchanged |
| Data store | **DuckDB** | SQL over huge data, Arrow zero-copy, single-file datasets |
| Engine | **FastAPI + Uvicorn** (Python 3.12) | Thin JSON API; compute ported from existing code |
| Python packaging | **python-build-standalone** embed + venv (or PyInstaller onedir) | ~150-250 MB total vs 500MB+ with PyInstaller+streamlit |
| Streamlit (legacy) | Frozen, hosted behind same-origin reverse proxy in Tauri during migration | Strangler-fig: everything keeps working until replaced |

### Migration strategy: strangler fig

The Streamlit app remains fully functional throughout. Each capability moves to the new
stack one at a time behind the same Tauri shell. Users never lose functionality;
each phase ships a working build.

**Ground rules**

1. Compute ports must be **pure functions**: `spec → result JSON`. No `st.*` calls.
2. Result rendering is **data, not HTML**: engine returns JSON blocks; frontend renders.
3. The 71-test registry (`@register_test`) becomes the migration backlog — every test
   is a checkbox.
4. Plotly figures keep `template="plotly_dark"` and are passed as dicts (no layout change).
5. Legacy Streamlit code is **frozen** after a test is ported (single source of truth = engine).

---

## 2. Phase 0 — Prototype vertical slice (≈ 2 weeks)

**Objective:** prove every integration seam with one end-to-end analysis:
import CSV → view in grid → run Independent Samples t-test from dialog → see APA result + Plotly boxplot in Output Viewer.

### 2.1 Repo scaffold

**Decision (revised):** the new app lives in a **sibling directory** —
`D:\Projects\StatisticsDesktop` — and the existing Streamlit repo stays
completely untouched. The engine reads `datasets/*.csv` from the Streamlit repo
read-only (path configurable via `STATSDESKTOP_LEGACY_DATASETS`).

```
D:\Projects\StatisticsDesktop\
├── desktop/                 # Tauri 2 shell (Rust) — DONE
│   ├── src-tauri/           #   engine sidecar spawn (stdout port handshake), config
│   ├── package.json         #   @tauri-apps/cli (npx tauri dev)
│   └── icons/               #   generated via `npx tauri icon`
├── frontend/                # Svelte 5 + TS app — DONE
│   ├── src/lib/
│   │   ├── api.ts           #   engine client (fetch; Arrow for grid data)
│   │   ├── types.ts         #   Result/Block/Dataset/Test types
│   │   ├── stores.ts        #   currentPage, activeDatasetId, results
│   │   └── components/      #   DataPage (Perspective), AnalyzePage, OutputPage,
│   │                        #   dialogs/IndependentTTest.svelte
│   └── vite.config.ts       #   port 1420 (Tauri devUrl), perspective esbuild plugin
├── engine/                  # Python FastAPI sidecar — DONE
│   ├── main.py              #   /health, /api/datasets, /api/tests, /api/analyze, --auto-port
│   ├── datasets.py          #   DuckDB manager (19 builtins registered from legacy datasets/)
│   ├── analyzer.py          #   test registry + dispatch
│   ├── results.py           #   block model (text/table/figure/callouts)
│   └── tests/parametric.py  #   independent_ttest port (Phase 0 reference implementation)
├── shared/result.schema.json  # result contract — DONE
├── scripts/compare_legacy.py  # golden comparison vs independent scipy reference — DONE (PASS)
└── README.md
```

Commands:

```sh
# engine
cd engine && python -m venv .venv && .venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python main.py --port 8765

# frontend (browser-only dev)
cd frontend && npm install && npm run dev     # http://localhost:1420

# full desktop shell
cd desktop && npm install && npx tauri dev    # spawns engine + frontend, native window
```

**Phase 0 status (completed):**
- [x] Tauri window launches, engine sidecar auto-spawned (port handshake via stdout)
- [x] 19 built-in datasets registered in DuckDB; grid data served as Arrow IPC (no JSON)
- [x] Independent Samples t-test end-to-end: dialog → /api/analyze → APA tables +
      Plotly boxplot + syntax string in Output Viewer
- [x] Golden comparison passes (iris + synthetic vs independent scipy implementation)
- [x] Numeric parity against the ACTUAL Streamlit widget (scripts/compare_streamlit.py,
      stubbed `st.*` capture — PASS, including p-value formatting "p < .001")
- [x] CSV/XLSX/SAV import UI in Data page
- [ ] Visual QA polish (Perspective theme, Plotly sizing) — cosmetic only

**Phase 1 status (in progress):**
- [x] Variable metadata store (label, measure, value labels from .sav) + Variable View UI
      with editable labels/measure (`GET/PUT /api/datasets/{id}/variables`)
- [x] Imports: CSV (read_csv_auto), XLSX (openpyxl), SPSS .sav (pyreadstat, value labels
      auto-imported into Variable View)
- [x] Transform ops as DuckDB rebuilds with SPSS-style syntax log
      (`POST /api/datasets/{id}/transform`, `GET .../syntax`): filter (SQL WHERE),
      recode (CASE mapping), compute (SQL expression), select/drop columns, sort
- [x] Missing-value ops: drop_na (delete rows), fill_na (mean/median via TRY_CAST,
      constant) — logged in syntax
- [x] Dataset merge (`POST /api/datasets/merge`): append (UNION ALL BY NAME),
      inner join on columns — creates a new dataset + metadata
- [x] Dataset delete endpoint + UI
- [x] UNIVER spreadsheet integration (0.25.1, preset mode): windowed load (100k rows),
      cell-edit auto-save (rowid updates, debounced), structural sync (insert/delete
      column/row + header renames → full replace), centered default alignment,
      manual "Sync structure now" escape hatch
- [x] Grid paging UI beyond the 500k Perspective / 100k sheet windows — the Data View
      now has server-side paged reads (page size 1k/5k/10k/50k) with a search + column
      picker; the Spreadsheet loads a window at a time
- [ ] Merge datasets UI polish (column conflict handling), multi-sheet

**Phase 2 status (completed):**
- [x] Schema-driven dialog framework: engine test registry declares `spec`
      (roles/levels/options) in `/api/tests`; frontend `GenericDialog` renders any
      spec'd test (variable pickers with numeric filtering, level pickers, numeric
      and select options). Independent t-test is the reference implementation.
- [x] Output Viewer v2: left navigator tree (click to scroll), per-run
      collapse/expand, Re-run (re-POSTs stored spec), Remove, cached-run badge,
      Copy TSV per table, Download PNG per figure, Export all output as HTML
- [x] Engine result caching keyed by (test_id, dataset_id, dataset version, params);
      dataset version counter bumped by every mutation (cells, replace, transforms)
- [x] Syntax log per dataset displayed + exported (HTML output includes it)
- [x] Dataset reset-to-original: import-time snapshots (`__orig_*` tables),
      builtins re-read from CSV; `POST /api/datasets/{id}/reset` + UI button
      (stands in for full syntax replay — step replay still deferred)
- [x] Async job queue: `POST /api/jobs` → 202-style job id, `GET /api/jobs/{id}`
      (ThreadPoolExecutor, analyze calls serialized via lock); `/api/analyze`
      accepts `async: true` — ready for PCA/factor analysis
- [ ] True syntax replay (re-execute logged ops step-by-step) — reset-to-original
      covers the main use case; step replay deferred

**Phase 3 status (completed):**
- [x] One-sample t-test (scipy ttest_1samp, CI, Cohen's d, histogram)
- [x] Paired t-test (ttest_rel, difference CI, paired d, correlation, boxplots)
- [x] One-way ANOVA (f_oneway, η², Tukey HSD via scipy.stats.tukey_hsd, boxplots)
- [x] Mann-Whitney U (mannwhitneyu, mean ranks, rank-biserial r)
- [x] Kruskal-Wallis (kruskal, η², Bonferroni pairwise post-hoc)
- [x] One-sample Wilcoxon signed-rank (wilcoxon, effect size r)
- [x] Golden comparisons vs direct scipy (scripts/compare_batch1.py — PASS)
- [x] Remaining parametric: one-sample z, Welch (separate), two-way ANOVA, ANCOVA,
      RM ANOVA, MANOVA, F-test variances, TOST, Yuen, Hotelling
- [x] Remaining nonparametric: Sign (1-sample/paired), Wilcoxon paired,
      Mood's median, Friedman, permutational MANOVA, Brunner-Munzel, 2-sample KS,
      Jonckheere-Terpstra, Page, Mann-Kendall

### 2.2 Tauri ↔ engine handshake

- Tauri `src-tauri` spawns the engine: in dev, `python engine/main.py`; in prod, bundled
  `python-standalone` binary with `engine/` on `PYTHONPATH`.
- Engine binds `127.0.0.1` on a random free port, writes `{port, token}` to stdout —
  Tauri parses it, injects base URL + token into the webview (frontend reads it from
  `window.__ENGINE__` or Tauri invoke).
- Health check: frontend polls `GET /health` until ready → show loading screen.
- **No Python runs in the Rust process** — plain sidecar, kill on window close.

### 2.3 DuckDB dataset manager (engine/datasets.py)

- On startup: register `datasets/*.csv` + embedded builtins (reuse metadata from
  `features/builtin_datasets.py`) as named tables in a **persistent app DuckDB file**
  (stored in user data dir via Tauri `app_data_dir`).
- API:
  - `GET /api/datasets` — list builtins + user imports
  - `POST /api/datasets/import` — CSV/XLSX upload → DuckDB table (sniff types)
  - `GET /api/datasets/{id}/meta` — variables, types, n, missing counts
  - `GET /api/datasets/{id}/data?columns=&offset=&limit=&sort=&filter=` — returns **Arrow IPC stream** (Perspective consumes natively; no JSON serialization ever for grid data)
  - `DELETE /api/datasets/{id}`

### 2.4 Frontend shell (Svelte)

- Left sidebar: **Data** / **Analyze** / **Output** / **Calculators** (placeholder).
- `Data` page: dataset list + import button + Perspective viewer bound to
  `@finos/perspective-viewer` (web component) fed by Arrow from the engine.
- `Analyze` page: menu of test groups (from `/api/tests`), renders the dialog of the
  selected test. Only **one test is real** in Phase 0 (Independent Samples t-test);
  others show "coming soon".
- `Output` page: result stream — an ordered list of result cards; later grows a
  navigator tree (Phase 2).

### 2.5 Engine API v0

```
GET  /health
GET  /api/tests                      # registry metadata: name, category, param schema
POST /api/analyze                    # {test_id, dataset_id, spec} → result JSON (schema below)
```

**Result schema v1 (shared/result.schema.json)** — the contract everything ports to:

```json
{
  "test_id": "independent_ttest",
  "title": "Student's t-test (Independent)",
  "dataset_id": "iris",
  "blocks": [
    {"type": "text",  "content": "Assumptions checked: ..."},
    {"type": "table", "title": "Group Statistics",
     "columns": [{"name": "Group", "type": "str"}, {"name": "n", "type": "int"},
                 {"name": "Mean", "type": "float", "format": ".3f"}],
     "data": [["setosa", 50, 5.006], ["versicolor", 50, 5.936]],
     "footnote": "Note. ..."},
    {"type": "table", "title": "Independent Samples Test",
     "columns": [...], "data": [...], "style": "apa"},
    {"type": "figure", "title": "Box Plot", "plotly": { ...full plotly dict... }},
    {"type": "warning", "content": "Levene's test suggests unequal variances (p = .041). Consider Welch's t."}
  ],
  "syntax": "T-TEST GROUPS=species(1 2) /VARIABLES=sepal_length.",
  "citations": []
}
```

- `"style": "apa"` → frontend applies APA table styling; engine reuses the formatting
  logic from `core/utils.py::_apa_table` but emits data, not HTML.
- `syntax` was **removed** from the analyze Result contract in 2026 (it held
  auto-generated, illustrative command strings). The data-preparation ops log still
  records its own commands (`datasets.py::syntax_log`).

### 2.6 First ported test (the reference implementation)

Port `features/widgets/parametric.py` → Independent Samples t-test as the template
for all 71 ports:

1. **Engine pure function** `engine/tests/parametric.py::independent_ttest(df, dv, group, ...)`:
   - groups split via pandas, Levene via `scipy.stats.levene`
   - `ttest_ind` (+ Welch variant), Cohen's d via `core/utils.py` helpers
   - returns `list[Block]` (text, APA tables, boxplot figure dict, warnings)
2. **Dialog component** `frontend/src/lib/components/dialogs/IndependentTTest.svelte`:
   - variable list (from `/meta`) → role slots: **Test variable**, **Grouping variable**
     (numeric/2-level), options: equal variances assumed/not, alpha, CI, one/two-tailed
   - Run button → `POST /api/analyze` → appends result to Output store → auto-switch to Output tab
3. **Acceptance test:** 3 datasets × 3 parameter combos produce identical numbers to the
   current Streamlit widget (golden comparison) — script `scripts/compare_legacy.py`.

### 2.7 Exit criteria (Phase 0 done when)

- [x] App launches on Windows (dev mode) — Tauri window, engine up, health green
- [x] Import a CSV, browse in Perspective with sort/filter (no JSON round-trip for grid data)
- [x] Independent t-test dialog runs end-to-end; APA table + Plotly boxplot render in Output Viewer
- [x] Results numerically identical to Streamlit widget for a golden dataset
- [x] Legacy Streamlit app still runs (unmodified) from the same checkout

---

## 3. Phase 1 — Data Editor & Workspace (≈ 3-4 weeks)

SPSS-grade data management.

- **Grid spike (1 week):** evaluate UNIVER (cell editing, formulas) vs Perspective
  (scale, aggregation) against a 5M-row synthetic dataset. Decision table:
  - *Editing cells + formulas needed* → UNIVER as Data View; Perspective as optional "Browse" mode.
  - *UNIVER fails at scale* → Perspective + modal cell editor + DuckDB-side recode ops.
- **Data View:** virtualized grid, paged/sorted/filtered server-side through DuckDB
  (never pull more than ~100k rows into memory), column resize/freeze, copy/paste,
  cell editing that writes back to DuckDB (upsert by rowid).
- **Variable View:** second tab — name, type (numeric/string/date), label, value labels,
  missing codes, measure (nominal/ordinal/scale), role. Stored as dataset metadata JSON
  next to the DuckDB file.
- **Import:** CSV (sniffing, encoding), XLSX (openpyxl), **SPSS .sav via pyreadstat**
  (value labels → Variable View metadata automatically).
- **Transform operations** (run as DuckDB SQL, appear in syntax log):
  recode, compute variable (SQL expression), select/drop, filter cases, missing-value
  handling, sort by column, merge datasets.
- **Port checklist from current code:** `features/data_workspace.py` cleaning features
  (NA handling, column drop, row filter, categorical→numeric mapping) re-implemented as
  DuckDB ops + Variable View; AG-Grid-style editing replaced by the chosen grid.
- **Exit:** edit 1M-row dataset interactively; .sav round-trip preserves labels; all
  transforms logged as reproducible syntax.

---

## 4. Phase 2 — Analysis Framework & Output Viewer (≈ 2-3 weeks)

- **Dialog framework:** schema-driven dialogs — engine declares inputs per test in
  `/api/tests` (variable roles, numeric fields, radios, checkboxes, ranges); frontend
  renders generic dialog components. Porting a test = writing the engine function +
  declaring a spec, with custom Svelte only for special cases (e.g., repeated measures
  variable lists).
- **Output Viewer:** result stream + left navigator tree (grouped by analysis run),
  collapsible blocks, copy table as text/CSV, download figure as PNG/SVG (Plotly.js),
  delete/re-run entries, export full output to docx/html.
- **Syntax log:** every action (import, transform, analysis) appends an SPSS-style
  command; log is viewable and re-playable (engine accepts a syntax file → replays
  dataset ops + analyses).
- **Engine hardening:** result caching keyed by `(dataset_id, test_id, spec, data_hash)`
  (re-run instant); long computations (PCA, factor analysis) run in worker thread with
  `POST /api/analyze` → 202 + `GET /api/jobs/{id}` polling.
- **Exit:** generic dialog renders 3 different test types from schema alone; output
  stream with tree navigator; re-run of cached analysis < 50ms.

---

## 5. Phase 3 — Core Tests, Batch 1 (≈ 4-6 weeks)

Port parametric + nonparametric (29 tests). `features/widgets/parametric.py` +
`nonparametric.py` → `engine/tests/`. 1-2 days per test at full focus; reuse
`core/post_hoc.py` (8 post-hoc methods) as engine module `engine/posthoc.py`.

| Module (current) | Tests | Notes |
|---|---|---|
| `parametric.py` | 15: one-sample t/z, independent t, Welch, paired t, one-way ANOVA, Welch ANOVA, two-way ANOVA, ANCOVA, RM ANOVA, MANOVA, F-test variances, TOST, Yuen, Hotelling | ANOVA port reuses `core/post_hoc.py`; RM ANOVA keeps statsmodels `AnovaRM` |
| `nonparametric.py` | 14: Wilcoxon (1-sample/paired), Sign (1-sample/paired), Mann-Whitney, Kruskal-Wallis, Mood, Friedman, permutational MANOVA, Brunner-Munzel, 2-sample KS, Jonckheere-Terpstra, Page, Mann-Kendall | |

Ordering: **highest usage first** (independent t, one-way ANOVA, Mann-Whitney, Kruskal-Wallis,
paired t, Wilcoxon) so Phase 3 ships usable value at week 2.

**Exit:** all 29 tests pass golden comparison vs frozen Streamlit output; all support
dataset-driven dialogs AND manual data entry (spec may include inline vectors, matching
current slider-only workflow).

---

## 6. Phase 4 — Core Tests, Batch 2 (≈ 5-7 weeks)

| Module | Tests | Notes |
|---|---|---|
| `categorical.py` | 16: binomial (1-sample/proportion), multinomial, chi-square GOF, Poisson GOF, chi-square independence, McNemar, Cochran's Q, Fisher, CMH, 2-sample proportion, G-test, Barnard, Boschloo, Stuart-Maxwell | contingency tables as typed table blocks |
| `regression.py` | 12: Pearson/Spearman/Kendall/point-biserial correlations, logistic, simple/multiple linear, multinomial/ordinal logistic, Poisson, negative binomial, Cox PH | statsmodels/sklearn; residual plots as figure blocks |
| `survival.py` | 3: Hosmer-Lemeshow, Kaplan-Meier, log-rank | |
| `diagnostic.py` | 3: sensitivity/specificity, ROC (sklearn `roc_curve`), likelihood ratio | |
| `agreement.py` | 7: Gwet's AC1, Krippendorff, ICC, Cohen's/Fleiss/weighted kappa, Bland-Altman | |
| `other.py` | 1: runs test | |

**Exit:** all 71 tests live in engine; Streamlit widgets frozen; golden comparisons
archived in `legacy/tests/golden/` for regression.

---

## 7. Phase 5 — Specialty Modules (≈ 6-10 weeks)

Non-test modules; each is either a full port or (temporarily) the proxied Streamlit app.

| Module | Size | Approach | Est. |
|---|---|---|---|
| Factor Analysis (`features/factor_analysis.py`) | 844 | Port: PCA/FA, rotation, KMO, scree, Cronbach's alpha — UI is one dialog + result blocks | 1-2 w |
| Control Charts (`features/control_charts.py`) | 1480 | Port: X̄-R charts, Cp/Cpk, Shewhart rules | 1-2 w |
| Power Calculator (`features/power_calculator.py`) | 4058 | Port as calculator page (statsmodels power classes, no dataset needed) | 2 w |
| Distributions (`features/distributions.py`) | 2054 | Port as interactive Plotly page (sliders → reactive figure) — **DONE**: `engine/distributions.py` + `engine/routers/distributions.py` (20 distributions + CLT simulator, overlay, sampling simulator, random-data generator), `frontend/src/lib/components/DistributionsPage.svelte` | 1-2 w |
| Graph Explorer (`features/graph_explorer/`) | ~8000 | Phase A: port top charts (histogram, box, scatter, bar, line) via generic chart dialog; Phase B: long tail or keep proxied | 2-4 w |
| Tabulation (`features/tabulation.py`) | 3788 | Port core crosstab engine; long tail deferred | 1-2 w |
| Diagnostics suite (`features/diagnostics.py`) | 3255 | Port to Output-Viewer blocks | 1-2 w |
| Study Designs (`features/study_designs.py`), Solved Examples (`features/solved_examples.py`), Glossary (`features/glossary.py`), Test Finder (`features/finder_ui.py`) | 1064+1750+252+1100 | Content pages — port as static/markdown routes (cheap) | 1 w |
| **Legacy "Calculators" fallback** | — | Streamlit server proxied same-origin at `/calc` (X-Frame-Options SAMEORIGIN works with `baseUrlPath=/calc`); fade out as ports land | — |

> **Update (2026).** Solved Examples was not ported as a page; it was retired. Its
> step-by-step logic now lives in the engine (`Result.steps`) and summary-statistics
> input is handled by `engine/summary_input.py`.

---

## 8. Phase 6 — Packaging & Release (≈ 3-4 weeks)

- **Sidecar bundle:** python-build-standalone (CPython 3.12 embed) + `engine/` +
  wheels → `python-standalone` ~15MB + site-packages ~200MB. PyInstaller onedir is the
  fallback if standalone proves fragile on macOS.
- **Installers:** Windows NSIS/MSI, macOS .dmg (+ notarization via GitHub Actions,
  requires Apple Developer cert), Linux AppImage/deb (build on `ubuntu-22.04` for glibc).
- **Auto-update:** Tauri updater, manifest hosted on GitHub Releases.
- **CI:** `.github/workflows/release.yml` matrix `windows-latest / macos-latest /
  ubuntu-22.04` — build, sign, notarize, upload artifacts.
- **Smoke tests:** per-OS launch → health → import CSV → run t-test (scripted via
  Tauri driver or Playwright against the webview port).
- **Exit:** signed installers on all 3 platforms; auto-update verified end-to-end.

---

## 9. Timeline summary

| Phase | Scope | Duration | Running total |
|---|---|---|---|
| 0 | Prototype vertical slice | 2 w | 2 w |
| 1 | Data Editor (grid, Variable View, .sav, DuckDB transforms) | 3-4 w | 6 w |
| 2 | Dialog framework + Output Viewer + syntax log | 2-3 w | 9 w |
| 3 | Parametric + nonparametric (29 tests) | 4-6 w | 15 w |
| 4 | Categorical + regression + survival + diagnostic + agreement (42 tests) | 5-7 w | 22 w |
| 5 | Specialty modules + calculators bridge | 6-10 w | ~30 w |
| 6 | Packaging, signing, auto-update, CI | 3-4 w | ~34 w |

Rough total: **7-9 months full-time**, with usable releases after Phase 1 and after
each test batch.

---

## 10. Risks & mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| UNIVER can't handle target dataset sizes | Phase 1 rework | Perspective is the guaranteed fallback; spike happens in week 1 |
| Golden comparison drift (stats lib versions) | Silent numeric regressions | Pin engine dependency versions; golden JSON committed per test batch |
| Python sidecar fragility on macOS (signing of embedded files) | Gatekeeper blocks launch | Notarization from day 1 in CI; PyInstaller fallback |
| Team bandwidth (TS + Rust + Python) | Schedule slip | Rust surface is tiny (~200 lines, sidecar+menu); TS is the only new daily language |
| Scope creep on spreadsheet (formulas at 10M rows) | Phase 1 blowup | Formulas out of scope unless UNIVER provides them free; DuckDB expressions cover recode/compute |
| Legacy Streamlit bitrot | Calculators degrade | Freeze + pin Streamlit version in legacy venv; proxy is temporary by policy |

---

## 11. Definition of done (v1.0)

1. Installable, signed desktop app on Windows, macOS, Linux (auto-update works).
2. Data Editor: import CSV/XLSX/SAV, Variable View metadata, edits + transforms on
   datasets of ≥ 5M rows stay interactive.
3. All 71 tests available via dataset-driven dialogs; all specialty modules ported or
   bridged; outputs identical to frozen Streamlit golden results.
4. Output Viewer with navigator tree, copy/export, syntax log re-playable.
5. Legacy Streamlit code removed or demoted to an optional "Calculators" window.

---

## 12. Immediate next actions (historical — Phase 0, week 1)

1. Scaffold repo layout (Section 2.1), init git, move current app to `legacy/` as submodule.
2. Stand up engine skeleton: FastAPI, DuckDB registration of builtin datasets,
   `/health`, `/api/datasets`, `/api/datasets/{id}/data` returning Arrow.
3. Tauri shell spawning engine + reading port from stdout; loading screen on health.
4. Perspective viewer rendering `iris` from Arrow stream.
5. Port Independent Samples t-test (engine function + Svelte dialog + result blocks).
6. Golden comparison script vs current Streamlit widget.
