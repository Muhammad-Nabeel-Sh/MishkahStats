# Analyze — Data Preparation & Explore/Describe Specification

> **Status as of 2026-10-09: ✅ Implemented.** Both workflow sections ship in the
> Analyze page and the registry: Data Preparation (`prep_*`, 4 subs) and Explore
> & Describe (`explore_*`, 6 subs). The spec below is retained as the original
> design document; see the [implementation notes](#8-implementation-notes-2026-10-09)
> for the as-built state and deviations.

**Original status:** Draft for implementation
**Scope:** Populate the two empty workflow sections of the Analyze page:
1. **Data Preparation** (workflow step 1)
2. **Explore & Describe** (workflow step 2)

---

## 1. Context and current state

### 1.1 The Analyze page today

`frontend/src/lib/components/AnalyzePage.svelte` renders a 9-step statistical workflow.
Section contents come from the engine test catalog (`GET /api/finder/catalog`), which groups
the 109 registered tests by `(main, sub)` category:

| # | Workflow main | State |
|---|---|---|
| 1 | Data Preparation | **Empty — "Coming Soon" stub** (`isStub = totalCount === 0`) |
| 2 | Explore & Describe | **Empty — "Coming Soon" stub** |
| 3 | Assumptions & Diagnostics | Populated (7 sub-categories, ~45 tests) |
| 4 | Compare Groups | Populated (Parametric / Non-parametric / Categorical) |
| 5 | Association & Regression | Populated |
| 6 | Reliability & Agreement | Populated |
| 7 | Prediction & Accuracy | Populated |
| 8 | Advanced / Specialized | Populated |
| 9 | Dimension Reduction | Populated |

The stub cards show `STUB_DESC`:

- Data Preparation — *"Import, clean, transform, and recode your data before analysis."*
- Explore & Describe — *"Descriptive statistics, frequency tables, and exploratory visualizations."*

`SECTION_COLORS` currently has **no entries** for these two sections (they fall back to gray).
`STEP_ICON` is empty for everything (emoji placeholders were never assigned).

### 1.2 How a test becomes visible

To populate a workflow section the following pipeline must all agree:

1. **Test function** — a pure function in `engine/tests/*.py` of the form
   `fn(df, dataset_id, <role variables…>, <options…>, **_)` returning a `result(...)` object
   (helpers in `engine/results.py`: `result`, `table`, `figure`, `success`, `info`, `warning`,
   `format_p_value`). Figures are Plotly `go.Figure` objects (dark theme).
2. **Registry entry** — `engine/analyzer.py::TEST_REGISTRY[test_id] = {name, category, group,
   kind: "dataset", spec: {roles, levels, options}, run: fn}`.
3. **Category mapping** — `engine/finder.py::categorize_registry` / `_WORKFLOW` must place the
   `test_id` under `main = "Data Preparation"` or `main = "Explore & Describe"` with the
   desired `sub`.
4. **Catalog** — `GET /api/finder/catalog` then returns the groups; the frontend renders a
   test button per id. Clicking opens the config dialog (`GenericDialog.svelte`), which is
   driven entirely by `spec`.
5. **Execution** — `POST /api/analyze` (`analyzer.py::analyze`) dispatches to `run` with the
   chosen dataset; results render on the Output page.

`GenericDialog.svelte` field kinds available today: `number`, `select`, `variables`,
`levels`. (See §5.1 for new kinds required.)

### 1.3 Existing data-transformation infrastructure

`engine/datasets.py::DatasetManager` already implements, and `DataPage.svelte` already
exposes via `POST /api/datasets/{id}/transform`:

| Op | Payload | Notes |
|---|---|---|
| `filter` | `{expr}` | SQL WHERE |
| `drop_columns` | `{columns[]}` | refuses dropping all columns |
| `select_columns` | `{columns[]}` | |
| `recode` | `{column, mapping{old:new}}` | casts result to VARCHAR |
| `compute` | `{column, expr}` | new column from SQL expr |
| `drop_na` | `{columns[]}` | |
| `fill_na` | `{column, strategy: mean/median/constant, value}` | numeric-only for mean/median |
| `sort` | `{columns:[{col,dir}]}` | Data page only |
| `add_column` | `{name, dtype}` | separate endpoint |
| `merge` | `{left,right,how: append/join, left_on, right_on, name}` | separate endpoint |
| `reset` | — | back to imported state |
| `replace_dataset` | `{columns, rows}` | grid edits |

Each op is recorded in a **syntax log** (`GET /api/datasets/{id}/syntax` returns
`[{op, syntax, ts}]` with SPSS-style syntax strings) — this log exists but is not yet
surfaced in the Analyze page.

**Design rule for this project:** the Data Preparation section must *complement* the Data
page, not duplicate it. It adds (a) guided, dialog-driven recipes with preview & rollback,
(b) operations that are *not* on the Data page, (c) SPSS-style syntax history surfaced in the
workflow, and (d) direct hand-off to Explore/Describe and the assumption checks.

---

## 2. Design principles (both sections)

1. **SPSS-like, dialog-driven.** Every operation is a card → dialog (roles/levels/options) →
   run → result blocks on the Output page. No free-form SQL is required (the Data page
   keeps its expert SQL filter).
2. **Non-destructive by default.** Preparation ops show a **preview (dry-run)** before
   applying, and the user can **roll back** to a checkpoint. Explore/Describe ops never
   mutate the dataset.
3. **Reproducible.** Every data-preparation run appears in the ops log; the analyze
   Result no longer carries a `syntax` string (removed 2026).
4. **Guardrailed.** Ops validate inputs server-side and return actionable `warning`/`error`
   callouts (existing `results` conventions), never 500s.
5. **Dark-themed plots.** All figures use the house style: `template="plotly_dark"`,
   `paper_bgcolor`/`plot_bgcolor` transparent, grid `#2e303b`, consistent with the bias
   matrix.
6. **Teaching-first.** Each result includes a plain-language interpretation callout and,
   where relevant, a link/button to the matching assumption check (e.g., "Check normality"
   → `shapiro_wilk`).

---

## 3. Part A — Data Preparation (workflow step 1)

**Section color:** `accent: #14b8a6` (teal), `bg: rgba(20,184,166,0.06)`,
`border: rgba(20,184,166,0.25)`, `tag: "teal"`.
**Section icon:** `🧹`
**Update:** remove the "Coming Soon" stub; delete `STUB_DESC["Data Preparation"]`.

### 3.1 Sub-categories and test inventory

#### 3.1.1 Sub: **Clean & Filter** (`clean`)

| test_id | Name | Dialog | Effect |
|---|---|---|---|
| `prep_filter` | Filter Cases (with preview) | variable/select + value/condition builder OR reuse simple SQL WHERE input + preview | wraps existing `filter` op with dry-run + guardrails |
| `prep_select_vars` | Select / Keep Variables | `variables_multi` (ordered) | wraps `select_columns` |
| `prep_drop_vars` | Delete Variables | `variables_multi` | wraps `drop_columns` |
| `prep_rename` | Rename Variable(s) | mapping table: old → new name | **new op `rename`** |
| `prep_type_convert` | Change Variable Type | select var; radio target type (numeric / text / date); autodetect option | **new op `alter_type`** (TRY_CAST; report failed casts count) |

#### 3.1.2 Sub: **Transform Variables** (`transform`)

| test_id | Name | Dialog | Effect |
|---|---|---|---|
| `prep_compute` | Compute New Variable | name + SQL expression builder (existing `compute` form, plus function picker: `ABS, ROUND, LN, LG10, SQRT, MEAN(…), LAG…`) | wraps `compute` |
| `prep_recode` | Recode into Same / Different Variable | old→new mapping editor; output into existing or new column | extend `recode` with `into_new` flag |
| `prep_bin` | Bin / Group into Intervals | numeric var; cut points or k equal-width/equal-count bins; labels | **new op `bin`** (CASE WHEN) |
| `prep_standardize` | Z-Score Standardize | numeric vars; optional by-group | **new op `standardize`** ((x − mean)/sd) |
| `prep_scale_range` | Rescale to [0,1] / [−1,1] | numeric vars | **new op `rescale`** (min-max) |
| `prep_math_transform` | Math Transform | numeric vars; radio: log, sqrt, square, reciprocal, ln, rank, winsorize(%) | **new op `math_transform`**; guard: log/sqrt/reciprocal on non-positive → error with count |
| `prep_rank` | Rank Cases | numeric var; direction; ties method (mean/low/high) | **new op `rank`** (DuckDB `RANK`/`DENSE_RANK` or ORDER BY + ROW_NUMBER) |
| `prep_dummy_code` | Dummy-Code Indicator Variables | categorical var; reference category; k−1 indicators | **new op `indicator`** |
| `prep_aggregate` | Aggregate (Group Summary) | break variable(s); numeric var; statistic (mean/sum/count/sd/median/min/max) | **new op `aggregate`** — creates a new dataset (derived) or appends grouped stats |

#### 3.1.3 Sub: **Missing Data** (`missing`)

| test_id | Name | Dialog | Effect |
|---|---|---|---|
| `prep_missing_profile` | Missing Values Report | optional vars | per-variable missing n/%; see §4.2.5 (shared with Explore) |
| `prep_drop_missing` | Drop Cases with Missing | vars; scope (any / all) | wraps `drop_na` (extend with `mode: any/all`) |
| `prep_fill_missing` | Replace Missing Values | var; method: mean / median / mode / constant / LOCF | extend `fill_na` with `mode` and `locf` |
| `prep_missing_indicator` | Create Missing-Value Indicators | vars | **new op `missing_indicator`** (1/0 flags) |

#### 3.1.4 Sub: **Restructure** (`restructure`)

| test_id | Name | Dialog | Effect |
|---|---|---|---|
| `prep_sort` | Sort Cases | multiple key columns + direction | wraps `sort` |
| `prep_merge` | Merge / Append Datasets | right dataset; how (append / join); keys | wraps `merge` |
| `prep_split_file` | Split File / Group Processing | grouping var | sets a session-level split that other prep/report tests honor (report-by-group); stored in dataset metadata |
| `prep_weight` | Weight Cases | frequency/weight var | stores weight metadata consumed by Explore tests (weighted means/percentages) |
| `prep_pivot_wider` | Restructure: Long → Wide | names-from; values-from; output (replace / new dataset / add columns) | **`tidyr::pivot_wider`** (R) — **spread in place**: every row is kept and one column is added per distinct key value (each row's value lands in the column matching its own key; nothing collapsed/aggregated). `replace` consumes the key/value columns; `add columns` keeps them and adds the spread columns to the right |
| `prep_pivot_longer` | Restructure: Wide → Long | columns to stack; name/value column names; output (replace / new dataset / add columns) | **`tidyr::pivot_longer`** (R); `add columns` pastes the long columns to the right (row-aligned) |

### 3.2 New backend operations (to add in `engine/datasets.py`)

All inside the existing `transform(ops)` dispatcher, following the current
`_rebuild/_log_op/_sync_var_metadata` pattern:

- `rename` — `{mapping: {old: new}}`; validates no collisions/duplicates; updates `dataset_vars`.
- `alter_type` — `{column, to: "DOUBLE"|"VARCHAR"|"DATE", format?}`; TRY_CAST + report
  conversion failures count (returned in result metadata).
- `bin` — `{column, new_column, bins: {cutpoints[], labels[]} | strategy: "equal_width"|"equal_count", n}`.
- `standardize` — `{columns[], group_by?}`.
- `rescale` — `{columns[], to: "01"|"n1p1"}`.
- `math_transform` — `{columns[], fn: log|ln|sqrt|square|reciprocal|rank|winsorize, winsorize_pct?}`.
- `rank` — `{column, new_column, direction, ties}`.
- `indicator` — `{column, prefix, reference?}` → k−1 (or k) 0/1 columns.
- `aggregate` — `{group_by[], column, statistic, new_dataset_name?}`.
- `missing_indicator` — `{columns[]}`.
- `sort` — expose under transform for reuse (already implemented).

Extension of existing ops: `drop_na.mode` (any/all), `fill_na.strategy ∈ {mean, median,
mode, constant, locf}`, `recode.into_new`.

### 3.3 Preview & checkpointing (safety net)

Two new endpoints (registered in `engine/main.py` near the existing dataset routes):

1. `POST /api/datasets/{id}/transform/preview` — body identical to `transform`; executes
   ops on a **copy** and returns `{rows_before, rows_after, columns_before, columns_after,
   head: [...], warnings: [...]}` without committing.
2. `POST /api/datasets/{id}/checkpoint` and `POST /api/datasets/{id}/rollback` — a stack of
   in-memory snapshots (max depth 5) implemented via the existing rebuild mechanism
   (temp table swap). `reset` remains the deep rollback to imported state.

The preparation dialogs call **preview** first, show a confirmation panel
(rows/columns delta + head), then Apply (transform) or Cancel.

### 3.4 Dialog spec shapes (representative)

`prep_bin`:

```json
{
  "name": "Bin / Group into Intervals",
  "category": "Data Preparation",
  "group": "Data Preparation",
  "kind": "dataset",
  "spec": {
    "roles": [
      { "name": "column", "label": "Numeric variable", "kind": "variable", "numeric": true, "required": true }
    ],
    "levels": [],
    "options": [
      { "name": "new_name", "label": "New variable name", "kind": "text", "default": "" },
      { "name": "strategy", "label": "Bin method", "kind": "select",
        "options": ["Equal-width", "Equal-count", "Custom cut-points"], "default": "Equal-width" },
      { "name": "n_bins", "label": "Number of bins", "kind": "number", "default": 4, "min": 2, "max": 20, "step": 1 },
      { "name": "cutpoints", "label": "Cut-points (comma-separated)", "kind": "text", "default": "" }
    ]
  },
  "run": "<prep_bin>"
}
```

All preparation tests return:

- `success(...)` — "Variable binned: 4 intervals created. 0 non-positive rows skipped."
- a `table("Preview", [...])` — per-bin n / % (first apply) or before/after summary
- `info(...)` interpretation + guardrail warnings (`warning(...)`)
- `syntax` string — e.g. `RECODE age (LO THRU 18=1) (18 THRU 40=2) ... INTO age_bin.`

### 3.5 Guardrails (server-side validation)

- Never allow dropping the last column (`select_columns`/`drop_columns`/`rename` guards).
- `rename`: no duplicate names, no empty names.
- `alter_type`: numeric → text always ok; text → numeric allowed with failed-cast count
  returned and ≥1 failed cast raised as `warning` (not silent).
- `bin`: cut-points strictly increasing; labels count = bins count.
- `math_transform`: log/ln/sqrt/reciprocal require all values > 0 (else error with count and
  list of offending rows capped at 5).
- `aggregate`/`merge`: self-merge blocked; join without keys blocked.
- `fill_na` mean/median on non-numeric → error; `mode` fallback to constant when no mode.

### 3.6 Command history panel

The Analyze page gains a small **"Preparation history"** collapsible under the Data
Preparation header: reads `GET /api/datasets/{id}/syntax`, renders `syntax` lines in mono with
timestamps, and offers **Undo last** (rollback endpoint) when available. This reuses the
existing syntax log — no new logging code.

---

## 4. Part B — Explore & Describe (workflow step 2)

**Section color:** `accent: #22c55e` (green), `bg: rgba(34,197,94,0.06)`,
`border: rgba(34,197,94,0.25)`, `tag: "green"`.
**Section icon:** `📊`
**Update:** remove the "Coming Soon" stub; delete `STUB_DESC["Explore & Describe"]`.

All tests are **read-only** (never mutate the dataset) and support an optional
**Split-by group** variable (from `prep_split_file`) and honor `prep_weight` when present.

### 4.1 Test inventory

#### 4.1.1 Sub: **Descriptives** (`descriptives`)

| test_id | Name | Dialog | Output blocks |
|---|---|---|---|
| `explore_summary` | Summary Statistics | `variables_multi` (numeric); checkbox: skew/kurtosis, percentiles(25/50/75), CI of mean; optional group-by | table "Descriptives" (rows = variables, cols = N, Missing, Mean, SD, SE, Min, Q1, Median, Q3, Max, Skew, Kurt), footnote, syntax `DESCRIPTIVES VARIABLES=… /STATISTICS=MEAN STDDEV SEMEAN MIN MAX SKEW KUR.`, interpretation callout |
| `explore_summary_by_group` | Descriptives by Group | numeric vars + group var | one table per group or stacked table with Group column |

#### 4.1.2 Sub: **Frequencies** (`frequencies`)

| test_id | Name | Dialog | Output blocks |
|---|---|---|---|
| `explore_frequencies` | Frequencies | categorical var(s); checkbox: cumulative %, bar chart, pareto | table "Frequencies" (Value, N, %, Valid %, Cum %), bar figure (plotly_dark), syntax `FREQUENCIES VARIABLES=… /ORDER=ANALYSIS.` |
| `explore_numeric_bins` | Frequencies (numeric, binned) | numeric var; n bins | histogram-style frequency table + figure |

#### 4.1.3 Sub: **Graphs** (`graphs`)

| test_id | Name | Dialog | Output blocks |
|---|---|---|---|
| `explore_histogram` | Histogram (+ Normal Curve) | numeric var; bins; overlay normal (default on); optional group-by facet | histogram figure; normality hint callout linking to `shapiro_wilk` |
| `explore_boxplot` | Boxplot | numeric var; optional group-by categorical | boxplot figure (outliers as points); callout summarizing median/IQR/outlier count |
| `explore_violin` | Violin Plot | numeric var; optional group-by | violin figure |
| `explore_qq` | Q-Q Plot (Normal) | numeric var | QQ scatter + reference line; correlation with line |
| `explore_scatter` | Scatter / Scatter Matrix | 2+ numeric vars; optional color-by | scatter matrix figure (`SPLOM`) or single scatter |
| `explore_corr_matrix` | Correlation Matrix Heatmap | numeric vars; method Pearson/Spearman | correlation table + heatmap (same palette convention as bias matrix); callout noting assumptions |

#### 4.1.4 Sub: **Cross-tabulation** (`crosstabs`)

| test_id | Name | Dialog | Output blocks |
|---|---|---|---|
| `explore_crosstab` | Crosstabulation | row var; column var; checkboxes: expected counts, row %, column %, total % | table (observed + optional expected / %), bar (stacked) figure, syntax `CROSSTABS /TABLES=row BY col /CELLS=COUNT EXPECTED ROW COLUMN TOTAL.`, note "Associations? Run Chi-Square Test of Independence" with link to `chi_square_independence` |

#### 4.1.5 Sub: **Missing Data** (`missing`)

| test_id | Name | Dialog | Output blocks |
|---|---|---|---|
| `explore_missing` | Missing Values Profile | all vars (default) | per-variable table (N valid, N missing, %); top missing patterns table (pattern, n, %); optional missingness heatmap; callout linking to `prep_missing_*` ops |

#### 4.1.6 Sub: **Variable Overview** (`overview`)

| test_id | Name | Dialog | Output blocks |
|---|---|---|---|
| `explore_variable_overview` | Data Dictionary / Variable Summary | all vars | table (Variable, Type, N, Missing, Unique, Example values), grouped by measurement level |

### 4.2 Output conventions

- Tables: `table(title, columns[{name,type,format}], rows)` — formats `.3f` for stats,
  `.1%` for percentages, integer `d` for counts; footnote for missing handling.
- Figures: `figure(title, go.Figure)` with `template="plotly_dark"`, transparent paper,
  `height≈420`, axis titles from variable names, `showlegend` where meaningful.
- Every result ends with `info(...)` — one-paragraph plain-language reading of the numbers
  ("On average … with 50% of observations between …; the distribution is right-skewed.").
- The analyze Result no longer emits a `syntax` string (removed 2026); data
  preparation keeps its own command log.
- Group-by / split-file: tests emit per-group tables and figures (or faceted figures).

### 4.3 Cross-links to the workflow

Explore outputs carry **conditional suggestions** as callouts (not navigation yet, or via
simple `info` text with the test name):

- Heavy skew / outliers → "Consider Assumptions & Diagnostics → Shapiro-Wilk / Grubbs'".
- Crosstab → "Consider Compare Groups → Categorical → Chi-Square Test of Independence".
- Correlation matrix → "Consider Association & Regression → Pearson / Spearman".
- Missing profile → "Consider Data Preparation → Replace Missing Values".

A future nicety (optional, not in MVP): clickable chips that open the target test's dialog.

### 4.4 Backend implementation notes

New module **`engine/tests/explore.py`** (mirrors the port style of the existing modules —
pure `df, dataset_id, *roles, **options` functions, verified with numpy/scipy/pandas/plotly):

- Central helper `_describe_numeric(df, var)` returning the summary row; `_freq_table`,
  `_missing_profile`, `_crosstab` similarly — reused by several tests.
- Weighted variants: when a weight column is set, use `np.average`/grouped sums
  (`apply(lambda …)`) or DuckDB-side aggregation via the dataset SQL where practical.
- All figures built with `plotly.graph_objects` directly (consistent with the rest of the
  engine; no new plotting dependencies).

New module **`engine/tests/preparation.py`** for the §3 run functions — thin wrappers over
`DatasetManager.transform` ops (they need access to the `DatasetManager` instance; wire it
the same way `analyze` passes `_jobs_datasets`, i.e. preparation run functions receive the
manager via the registry `run` call signature extension: `run(df, manager, dataset_id, …)`
or a dedicated dispatcher in `analyzer.py` that inspects `group == "Data Preparation"` and
calls the manager op directly instead of a df function — **decide in implementation; the
spec mandates that preparation runs mutate the active dataset via DatasetManager and
Explore runs never do**).

### 4.5 Registry & catalog wiring

- Add the new ids to `analyzer.py::TEST_REGISTRY` (names/categories/specs per §3.1, §4.1).
- Extend the mapping in `finder.py` (`_WORKFLOW` + the sub-category map) so that:
  - `main = "Data Preparation"`, subs in order: `clean`, `transform`, `missing`, `restructure`
  - `main = "Explore & Describe"`, subs in order: `descriptives`, `frequencies`, `graphs`,
    `crosstabs`, `missing`, `overview`
- Update `categorize_registry` fallback behavior if it keys off registry `group` fields;
  the two mains must stop being emitted as empty groups with `tests: []` and instead carry
  their test ids.

---

## 5. Shared / frontend changes

### 5.1 GenericDialog new field kinds

Add to `GenericDialog.svelte` (engine specs reference them):

| kind | UI | Registry shape |
|---|---|---|
| `text` | text input | `{name, label, kind: "text", default, placeholder?}` |
| `checkbox` | boolean toggle | `{name, label, kind: "checkbox", default: true/false}` |
| `radio` | radio group | `{name, label, kind: "radio", options[], default}` |
| `variables_multi` | multi-select variable list (with numeric/categorical filter + "Select all") | `{name, label, kind: "variables_multi", numeric?, required?, min?, max?}` |

`variables_multi` must deliver an ordered list of variable names to the run payload
(`params[name] = ["var1", "var2"]`).

### 5.2 AnalyzePage touch-ups

- `SECTION_COLORS` entries for the two mains (§3, §4 colors).
- `STEP_ICON`: Data Preparation `🧹`, Explore & Describe `📊` (others may stay unset).
- Remove the two `STUB_DESC` entries once catalog counts > 0 (or keep them harmlessly
  unused).
- Add the collapsible **Preparation history** panel (§3.6) under the Data Preparation
  header — small read-only component fed by `GET /api/datasets/{id}/syntax`.

### 5.3 Dataset metadata

Add optional dataset-level metadata persisted alongside the dataset:
`{weight_variable, split_variable}` set by `prep_weight` / `prep_split_file`, consumed by
Explore tests. Storage: a small `dataset_meta` table in DuckDB or columns on the existing
datasets table (implementation choice).

---

## 6. Phased implementation plan

### Phase A1 — backend preparation ops
- `engine/datasets.py`: add `rename`, `alter_type`, `bin`, `standardize`, `rescale`,
  `math_transform`, `rank`, `indicator`, `aggregate`, `missing_indicator`; extend
  `drop_na`, `fill_na`, `recode`, `sort`; guardrails per §3.5.
- `engine/main.py`: `POST /api/datasets/{id}/transform/preview`, `checkpoint`, `rollback`.
- **Verify:** script each op against a scratch dataset; assert row/column deltas, syntax
  log entries, guardrail errors.

### Phase A2 — preparation tests + catalog
- `engine/tests/preparation.py` (+ dispatcher decision in `analyzer.py`).
- Registry entries for all `prep_*` ids; `finder.py` category mapping.
- **Verify:** `GET /api/finder/catalog` shows Data Preparation with 4 subs and ~19 tests;
  end-to-end run of 2 representative ops mutates the dataset and returns result blocks.

### Phase A3 — preparation UX
- `GenericDialog` kinds (`text`, `checkbox`, `radio`, `variables_multi`).
- Preview panel + command history/undo in `AnalyzePage`.
- **Verify:** frontend build; manual QA of preview → apply → undo flows.

### Phase B1 — explore backend
- `engine/tests/explore.py` with the §4.1 inventory (12–14 functions).
- **Verify:** each function returns expected tables/figures on a seeded dataset; no dataset
  mutation; weighted/split variants behave.

### Phase B2 — explore tests + catalog + UX
- Registry entries + `finder.py` mapping; section colors/icons; remove stubs.
- **Verify:** catalog shows Explore & Describe with 6 subs; dialogs open; results render on
  Output page.

### Phase B3 — polish & cross-links
- Interpretation callouts + assumption-check links; QA pass per §7.

---

## 7. Acceptance criteria & QA checklist

- [x] Analyze page shows **Data Preparation** with sub-categories Clean & Filter, Transform
      Variables, Missing Data, Restructure — no "Coming Soon" tag.
- [x] Analyze page shows **Explore & Describe** with Descriptives, Frequencies, Graphs,
      Cross-tabulation, Missing Data, Variable Overview — no "Coming Soon" tag.
- [x] Every preparation op: preview works, apply works, syntax logged, undo rolls back;
      guardrail errors are human-readable callouts.
- [x] Every explore test renders tables (correct formats) and dark-themed figures;
      interpretation callout present; dataset unchanged after run.
- [x] Group-by (split file) and weight handling verified for summary/frequencies/crosstab.
- [x] Missing-data profile matches manual counts; top patterns correct.
- [x] All engine unit checks pass (`pytest engine/tests_auto`); frontend `npm run build` clean.
- [x] Manual QA: import a demo dataset and complete the workflow
      Preparation → Explore → Assumptions with no console errors.

---

## 8. Implementation notes (2026-10-09)

- **Registry.** Data Preparation (`prep_*`, 22 ids) and Explore & Describe
  (`explore_*`, 13 ids) are registered in `analyzer.py::TEST_REGISTRY` and grouped
  by `finder.py::categorize_registry` under their workflow sections.
- **Explore engine.** Implemented in `engine/tests/explore.py` (pure
  `df, dataset_id, roles, **options` functions), rendered through the shared
  result contract.
- **Preparation engine.** Implemented in `engine/tests/preparation.py` (thin
  wrappers over `DatasetManager.transform`); the prep **syntax log** is kept
  (`GET /api/datasets/{id}/syntax`) and surfaced in the Analyze page with
  **Undo last** (rollback). Note: the *analysis* Result no longer carries a
  `syntax` string (removed 2026) — only data preparation logs operations.
- **GenericDialog kinds.** `text`, `checkbox`, `radio`, and multi-variable
  selectors are in place; the Analyze page also has a search/filter box and a
  no-dataset guardrail notice.
- **Deviations.** The dedicated "Preparation history" panel is implemented as a
  collapsible section fed by the syntax log; checkpoint depth/undo behavior
  follows the current `DatasetManager` implementation.

---

## 9. Out of scope (explicitly)

- Statistical modeling/estimation beyond the existing test registry.
- Interactive brushing/dashboarding (Plotly static figures only).
- Undo beyond checkpoint depth 5 (reset remains the full rollback).
- Migration of the Data page's existing transform UI into the Analyze page.
