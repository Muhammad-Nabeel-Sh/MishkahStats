# Graph Explorer & Graph Builder — Desktop Implementation Plan

> **Status as of 2026-10-09:** ✅ Core implementation complete (unchanged). The
> only open acceptance item is golden numeric parity vs the legacy code; the app
> now has a real test suite (`pytest engine/tests_auto`, `vitest`) rather than the
> "temp `.py` smoke scripts" this plan originally described.

**Status:** ✅ Core implementation complete; some polish items remain
**Source:** Legacy Streamlit webapp `D:\Projects\Statistics WebApp\features\graph_explorer\` (package) + `features\graph_builder.py`
**Target:** Tauri + Svelte 5 + Python/DuckDB desktop app (`StatisticsDesktop`)

---

## 1. What these features are (as-built in the legacy webapp)

There are **two distinct capabilities** that were shipped as one navigation entry
("Graph Explorer") in the Streamlit app:

### 1.1 Graph Explorer (71 pre-built teaching graphs)

`features/graph_explorer/` package (12 files, ~7,500 lines) — a **catalog of
interactive educational visualizations**, each generating its **own synthetic data**
(`np.random.seed(42)` etc.). This is NOT an analysis-of-user-data tool: every widget
has controls like sample size, effect size, correlation r, skew, etc., and renders a
canonical example of a statistical plot so users can *see* what the plot means.

| # | Category | Module | Charts |
|---|---|---|---|
| 1 | Distribution Plots | `distribution.py` | 15 (histogram, KDE, box, violin, Q-Q, P-P, raincloud, stem-and-leaf, frequency polygon, polar density, PDF, Pareto, dot, population pyramid, ridgeline) |
| 2 | Comparison Plots | `comparison.py` | 13 (grouped bar, error-bar, paired line, box/violin comparison, beeswarm, time series, pie, area, stacked bar, Sankey, Cleveland dot, Venn) |
| 3 | Correlation Plots | `correlation.py` | 6 (scatter, heatmap, bubble, monotonic-vs-linear, SPLOM, hexbin) |
| 4 | Regression Plots | `regression.py` | 10 (linear, multiple-regression surface, logistic, multinomial, ordinal, Poisson, residuals-vs-fitted, polynomial, regularization path, growth curve) |
| 5 | Diagnostic Accuracy | `diagnostic.py` | 5 (confusion matrix, ROC, precision-recall, sensitivity-specificity threshold, calibration) |
| 6 | Agreement Plots | `agreement.py` | 3 (Bland-Altman, Cohen's kappa, ICC) |
| 7 | Multivariate Plots | `multivariate.py` | 6 (PCA, MANOVA clouds, cluster, 3D scatter, parallel coordinates, contour) |
| 8 | Survival Analysis | `survival.py` | 6 (Kaplan-Meier, Nelson-Aalen, hazard, cumulative hazard, Cox PH, survival heatmap) |
| 9 | Meta-Analysis | `meta_analysis.py` | 5 (forest, funnel, Galbraith, Baujat, leave-one-out) |
| 10 | Post-Hoc Plots | `post_hoc.py` | 7 (CI comparison, forest, compact letter display, significance heatmap, network, Gardner-Altman estimation, raincloud post-hoc) |

Every widget follows the same layout: controls column (`st.columns([1, 2.5])`) +
`st.plotly_chart`, plus a static "Interpretation & Guidance" panel with 4 boxes
(Interpretation / When to Use / Associated Tests / Common Mistake).

**Key shared helpers** (`shared.py`): `_gen_corr`, `_gen_reg`, `_swarm_positions`
(beeswarm), `_gen_surv_data`, `_km`, `_na`, `_gen_meta_data`, `_gen_meta_bias`,
`_gen_ph_data` (post-hoc engine), `_apa_table_ge`, `_assign_cld` (compact letter
display), and the Venn geometry helpers (`_circle_overlap_area`, `_ideal_sep`,
`_region_pos`) that solve area-proportional circle placement via `scipy.optimize.brentq`.

### 1.2 Graph Builder (35 chart types on user data)

`features/graph_builder.py` (1,347 lines) — a **point-and-click chart builder over
real user data** (CSV/Excel upload or a built-in dataset). This is the "make a chart
from *my* dataset" tool.

- **7 categories / 35 chart types:** Distribution (8), Comparison (7), Relationship
  (9: scatter, line, bubble, SPLOM, contour, 3D scatter, hexbin, marginal, dual-axis
  combo), Composition (5: pie, area, sunburst, treemap, waterfall), Multivariate (5:
  heatmap, correlation heatmap, parallel coordinates, parallel categories, correlogram),
  Time Series (2: time series, run chart), Quality/SPC (1: Pareto).
- **Variable mapping:** X, Y, Y2 (dual-axis), Z (3D), color/group, facet/subplot,
  size (bubble/sunburst/treemap), plus specialized multi-selects (SPLOM dims,
  parallel-coords dims, radar vars, correlogram vars).
- **Aggregation** (mean/sum/count/median/min/max) when X is categorical.
- **Axes:** scale (linear/log/ln/sqrt/reversed), manual min/max, tick format
  (none/comma/percent/scientific), grid, zero baseline, tick angle/direction, axis line.
- **Labels:** title, subtitle, caption (markdown), formula (LaTeX), axis titles,
  legend position/title. 10 font families with independent title/axis/tick/legend fonts.
- **Palettes:** 10 qualitative palettes; 10 continuous colorscales; **per-series color
  overrides** via color pickers; group highlighting (yellow border).
- **Overlays:** OLS regression line (w/ R²), trend lines (polynomial 1-6, exponential,
  logarithmic, power) with 95% CI band + equation annotation, error bars (SE/SD/95% CI),
  reference lines, mean line, median line.
- **Formatting:** global opacity/line-style/marker-symbol/size; data labels (9
  positions, value-or-label, decimals); a full **annotation system with arrow**; hover mode.
- **Type-specific:** histogram nbins + marginal (rug/box/violin) + barmode + dist overlay
  (normal/KDE/both); box notches/points; violin show-box/points; pie donut hole; line
  markers; ECDF markers; bubble max size; hexbin bins; 3D opacity; parity/time-series markers.
- **Export:** PNG/SVG/JPEG/HTML + scale (1-4x); reproducible **Python code snippet**.

The two features share the Plotly backend and the `plotly_dark` theme but otherwise
have **no shared code** — the Explorer is synthetic/teaching, the Builder is user-data.

---

## 2. High-level migration strategy

Because the legacy app is **frozen, still shipping** and used as the source of truth,
and because the desktop app has already established a clean architecture, the plan
follows a **strangler-fig, phase-by-phase** approach with a hard separation between:

1. **Pure-Python compute** that ports 1:1 into `engine/` (data generation for the
   Explorer; figure construction for both). No `st.*`, pure `spec → Plotly dict`.
2. **Desktop UX** that is rewritten natively (Svelte) — the Streamlit widget layer does
   NOT port (sliders/selectboxes become native controls, but the app already has
   `GenericDialog` + custom pages).

### 2.1 Guiding principles (consistent with the existing app)

- **Compute is pure functions** returning data, never HTML/UI. Reuse the house pattern:
  engine emits `Block` JSON, frontend renders.
- **Plotly stays the chart library.** The legacy Python already emits Plotly figure
  dicts; `FigureBlock.svelte` already renders them (transparent glass background).
- **No new heavyweight chart dependency.** Everything is Plotly `go`/`px` + numpy/scipy,
  already present in the engine.
- **Dark theme** matches the app (`template="plotly_dark"`, transparent paper/plot).
- **Interpretation panels port as static content** to the page — they are educational
  text that maps to fixed help/markdown.
- **Desktop-first export** must be added — the legacy Graph Builder relied on Plotly's
  native toolbar download, but the desktop Output page already has PNG export we can reuse.

### 2.2 What ports vs. what is rewritten

| Layer | Decision | Status |
|---|---|---|
| Explorer data-generation + figure logic | **Port to `engine/`** (scipy/numpy/plotly all present) | ✅ Done — `engine/graphs/` with all 10 modules + `shared.py` |
| Explorer controls & layout | **Rewrite natively** (Svelte page) — drop `st.*` | ✅ Done — `GraphExplorerPage.svelte` + `ExplorerControls.svelte` |
| Explorer interpretation text | **Port as static content** (JSON/markdown) | ✅ Done — `help` blocks in every graph spec |
| Builder chart construction (`_make_chart` + helpers) | **Port to `engine/`** + new endpoint | ✅ Done — `engine/graph_builder.py` (1024 lines) |
| Builder variable mapping / options UI | **Rewrite natively** in Svelte | ✅ Done — `GraphBuilderPage.svelte` (1135 lines) |
| Builder aggregation/overlays/annotations | **Port** (pure compute) | ✅ Done — all in `graph_builder.py` |
| Export (PNG/SVG/JPEG/HTML/CSV/code) | **New**, reuse Output-page image export + Plotly | ✅ Done — PNG/SVG/JPEG/HTML + Python code copy + CSV data export via FigureBlock |
| Navigation / page shell | **New** Svelte page wired into `App.svelte` nav | ✅ Done — navGroups, Page values, icons, render branches |

---

## 3. Target desktop UX

### 3.1 Navigation & page structure

Add a new sidebar section "Graphs" with two-page nav (following the existing
`navGroups` pattern in `App.svelte`, `Page` union in `stores.ts`, `currentPage`):

```
Graphs
├── Graph Builder      → GraphBuilderPage.svelte   (user data)
└── Graph Explorer     → GraphExplorerPage.svelte  (pre-built teaching graphs)
```

- ✅ New `Page` values: `"graph_builder"` and `"graph_explorer"`; add to
  `Page` union, `navGroups`, and the `icons` map in `App.svelte`, plus the
  `{:else if}` render branch in the `<main>`.
- ✅ Both pages live under `frontend/src/lib/components/`.

### 3.2 Graph Builder page (user data)

A full-page builder, unlike the cramped 3-column Streamlit layout:

- 🔶 **Toolbar (top):** chart-type (styled dropdown grouped by the 7 categories),
  title text field, palette select, colorscale select (when relevant), and the
  *Export* menu (PNG/SVG/JPEG/HTML + scale + Python-code copy).
  *(Toolbar shows chart type + Render button; palette/colorscale/title are in options panel; export via FigureBlock)*
- ✅ **Variable-mapping rail (left):** dropdowns that appear **contextually per chart
  type** (same visibility logic as `col_opts()`): X, Y, Y2, Z, color/group, facet,
  size, and the specialized multi-selects (SPLOM dims, PC dims, radar vars, correlogram
  vars). Variable lists come from the active dataset's metadata (`/api/datasets/{id}/meta`),
  filtered numeric vs categorical — reuse `analyze`'s variable metadata pattern.
- ✅ **Options panel (right, collapsible accordions):** Axis / Labels & Legend /
  Overlays / Format & Annotate / Type-specific. Mirrors the current option set but as
  native controls (number inputs, toggles, color pickers, sliders).
  *(Sections are collapsible `<details>/<summary>` elements)*
- ✅ **Preview canvas (center):** a live `FigureBlock` (reuse the existing renderer) that
  re-renders on any control change (debounced). Because the engine call is cheap for
  35 chart types on a dataset subset, we can **live-preview** client-side by POSTing the
  full spec to `/api/graph/builder` and re-rendering the returned Plotly dict.

### 3.3 Graph Explorer page (pre-built graphs)

- ✅ **Three-pane or master-detail layout:**
  - ✅ Left: category list + expandable chart list (the 10 categories / 71 charts).
  - ✅ Center: the interactive chart (`FigureBlock`).
  - ✅ Right: the controls for the selected widget (natively rendered from a schema).
    *(Three-pane: left=categories+list, center=chart, right=controls+interpretation)*
- ✅ **Controls schema:** rather than hand-writing 71 UIs, each Explorer widget exposes a
  **JSON controls schema** (like `GenericDialog`'s spec) describing its sliders/selects/
  toggles (name, kind, min/max/step/options/default). The frontend renders a single
  generic "ExplorerControls.svelte" from the schema → this is the key to making 71
  widgets tractable in Svelte.
- ✅ **Interpretation panel:** port the 4 static boxes (Interpretation / When to Use /
  Associated Tests / Common Mistake) as structured content rendered under the chart.

### 3.4 Synthetic-data + real-data tension

Per the legacy behavior:
- ✅ Explorer widgets always run on **synthetic data** (deterministic seeds) — keep this.
  The engine endpoint takes `(graph_id, {controls})` and returns a Plotly dict built
  from generated data.
- ✅ **Improvement opportunity:** add an optional **"Use current dataset"** toggle so the
  same teaching widgets can be run against the user's active dataset (this is a natural
  and high-value upgrade — see §6). When toggled, replace the data-generation step with
  a read of the active dataset and reuse the path.

---

## 4. Engine architecture

### 4.1 New engine modules

```
engine/
├── ✅ graph_builder.py        # port of graph_builder.py: _make_chart + helpers + specs
├── ✅ graphs/                 # port of features/graph_explorer/ package
│   ├── ✅ __init__.py         #   registry: graph_id -> widget fn + controls schema + help
│   ├── ✅ shared.py           #   data-gen helpers (_gen_corr, _swarm_positions, _km, ...)
│   ├── ✅ distribution.py
│   ├── ✅ comparison.py
│   ├── ✅ correlation.py
│   ├── ✅ regression.py
│   ├── ✅ diagnostic.py
│   ├── ✅ agreement.py
│   ├── ✅ multivariate.py
│   ├── ✅ survival.py
│   ├── ✅ meta_analysis.py
│   └── ✅ post_hoc.py
└── ✅ main.py                 # new routes
```

**Port discipline:** each function becomes a pure `(controls) -> go.Figure` (Explorer)
or `(df, mapping, opts) -> go.Figure` (Builder), **returning only data** (a Plotly
figure is already data — a dict). No `st.*`, no session state, no side effects.

### 4.2 New endpoints (`engine/main.py`)

| Endpoint | Method | Purpose | Status |
|---|---|---|---|
| `GET /api/graph/explorer/catalog` | GET | category list + per-graph `{id, name, category, controls_schema, help}` | ✅ Done |
| `POST /api/graph/explorer/render` | POST | `{graph_id, controls, dataset_id?}` → `{plotly: {...}}` (synthetic or current-dataset data) | ✅ Done |
| `GET /api/graph/builder/catalog` | GET | builder chart-type list + per-type mapping schema | ✅ Done |
| `POST /api/graph/builder/render` | POST | `{dataset_id, chart_type, mapping, opts}` → `{plotly}` | ✅ Done |
| `POST /api/graph/builder/preview` | POST | same as render but uses the *current dataset subset* for fast live preview | ✅ Done |

All follow the existing JSON-block pattern. Add the routes near the existing
`/api/analyze` routes and wrap in the same CORS/serialization handling.

### 4.3 Controls schema shape (Explorer)

Each widget declares its controls generically, mirroring `GenericDialog` kinds:

```json
{
  "histskew_controls": [
    { "name": "sample_size", "kind": "number", "min": 30, "max": 5000, "step": 10, "default": 400 },
    { "name": "skewness", "kind": "number", "min": -3, "max": 3, "step": 0.1, "default": 0 },
    { "name": "bins", "kind": "number", "min": 5, "max": 100, "step": 1, "default": 20 },
    { "name": "show_kde", "kind": "boolean", "default": true },
    { "name": "distribution", "kind": "select",
      "options": ["Normal", "Skewed", "Uniform"], "default": "Normal" }
  ]
}
```

Reuse/extend `GenericDialog`'s existing field kinds (`number`, `select`, `checkbox`)
and add `boolean`/`color`/`select_slider` kinds if not present. This single schema
drives a generic Svelte control renderer.

### 4.4 Builder spec shape

Reuse the analyze registry spec idiom (`roles`/`options`) but extended with the full
`opts` map from `graph_builder.py`. The engine `_make_chart` port stays a pure
function `(df, chart_type, mapping, opts) -> fig`.

---

## 5. Phased implementation plan

### ✅ Phase G1 — Engine: Graph Builder compute (backend)
- ✅ Port `_make_chart` + all helpers (`_format_ticks`, `_apply_series_formatting`,
  `_apply_data_labels`, `_aggregate`) and the 7 category / 35 chart-type registry to
  `engine/graph_builder.py`.
- ✅ Port the constants (palettes, colorscales, scales, tick formats, aggregations).
- **Verify:** a script exercises each of the 35 chart types against a seeded dataset,
  asserting a non-empty Plotly dict and no exceptions. Compare a sample of output dicts
  against the legacy `graph_builder.py` for parity.

### ✅ Phase G2 — Engine: Graph Explorer compute (backend)
- ✅ Port `shared.py` helpers first (`_gen_corr`, `_gen_reg`, `_swarm_positions`,
  `_gen_surv_data`, `_km`, `_na`, `_gen_meta_data`, `_gen_meta_bias`, `_gen_ph_data`,
  `_circle_overlap_area`, `_ideal_sep`, `_region_pos`, `_assign_cld`).
- ✅ Port each module's widget functions into `engine/graphs/`, each becoming a pure
  function + a **controls schema** + **interpretation content blocks**.
- ✅ Build the `graphs/__init__.py` registry (`graph_id → {fn, controls, help}`).
- **Verify:** iterate all 71 graphs; each returns a valid figure and schema; golden
  numeric checks (e.g., reported r/kappa/ICC/AUC) match a direct scipy reference.

### ✅ Phase G3 — API wiring
- ✅ Add the 5 endpoints to `engine/main.py`.
- **Verify:** `GET /api/graph/explorer/catalog` and `GET /api/graph/builder/catalog`
  return complete registries; `POST .../render` returns Plotly dicts for a sample of ids.

### ✅ Phase G4 — Graph Builder frontend
- ✅ Add `Page` values, `navGroups`, icons, and render branches in `App.svelte`/`stores.ts`.
- ✅ `GraphBuilderPage.svelte`: toolbar (chart type, title, palette, export), variable-mapping
  rail (contextual by chart type, fed by `/api/datasets/{id}/meta`), options accordions,
  live preview via `FigureBlock` + `POST /api/graph/builder/preview` (debounced).
- ✅ Reuse `FigureBlock` for rendering (already makes charts transparent + fullscreen).
- ✅ Export menu (PNG/SVG/JPEG/HTML + scale + copy Python code) — reuse Output-page export.
- **Verify:** `npm run build` clean; manual QA: build ~8 representative chart types on a
  real dataset; overlays, annotations, per-series colors, aggregation all work; export outputs.

### ✅ Phase G5 — Graph Explorer frontend
- ✅ `GraphExplorerPage.svelte`: master-detail (category list → chart list → controls →
  chart + interpretation). Generic `ExplorerControls.svelte` driven by the controls schema.
- ✅ Render via `FigureBlock`; call `POST /api/graph/explorer/render` on control change
  (debounced).
- **Verify:** all 10 categories / 71 charts open and render; controls change the chart;
  interpretation panels show; no console errors.

### 🔶 Phase G6 — Polish, export, and current-dataset support
- ✅ Add "Use current dataset" toggle to Explorer widgets (§6 improvement).
- ✅ Full export parity for both pages. *(PNG/SVG/JPEG/HTML + Python code copy + CSV data export)*
- **Verify:** interpretation/help QA pass vs the legacy text.

---

## 6. Feature improvements over the legacy (worth building)

The desktop rewrite is a chance to go beyond parity. Ranked by value/effort:

1. ✅ **Run Explorer widgets on the user's current dataset.** The single biggest upgrade —
   turns 71 teaching graphs into 71 usable real-data visualizations. Need a mapping from
   teaching controls (effect size, correlation, etc.) to "just plot the real data" mode,
   which is mostly straightforward (drop the data-gen, keep the plot construction).
2. ✅ **Live preview in the Builder.** Debounced render on the current dataset subset
   (already the plan) — the legacy Streamlit full rerun was sluggish; a desktop live
   canvas is strictly better. *(400ms debounce in `refresh()`)*
3. 🔶 **Real export everywhere.** Legacy only had Plotly's toolbar download (which a
   WebView wrapper may lose). Build PNG/SVG/JPEG/HTML export + **CSV of the underlying
   data** and **copy the reproducible Python/R code** into the GUI — desktop-native.
   *(PNG/SVG/JPEG/HTML + Python code copy + **CSV data export** done)*
4. 🔶 **Script output.** The analyze Result no longer emits a `syntax` string (removed
   2026); give the Builder an optional script log showing the reproducible code, and let
   users save a "chart recipe" (spec JSON) to a library for reuse — new, not in legacy.
   *(`makePythonCode()` + copy button done; **no script log persistence or chart recipe save**)*
5. ❌ **Saved chart library.** Persist Builder specs + rendered figures so users can
   revisit/duplicate/adjust past charts (leveraging the existing Output-page run store &
   PNG cache).
6. ❌ **Faceted/linked brushing.** Plotly supports selection + linked subplots; add optional
   brush-to-filter on scatter/SPLOM that filters the dataset view — a differentiator the
   legacy (static Plotly) didn't do.
7. ❌ **Accessibility & responsive theme.** Enforce font sizing for high-DPI, named-color
   contrast for all palettes, and a light-theme toggle (maps to the app CSS). The legacy
   was hard-coded dark.
8. ✅ **FAST controls.** Native Svelte sliders/color pickers are far snappier than Streamlit
   reruns; consider a `st.plotly_chart`-equivalent "re-render only on commit" for heavy
   graphs (histogram on 50k rows), with a Cancel/Apply for expensive ones.
   *(Debounced re-render + AbortController cancel-on-new-render done in Builder and Explorer)*

---

## 7. Acceptance criteria

- [x] Sidebar "Graphs" group with **Graph Builder** and **Graph Explorer** pages.
- [x] Graph Builder: all 35 chart types build on a user dataset; variable mapping,
      aggregation, axes, labels, palettes, per-series colors, overlays (regression/trend/
      error-bars/reference/mean/median), annotations, and data labels all work; live
      preview updates on control change (debounced).
- [x] Graph Builder export: PNG/SVG/JPEG/HTML at 1-4x scale + copy reproducible code.
- [x] Graph Explorer: all 10 categories / 71 graphs render with native controls from
      schema; interpretation panels show; synthetic data is deterministic.
- [x] (Improvement) Explorer widgets can run on the current dataset.
- [x] All engine functions are pure (no `st.*`); figures use `plotly_dark` + transparent
      paper/plot; charts render through `FigureBlock` (transparent + fullscreen).
- [x] `npm run build` clean; no console errors; engine unit smoke (via temp `.py` scripts
      with `sys.path.insert` into `engine/`) passes for a representative sample of ids.
- [ ] Golden parity for a sample of numbers (r, R², AUC, kappa, ICC, Kaplan-Meier steps)
      vs the legacy code.

---

## 8. Out of scope (explicitly)

- Porting the Streamlit widget layer verbatim; the desktop UI is natively rewritten.
- Server-side animation rendering (Plotly animations cancelled; the legacy "auto-rotate"
  toggle was non-functional and is dropped or reworked as a static camera preset).
- Multi-user / collaboration (local desktop single-user).
- Full 35-chart parity in phase 1: G1 ships all 35 builder types (pure compute is cheap
  to port); if timeline pressure appears, builder chart types can land in priority order
  (Distribution → Comparison → Relationship → Composition → Multivariate → Time series → SPC).

---

## 9. Risks & mitigations

| Risk | Impact | Mitigation | Status |
|---|---|---|---|
| 71 Explorer widgets is a big surface | Long phase G2 | Controls schema drives one generic UI — port widgets in category batches, verify each batch | ✅ Done |
| `st.*` coupling / side effects in legacy | Port bugs | Enforce pure-function porting; golden tests per batch against frozen legacy output | ✅ Done |
| Venn/circle geometry (scipy.optimize) | Fiddly | Port `shared.py` geometry first, test in isolation before any widget depends on it | ✅ Done |
| Live preview latency on big datasets | Slow UX | Preview only fetches a dataset subset (via the existing Arrow/windowed loader); debounce renders | ✅ Done |
| WebView Plotly toolbar export may differ | Export gaps | Build explicit export endpoints (Plotly `toImage`/`toHtml`) reusing Output-page code | ✅ Done |
