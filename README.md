# Statistics Desktop

Cross-platform desktop statistics application — an SPSS-like workflow (Data Editor → Analysis Dialogs → Output Viewer) built with Tauri 2 + Svelte 5 + Python/FastAPI + DuckDB. Migrated from the Streamlit mini-apps in `../Statistics WebApp`.

## Tech Stack

| Layer | Technology |
|---|---|
| Desktop shell | Tauri 2 (Rust), spawns engine sidecar + native window |
| Frontend | Svelte 5, TypeScript, Vite 7 |
| Charting | Plotly.js (plotly.js-dist-min 3.x) |
| Spreadsheet | @univerjs/presets (sheet editor) |
| Data grid | @finos/perspective (interactive pivot/table) |
| Math rendering | KaTeX |
| Engine | Python 3.12+, FastAPI, uvicorn |
| Database | DuckDB (embedded, `~/.statistics-desktop/datasets.duckdb`) |
| Data science | NumPy, SciPy, Pandas, PyArrow |
| File support | pyreadstat (.sav/.sas7bdat), openpyxl (.xlsx) |

## Project Layout

```
StatisticsDesktop/
├── engine/               Python FastAPI sidecar
│   ├── main.py           All API routes (~60 endpoints)
│   ├── analyzer.py       Statistical test registry (100+ tests)
│   ├── results.py        Result formatting + Plotly figure rendering
│   ├── graph_builder.py  35 chart types for user data (pure compute)
│   ├── graphs/           76 teaching graphs (10 category modules)
│   │   ├── distribution.py   15 graphs
│   │   ├── comparison.py     13 graphs
│   │   ├── correlation.py    6 graphs
│   │   ├── regression.py     10 graphs
│   │   ├── diagnostic.py     5 graphs
│   │   ├── agreement.py      3 graphs
│   │   ├── multivariate.py   6 graphs
│   │   ├── survival.py       6 graphs
│   │   ├── meta_analysis.py  5 graphs
│   │   ├── post_hoc.py       7 graphs
│   │   └── shared.py         Data-gen helpers + theming
│   ├── calculators/      Power & sample size calculators
│   ├── datasets.py       Built-in dataset management
│   ├── finder.py         Statistical test finder logic
│   ├── study_designs.py  Study design wizard logic
│   ├── solved_examples.py Step-by-step worked examples
│   └── registry_details.py Test metadata registry
├── frontend/             Svelte 5 + TypeScript UI
│   └── src/lib/
│       ├── components/   All page components
│       ├── api.ts        API client layer
│       ├── stores.ts     Svelte stores (activeDatasetId, currentPage)
│       └── types.ts      Shared TypeScript types
├── desktop/              Tauri 2 shell (Rust)
└── shared/               JSON schemas (result contract)
```

## Pages

The sidebar is organized into four groups:

### Workflow
| Page | Description |
|---|---|
| **Data** | Import CSV/Excel/SPSS/text files, browse built-in datasets, view data in a spreadsheet or Perspective data grid, manage dataset metadata |
| **Analyze** | Run 100+ statistical tests grouped by category (descriptives, t-tests, ANOVA, regression, nonparametric, correlation, proportions, effect sizes, reliability, diagnostics). Each test opens a configuration dialog, runs on the active dataset, and appends results to the Output page |
| **Output** | Scrollable log of all analysis results, each rendered as a styled card with Plotly charts, APA-formatted tables, and interpretation text. Supports PNG export and LaTeX modal for individual equations |

### Calculators
| Page | Description |
|---|---|
| **Power & Sample Size** | Interactive calculators for t-test, ANOVA, correlation, proportion, regression, survival, reliability, and effect-size conversion. Each calculator shows a power curve and accepts parameter input |

### Reference
| Page | Description |
|---|---|
| **Test finder** | Decision-tree wizard: answer questions about your data and research design, get recommended statistical tests with links to run them |
| **Step-by-Step** | Worked examples for common tests (t-test, ANOVA, chi-square, correlation, regression, etc.) showing formulas, calculations, and interpretation |
| **Glossary** | Searchable glossary of statistical terms with LaTeX-rendered formulas |
| **Study designs** | Interactive wizard that recommends study designs based on your research constraints (intervention, randomization, blinding, outcome timing, etc.) |

### Graphs
| Page | Description |
|---|---|
| **Graph Builder** | Point-and-click chart builder over user datasets. 35 chart types across 7 categories with full control over axes, labels, palettes, overlays, annotations, and data labels |
| **Graph Explorer** | 76 pre-built teaching graphs organized into 10 categories. Each graph generates its own synthetic data with interactive controls. Optionally runs on the user's real dataset |

## Graph Builder — 35 Chart Types

Build publication-quality charts from your data with a visual interface:

| Category | Chart Types |
|---|---|
| Distribution (8) | Histogram, density, box, violin, strip/swarm, ridgeline, dot, ECDF |
| Comparison (7) | Bar, grouped bar, stacked bar, error bar, box comparison, violin comparison, population pyramid |
| Relationship (9) | Scatter, line, bubble, SPLOM, contour, 3D scatter, hexbin, marginal, dual-axis combo |
| Composition (5) | Pie, area, sunburst, treemap, waterfall |
| Multivariate (5) | Heatmap, correlation heatmap, parallel coordinates, parallel categories, correlogram |
| Time Series (2) | Time series, run chart |
| SPC (1) | Pareto |

**Features:**
- Variable mapping contextual per chart type (X, Y, Y2, Z, color/group, facet, size, SPLOM dims, etc.)
- Aggregation (mean/sum/count/median/min/max) for categorical X
- Axes: linear/log/ln/sqrt/reversed scale, manual min/max, tick format, grid, zero baseline
- Palettes: 10 qualitative + 10 continuous colorscales; per-series color overrides
- Overlays: regression line (w/ R²), trend lines (polynomial 1-6, exp, log, power) with 95% CI, error bars (SE/SD/95% CI), reference lines, mean/median lines
- Data labels (9 positions, decimals, font size)
- Annotations with arrows
- Export: PNG/SVG/JPEG/HTML at 1-4x scale, CSV data download, copy reproducible Python code
- Collapsible option panels (Axes, Legend & color, Aggregation, Values & markers, Labels & legend, Overlays, Format, Annotation, Chart-specific)
- AbortController-powered cancel for in-flight renders
- Debounced live preview (400ms)

## Graph Explorer — 76 Teaching Graphs

Interactive educational visualizations organized into 10 categories:

| Category | Graphs | Examples |
|---|---|---|
| Distribution | 15 | Histogram, KDE, box, violin, Q-Q, P-P, raincloud, stem-and-leaf, frequency polygon, polar density, PDF, Pareto, dot, population pyramid, ridgeline |
| Comparison | 13 | Grouped bar, error-bar, paired line, box/violin comparison, beeswarm, time series, pie, area, stacked bar, Sankey, Cleveland dot, Venn |
| Correlation | 6 | Scatter, heatmap, bubble, monotonic-vs-linear, SPLOM, hexbin |
| Regression | 10 | Linear, multiple-regression surface, logistic, multinomial, ordinal, Poisson, residuals-vs-fitted, polynomial, regularization path, growth curve |
| Diagnostic | 5 | Confusion matrix, ROC, precision-recall, sensitivity-specificity threshold, calibration |
| Agreement | 3 | Bland-Altman, Cohen's kappa, ICC |
| Multivariate | 6 | PCA, MANOVA clouds, cluster, 3D scatter, parallel coordinates, contour |
| Survival | 6 | Kaplan-Meier, Nelson-Aalen, hazard, cumulative hazard, Cox PH, survival heatmap |
| Meta-Analysis | 5 | Forest, funnel, Galbraith, Baujat, leave-one-out |
| Post-Hoc | 7 | CI comparison, forest, compact letter display, significance heatmap, network, Gardner-Altman estimation, raincloud post-hoc |

**Features:**
- Schema-driven controls (number, boolean, select) — one generic `ExplorerControls.svelte` renders all 76 widgets
- Three-pane layout: left (category + chart list), center (chart), right (controls)
- Interpretation & Guidance panel below the chart (4 boxes: Interpretation, When to Use, Associated Tests, Common Mistake)
- "Use current dataset" toggle — run any teaching graph on your real data
- Deterministic synthetic data (seeded `np.random.seed`)
- Debounced renders with AbortController cancellation

## Engine Architecture

All engine functions are **pure** — no Streamlit dependencies, no side effects, no session state. Every function returns data (Plotly figure dicts, test results, etc.).

**Key modules:**
- `analyzer.py` — Registry of 100+ statistical tests, each as a pure function `(df, params) -> result_dict`
- `graph_builder.py` — `make_chart(df, chart_type, mapping, opts) -> dict` for all 35 Builder chart types
- `graphs/` — 76 Explorer widgets, each as `(controls) -> Figure` with controls schema + help content
- `results.py` — Result formatting, Plotly figure rendering, `_decode_plotly_bdata` for Plotly 6.x compatibility
- `calculators/power.py` — Power/sample-size calculations for 8 test families
- `datasets.py` — Built-in dataset management, DuckDB persistence

**API endpoints (~60):**
- `POST /api/analyze` — Run any statistical test
- `GET /api/datasets` — List available datasets
- `GET /api/datasets/{id}/meta` — Variable metadata
- `POST /api/datasets/import` — Upload CSV/Excel/SPSS
- `POST /api/graph/builder/render` — Render a Builder chart
- `POST /api/graph/builder/preview` — Fast preview (capped rows)
- `GET /api/graph/builder/catalog` — Chart type registry
- `POST /api/graph/explorer/render` — Render an Explorer graph
- `GET /api/graph/explorer/catalog` — Explorer graph registry
- `POST /api/power` — Power calculator
- `POST /api/test-finder` — Test recommendation
- `POST /api/study-design` — Study design recommendation
- Plus ~50 more for analysis, datasets, and utilities

## Glassmorphism Design

The entire app uses a consistent glassmorphism aesthetic:
- Dark theme with `plotly_dark` Plotly template
- Transparent paper/plot backgrounds on all charts (glass shows through)
- Frosted glass cards with `backdrop-filter: blur` + `saturate`
- SVG icons, Source Sans 3 + Source Code Pro fonts
- Fullscreen chart modal via `document.body` portal (escapes transformed ancestors)

## Dev Quickstart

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

## Building

```sh
cd frontend && npm run build   # produces dist/
cd desktop && npx tauri build   # produces native installer
```

`npm run build` passes clean (only pre-existing a11y warnings from Svelte).
