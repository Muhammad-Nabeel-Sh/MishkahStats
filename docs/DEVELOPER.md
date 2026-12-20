# Developer guide

**Updated:** 2026-12-14.

This guide covers how Mishkah Stats is put together, how to run and test it from
source, and how installers and updates are built and released.
[ROADMAP.md](ROADMAP.md) covers what the app does and what is missing.
[VALIDATION.md](VALIDATION.md) covers how its numbers are checked. The user guide
(`docs/guide`) and the course kit (`docs/course`) are the documentation site
(`mkdocs.yml`).

It replaces the earlier architecture, running, R-migration, data-view, data-prep
and data-tables documents, and the finished design specs and plans.

---

## 1. System overview

```
Tauri 2 shell (Rust)
 ├─ spawns the Python engine on a random port, with a per-launch token
 ├─ loads the Svelte 5 frontend (Vite dev server, or the bundled dist/)
 └─ injects the engine address into the webview (window.__ENGINE__)

Frontend (Svelte 5 + TypeScript)
 └─ HTTP/JSON → FastAPI engine on localhost

Engine (Python 3.14, FastAPI, uvicorn)
 ├─ TEST_REGISTRY: 357 analyses + 29 data-preparation steps → analyze()
 ├─ DuckDB dataset store (~/.mishkah-stats/datasets.duckdb)
 ├─ R bridge: a pool of persistent Rscript workers (JSON lines)
 └─ script, pipeline and scheduler runners (isolated child processes)
```

Engine functions are **pure**: data in, result blocks out, with no session state.
The frontend does **no statistical computation**. It renders the engine's typed
blocks and LaTeX.

**Security.** The shell makes a random token at each launch and passes it to the
engine in `MISHKAH_TOKEN`. Every request must send `Authorization: Bearer <token>`.
The engine also rejects foreign `Origin` headers and non-loopback `Host` headers
(`engine/security.py`). User SQL and filters go through `engine/sql_guard.py`. An
engine started by hand without a token is in browser-dev mode, and only allows the
Vite origin `http://localhost:1420`; add others with `MISHKAH_ALLOWED_ORIGINS`
(comma-separated).

---

## 2. Running from source

One-time setup:

```sh
cd engine && python -m venv .venv && .venv\Scripts\python -m pip install -r requirements.txt
cd ../frontend && npm install
cd ../desktop && npm install
```

The bundled R runtime lives at `engine/r/<platform>/` and is found automatically, so
no system R is needed (`/api/r/health` reports `bundled: true`). To build it, see
§10.2.

**Browser dev** (no Rust needed):

```sh
cd frontend
npm run dev          # http://localhost:1420
```

The dev server keeps an engine running on port 8765 (`frontend/engine-autostart.ts`).
It starts one if none answers, restarts it if it stops, and stops it with the dev
server. An engine you started yourself is left alone:
`cd engine; .venv\Scripts\python main.py --port 8765` (also `--data-dir <path>` and
`--legacy-dir <path>`). With no injected `window.__ENGINE__`, the frontend uses
`http://127.0.0.1:8765`.

**Desktop shell:**

```sh
cd desktop
npm run tauri dev
```

The shell starts Vite, compiles itself (the first build is slow), opens the window,
and spawns `engine/.venv/Scripts/python.exe main.py --auto-port`. It reads
`ENGINE_PORT=<port>` from stdout once the dataset store is open. If the engine
prints `ENGINE_ERROR=<reason>` or exits instead, the app shows that reason. The
shell uses the default DuckDB file, so stop any standalone engine on the default data
dir first.

**Tests:**

```sh
$env:STATISTICS_R_HOME="D:\Projects\StatisticsDesktop\engine\r\win-x64"
engine\.venv\Scripts\python.exe -m pytest engine\tests_auto -q   # R-backed tests run when R is present
cd frontend; npx vitest run; npm run check; npm run build
```

Contract tests guard the invariants in §3:
- `test_result_contract.py`;
- `test_registry_specs.py`;
- `test_steps_source.py`;
- `test_website_numbers.py`, which keeps the README and website counts true.

**Troubleshooting**

| Symptom | Cause and fix |
|---|---|
| 404 on new endpoints | An old engine holds the port: `netstat -ano \| findstr :8765`, then `Stop-Process -Id <PID>` |
| `datasets.duckdb ... used by another process` | Two engines share a data dir; stop one or give it `--data-dir` |
| ``linker `link.exe` not found`` | Add **Desktop development with C++** in Visual Studio Installer |
| Desktop window doesn't open | Read the Tauri output; install WebView2 on Windows |
| "Engine unreachable" | Check the `[engine]` lines of `npm run dev` and `http://127.0.0.1:8765/health` |
| R not detected | `engine/r/<platform>/bin/Rscript` must exist and `GET /api/r/health` must say `r_available: true` |

---

## 3. Analyses and results

### 3.1 Flow

1. `GenericDialog` collects roles and options from the analysis's spec and submits a
   job (`POST /api/jobs`). Other pages call `/api/analyze` directly.
2. `analyzer.analyze()` looks up the registry entry, calls
   `run(df, dataset_id, **params)` and caches the result by
   `(test_id, dataset, version, params)`. Select Cases, Weight Cases, Split File and
   multiple imputation are dataset states (`engine/case_state.py`) that every
   analysis honours.
3. `guardrails.py` attaches cautions (VALIDATION.md §4).
4. The run is logged to DuckDB `run_history` (capped at 500), for replay, code and
   recipes.
5. `OutputPage` renders the blocks with `BlockRenderer`, and `StepByStepPanel`
   renders the steps.

**Concurrency.**
- Analyses read datasets and take `concurrency.DATA_RW` shared; data-preparation
  steps take it exclusively.
- Jobs run on a fixed worker pool (`job_queue.py`, `STATISTICS_JOB_WORKERS`, default
  `min(4, CPUs)`). When all workers are busy, a job is queued, never rejected.
- `POST /api/jobs/{id}/cancel`:
  - drops a queued job;
  - kills the R process of a running R-backed job (no retry, no fallback);
  - stops a Python job at its next `cancellation.checked()` point.
- A data-preparation step is never interrupted once started.
- R calls have a 30-minute safety timeout (`STATISTICS_R_TIMEOUT`).

### 3.2 Result contract

The contract is defined in `engine/results.py`. Its schema is
`shared/result.schema.json`, and its TypeScript types are generated into
`frontend/src/lib/result-contract.ts` (`npm run schema:types`).

```python
table(title, columns, rows, footnote=...)
figure(title, plotly_figure)
text/info/success/warning/error(content)
step(num, title, formula=None, subresult=None, table=None)
result(test_id, title, blocks, dataset_id=..., citations=..., steps=...)
```

- **Table cells are raw values**: numbers, p-values, `[low, high]` intervals or text.
  - The kind and format come from the column (`"type": "float" | "int" | "pvalue" |
    "ci"`, `"format": ".3f"`), or from the sparse `cells` map in mixed columns.
  - Builders write display text with `format_p_value()`, `num()` and `ci()`. These
    return strings that remember their number, so `table()` stores the number.
  - Text is produced at render time in the user's **number style** (APA 7, AMA,
    NEJM, exact) by `frontend/src/lib/tableUtils.ts` and its Python twin
    `results.format_cell()`. `shared/format_vectors.json` pins both to the same
    output.
  - "Copy as shown" copies the styled text; CSV keeps full precision.
- **`formula` is raw LaTeX** (no `$`). Catalog prose and callouts must delimit their
  math explicitly.
- **Every result carries `provenance`**: engine, packages, versions, seed and any
  fallback reason (`engine/provenance.py`), plus `case_settings` (the dataset's Select
  Cases, Weight Cases, Split File and imputation settings when it ran) and, for the
  `mr_*` analyses, `mr_resolved` (the sets' definitions).

### 3.3 Step-by-step and summary input

Steps are written by the **same engine function** that makes the tables, so the
derivation cannot drift from the reported numbers. `tests_auto/test_steps_source.py`
enforces this with an AST check. 48 analyses can also run from summary statistics:
`shared/summary_tests.json` lists them, and `engine/summary_input.py` builds a dataset
whose moments or counts match the inputs and runs the ordinary analysis. Summary
results have `dataset_id: null`.

### 3.4 Model builder

The Linear, Generalized Linear, Mixed, Generalized Mixed, Survival and GEE dialogs
share one specification (`engine/r_scripts/model_spec.R`, `*_model.R`,
`*_model_methods.py`). The narrow dialogs (one-way, two-way, ANCOVA, simple, multiple
and polynomial regression, logistic, Poisson, NB, Cox, GEE) open a builder preset
with the same numbers (`engine/model_aliases.py`). "Use the defaults of SPSS, SAS,
Stata or R" sets SS type, ties, df, estimation and coding together, and names the
conventions it cannot give (`engine/model_compat.py`). Multiple imputation is in
`model_mi.R`, `model_missing.py`, `dataset_mi.R` and `mi_pool.py`.

---

## 4. R integration

R runs as a **subprocess**, not through `rpy2`.
- **Workers.** Calls go to a pool of persistent workers (`r_scripts/worker.R`). Each
  worker loads the dispatcher once and then answers one JSON request per line, so a
  warm call costs milliseconds.
- **Between requests** a worker restores `options()`, closes graphics devices, and
  clears the RNG state and new globals.
- **Recycling.** Workers are recycled after 200 requests. One that dies mid-request
  is replaced, and the request is retried as a one-shot `Rscript dispatch.R`.
- **Settings.** The pool size is `STATISTICS_R_POOL_SIZE` (default `min(2, CPUs)`);
  `STATISTICS_R_POOL=0` turns the pool off.
- **User R scripts** run in their own one-shot process.

**Large data is sent as binary.** Columns of 2,000 rows or more
(`r_bridge.BINARY_MIN_ROWS`) are sent as little-endian doubles, or as 4-byte level
codes plus a level list, in a temporary file. `dispatch.R` rebuilds the same vectors
the JSON path would give. Large numeric results come back the same way.
`test_r_transfer.py` checks that binary and JSON give the same result: a 1M-row
t-test went from 72.6 s to 11.5 s.

| Piece | Location |
|---|---|
| Locate R, worker pool, envelope, health, reproducible scripts | `engine/r_bridge.py` |
| Worker loop; dispatcher, action registry and package allow-list | `engine/r_scripts/worker.R`, `dispatch.R` |
| Domain handlers | `engine/r_scripts/*.R` |
| Typed wrappers; the R-backed test adapter (`kind: "r"`) | `engine/r_modules/*.py`, `engine/r_runner.py` |
| Result builders and `MIGRATIONS` | `engine/*_methods.py` |
| Package manifest, CRAN snapshot, exact lock | `engine/r/manifest.json`, `engine/r/r-lock.json` |

- **118 analyses are R-backed** (`"kind": "r"`). Adding one takes a handler action,
  a wrapper, a registry entry and a finder mapping.
- **Meta-analysis** has its own page rather than a catalog entry.
- **R-only features without a fallback.** Meta-analysis, survival and prediction,
  and publication tables need R. Without it they return HTTP 503 and the UI degrades.
- **User-typed models** (Nonlinear Regression, `r_scripts/nonlinear.R`) are parsed in
  R and checked against an allow-list before anything is evaluated. Only the
  selected variables, the declared parameters, numbers, `pi` and the functions
  `stats::deriv()` differentiates may appear, so a model from a shared project
  cannot run code.

**Locked library.**
- `scripts/install_r_packages.R` installs packages from the dated CRAN snapshot in
  `engine/r/manifest.json` (`cran_snapshot`, 123 packages, about 477 library
  directories, served by Posit Package Manager).
- The exact result is `engine/r/r-lock.json`. A bundle build, and CI, fails unless
  the library matches the lock.
- To move to a newer snapshot, change the date and rebuild with `-WriteLock`
  (`--write-lock`), which also syncs the manifest (`scripts/sync_r_manifest.py`).
  Then rerun the tests and the dossier.
- On macOS, `gdtools` (Word and PowerPoint tables via `flextable`) links XQuartz's X11
  libraries.

---

## 5. Python → R standardization

**95 analyses** compute their statistics with R's reference implementations. They
keep their test id, dialog spec and result layout, so Analyze, the catalog, the
finder, step-by-step, scripts, pipelines and summary input are all unchanged. Each
one keeps its Python implementation as an **automatic fallback**: if R is missing or
the call fails, the Python runner is used.

The fallback is never silent. `provenance.engine` says which side ran, and
`provenance.fallback_reason` says why. A fallback after an R *error* also puts a
warning at the top of the result. `engine/r_migration.py` `apply_all()` swaps the
runners. Per-tier modules are discovered automatically, so a missing one is skipped.

| Tier | # | Analyses (R backend) |
|---|---|---|
| t-tests | 6 | independent, Welch, one-sample, paired (`t.test`); F test for variances; one-sample z |
| ANOVA | 5 | one-way (`aov` + `TukeyHSD`), Welch (`onewaytests`), two-way and ANCOVA (`car::Anova`), repeated measures |
| Nonparametric | 11 | Mann–Whitney, Wilcoxon paired and one-sample, Kruskal–Wallis, Friedman, two-sample KS, sign tests, Mood's median, Brunner–Munzel (`lawstat`), Mann–Kendall (`trend`) |
| Categorical | 13 | χ² GOF, 2×2 and independence, McNemar, Fisher, CMH, one- and two-sample proportion, G-test, Cochran's Q, Stuart–Maxwell (`DescTools`), Barnard, Boschloo (`exact2x2`) |
| Correlation | 7 | Pearson, Spearman, Kendall τ-b, point-biserial (`cor.test`), partial (`ppcor`), semipartial, distance (`energy`) |
| Linear regression | 6 | simple, multiple, polynomial (`lm`), canonical correlation (`cancor`), Hosmer–Lemeshow, calibration (`glm`) |
| GLM | 5 | logistic, multinomial (`nnet`), ordinal (`MASS::polr`), Poisson, negative binomial (`MASS::glm.nb`) |
| Extended regression | 6 | penalized (`glmnet`), robust (`MASS::rlm`), quantile (`quantreg`), Tobit (`AER`), beta (`betareg`), zero-inflated (`pscl`) |
| Normality and homogeneity | 11 | Shapiro–Wilk, KS, Anderson–Darling (`nortest`), Jarque–Bera, D'Agostino, Mardia, Levene and Brown–Forsythe (`car`), Bartlett, Fligner–Killeen, Cochran's C |
| Independence and collinearity | 13 | Durbin–Watson, Breusch–Godfrey, RESET, rainbow (`lmtest`), Ljung–Box, von Neumann, Chow (`strucchange`), KPSS, ADF (`tseries`), Pettitt, VIF, tolerance, condition index |
| Outliers and influence | 12 | Grubbs, Rosner, χ² variance, Mahalanobis, IQR, MCD (`robustbase`), Cook's distance, DFFITS, leverage, DFBETAS, Bartlett sphericity, Mauchly (`stats::mauchly.test`) |

**Known differences between R and Python**, documented in each tier's tests:
- Spearman and Kendall p: R is exact, scipy approximate; they agree to about 1e-2.
- Wilcoxon asymptotic p: differs by about 5% (tie-corrected variance).
- Fisher: reports the sample OR with a Woolf CI.
- `glm.nb`: SEs are conditioned on θ (about 2% from statsmodels).
- MCD: `covMcd` rather than sklearn.

The permutation framework stays in Python (it is a framework, not one test), and so
do quality and DOE, by design.

---

## 6. Data

### 6.1 Store, import and export

`DatasetManager` (`engine/datasets.py`) keeps datasets in DuckDB. It handles import,
CRUD, transforms, export, checkpoints and the preparation log.

- **Import:** SPSS (`sav`, `zsav`, `por`, with user-missing definitions kept),
  Stata, SAS (`sas7bdat`, `xpt`), R (`rds`), Parquet, ODS, Excel (sheet and range)
  and text (delimiter, decimal mark, thousands separator, encoding, missing codes).
- **Export:** `sav` (labels, measurement levels, user-missing), `dta`, `xpt`
  (8-character names, 40-character labels), `xlsx`, Parquet and CSV.
- **Variables** carry a label, value labels, user-missing codes and ranges, a storage
  type, and one of eight **variable types** used across the app: Nominal, Ordinal,
  Binary, Discrete, Continuous, Date, Text and ID (`kind` in the engine). The type
  drives the measurement level, the Test Finder's type prefill and the dialogs'
  default roles.
- **Positions:**
  - DuckDB keeps gaps in `rowid` after a delete. Before any positional edit, the
    engine compacts a table whose rowids have gaps (`_compact_rows`), so row *n*
    of the grid is always row *n* of the table.
  - `insert_rows` can insert at a position.

### 6.2 The Data page

**Dataset picker.** It has two tabs: **Example datasets**, the bundled ones (§11),
and **Your data**, imported or typed in. Tables made on the Data Tables page do not
appear here. **Open in Data** on that page makes one the active dataset.

**Launch prompt.** At every start-up it asks how to begin. There are three choices:
a built-in dataset, an import, or typing data in after naming the variables and
their types. A dataset typed in by hand behaves like an imported one everywhere.

**Data View** (read-only).
- Paging: 1,000 to 50,000 rows a page.
- Search across every column.
- Show or hide columns, with headers taken from variable labels.
- Copy, Export CSV, and a **Summary** of every column computed with DuckDB
  `SUMMARIZE`.
- **Check data** runs the readiness scan.
- Page size, hidden columns, grouping and sort are remembered per dataset.

**Spreadsheet** (editable, Univer).
- **Saving.**
  - Cell edits save automatically.
  - The engine coerces each value to its column's type. A value that does not fit is
    refused, and its cell is tinted and listed below the grid.
- **Structure.**
  - Inserting, deleting and moving rows or columns anywhere in the grid reaches the
    dataset at the same position. The grid tracks Univer's row and column mutations
    (`frontend/src/lib/sheetStructure.ts`) and sends positional operations.
  - Pending cell edits move with their rows.
  - The first row holds the variable names and cannot be removed or moved.
- **Large datasets.**
  - Rows load a window at a time, and **Load more** appends the next window.
  - Structural edits work while only part is loaded.
  - Typing below the loaded rows is refused with a message, so unseen rows are never
    overwritten.
- **Shortcuts and history.** **Ctrl+S** saves pending changes now. Undo and redo
  (**Ctrl+Z**, **Ctrl+Y**) cover cell batches and structural changes.
- **Switching datasets** saves the last changes to the dataset they were made in.
- **Formulas** are evaluated by the grid, and their result value is saved. Use
  **Compute New Variable** for a derived column that can be reproduced.
- **Look.** Two looks, *Mishkah Dark* and *Cool Light*, switched with an icon. The
  light look is Univer's own styling, except for the column header.

**Variable View** edits each variable's label, type, storage type, value labels and
user-missing rules, and adds or removes variables. User-missing codes are masked for
analyses but stay visible in the grid and in exports.

**Multiple-response sets** (`engine/mr_sets.py`, `MrSetsModal.svelte`). The
**Multiple-response sets…** button in Variable View opens the editor.
- **Storage.** A set is `{name, label, type: "dichotomy"|"category", variables,
  counted_value}`. The list is JSON in `dataset_state` under the key `mr_sets`.
  `GET` and `PUT /api/datasets/{id}/mr_sets` read and replace it.
- **A set must stay valid.** At least two variables. A rename updates the set. A
  delete drops the variable, and drops the set when fewer than two are left.
  `load` returns only what fits the current columns and never rewrites storage, so an
  undo that brings a column back brings the set back. Undo, redo and checkpoints keep
  the sets with each snapshot (`mr_sets.snapshot`, `restore`).
- **Counted value.** A dichotomy set counts a variable as chosen when
  `mr_sets.chosen(series, counted_value)` says so. It compares each column by its own
  type and never rewrites the stored value when a column type changes.
- **Copies.** Cloned datasets, `.mishkah` projects and `.sav` imports carry the sets.
  `from_sav` reads the SPSS `$` sets, including the counted value from the file's
  dictionary record. An extended set, or a set it cannot read safely, is skipped with
  a note. Notes come back as `import_notes` in the import response.

### 6.3 Data preparation (29 steps)

These are `kind: "prep"` registry entries, so they share the dialog, job, result and
scripting paths. Each run is logged, and **Undo last** rolls back (5 checkpoints).
`prep_filter` has a dry-run preview.

| Group | Steps |
|---|---|
| Clean and filter | `prep_filter` (condition builder or SQL `WHERE`), `prep_select_vars`, `prep_drop_vars`, `prep_rename`, `prep_type_convert` (reports failed casts) |
| Transform | `prep_compute` (41-function library), `prep_recode`, `prep_bin`, `prep_standardize`, `prep_scale_range`, `prep_math_transform`, `prep_rank`, `prep_dummy_code`, `prep_aggregate` |
| Missing data | `prep_drop_missing`, `prep_fill_missing` (mean, median, mode, constant, LOCF), `prep_missing_indicator`, `prep_define_missing` (codes and ranges), `prep_multiple_imputation` (stacked imputed dataset) |
| Restructure | `prep_sort`, `prep_merge` (append or join, with key diagnostics and a many-to-many warning), `prep_pivot_wider`, `prep_pivot_longer` (also several variable groups) |
| Sampling | `prep_draw_sample` (simple, stratified, systematic and cluster samples into a new dataset) |
| Case settings | `prep_select_cases`, `prep_split_file`, `prep_weight` |
| Data quality | `prep_validate_data` (duplicates, ranges, allowed values, required fields), `prep_cdisc_check` (SDTM/ADaM recognition, required variables, XPT v5 limits, ISO 8601 dates) |

**Long ↔ wide** uses tidyr (`r_scripts/reshape.R`).
- **Wider** unstacks the key column: one column per value, aligned by position within
  its group, never aggregated.
- **Longer** stacks the chosen columns into value and name columns.
- The output can replace the dataset, become a new dataset, or be pasted to the right.

**Variables to cases with several groups.** `prep_pivot_longer` takes `groups`, a list
of `{name, columns}`, from the `variable_groups` dialog input. It then runs pure
pandas (`engine/reshape_groups.py`), not tidyr. With no groups it runs the tidyr path
above, and its results are unchanged.
- Each group becomes one new column, and an index column (`index_name`, default
  `index`) numbers the columns in the order they were listed. The other columns repeat.
- `validate_groups` refuses an empty or repeated name, a column in two groups, a
  column that is not in the dataset, groups of unequal size, and a new name that
  clashes with a kept column. The message names the group.
- A group that mixes number and text stacks as text, with a note. A date mixed with
  another type is an error. A failed replace leaves the dataset as it was
  (`DatasetManager.replace_dataframe` builds the new table first).
- Labels, measure and user-missing codes of the kept columns carry over. A group
  column takes the labels its columns share, and a note says when they differ.

**Draw a Sample.** `engine/sampling.py` holds `draw_sample`, a pure function.
`prep_draw_sample` writes the sample to a **new** dataset and never changes the source.
- **Methods.** Simple random, stratified (proportional, equal or fixed allocation),
  systematic and cluster. Simple and stratified can draw with replacement.
- **Design columns.** `sample_prob`, `sample_weight` (its inverse), `sample_population`
  (frame, stratum or number of clusters, for the finite population correction),
  `sample_stratum` and `sample_cluster`. They are the inputs of Complex Samples. An
  input that already has one of these names is an error.
- **Seed.** An empty seed draws one. The step returns it (`_seed`, `_logged_params`),
  so provenance and the run history record the seed that was really used and a replay
  draws the same rows.
- **Errors.** Cases with a missing stratum or cluster are left out and counted in the
  result. A stratum smaller than its requested n is an error that names the stratum.

**Survey sample size.** It is a type of the Power & Sample Size calculator
(`survey`, `calculators/power.py`, with `survey_n` and `allocate` in `power_core.py`).
It solves only for the sample size ("A Priori") and has no power. Without strata and
extras it gives the same n as the Precision calculator. Design effect, population
size (finite population correction), response rate and proportional or Neyman
allocation are inputs. n is never more than N, and a stratum the allocation gives
no cases is named in a warning.

### 6.4 Explore and describe (16)

These are read-only and follow split-file groups. All but the two `mr_*` analyses honour
case weights (those count unweighted cases and say so):
- `explore_summary` and `explore_summary_by_group`;
- `explore_frequencies` and `explore_numeric_bins`;
- `explore_histogram`, `explore_boxplot`, `explore_violin` and `explore_qq`;
- `explore_scatter` and `explore_corr_matrix`;
- `explore_crosstab`, `explore_missing` and `explore_variable_overview` (a data
  dictionary);
- `custom_tables`;
- `mr_frequencies` and `mr_crosstabs`, the two multiple-response analyses.

**Multiple-response analyses** (`mr_sets.frequencies`, `crosstab`, `mr_frequencies`,
`mr_crosstabs`). The `mr_set` dialog input lists the dataset's sets; a set is resolved
to its definition before the result-cache key is made, so an edited set never gets an
old result.
- They are **unweighted**: the registry flag `unweighted` makes `case_state` ignore
  Weight Cases and add a warning. Select Cases and Split File still apply.
- There is no significance test. A case can be in several cells.
- A code list is limited to `MAX_BY_VALUES` = 100 different codes in one dimension.
- Run history keeps the definition used (`provenance.mr_resolved`) and the case
  settings (`provenance.case_settings`), so `GET /api/runs/{id}/code` rebuilds the
  analysis even if the set or the settings were changed later. For an older record
  the code uses today's and says so.
- Checked against R `survey` (`tests_auto/test_mr_sets.py`); tier "cross-checked".

### 6.5 Data Tables

The page offers Prism-style typed tables (`TablesPage.svelte`).
- **Layouts.** Eight layouts: column, XY, grouped, contingency, survival, parts of
  whole, multiple variables and nested.
- **Storage.** Named tables live in the engine (`typed_tables`) and in `.mishkah`
  projects.
- **Analyses.**
  - Live recomputation, or **Analyze now**.
  - A table proposes analyses, and the user picks which run. The nested layout also
    proposes a nested one-way ANOVA (`r_mixed_model`, outer factor fixed, the
    outer / inner combination random) when there are two or more outer levels and one
    of them has two or more inner levels.
  - **Add analysis** keeps any catalog analysis on the table (`extraAnalyses` in the
    stored table; `TableAnalysisModal.svelte`, and the generic dialog in its
    `onParams` mode, which only hands over the options). It saves and reruns like a
    suggested card. Steps that write data (`kind: "prep"`, and the `save_*` options of
    the model analyses) are not offered. A column or group that is gone is reported
    on the card with **Edit** and **Remove**. **Open in Analyze** keeps the old
    behaviour: it opens Analyze on the table's dataset.
  - Stale results cannot overwrite newer ones.
- **Entry.**
  - Grouped tables have 1–10 replicate subcolumns, with mean, SD, SEM and n.
  - Each column has its own display format.
  - Pasting from Excel, Google Sheets or Prism works, including decimal commas.
  - Keyboard range work: fill down and right, undo and redo.
  - Dragging the fill handle continues a series (`frontend/src/lib/seriesFill.ts`,
    `extendSeries`): numbers with a constant step, ISO dates and text ending in a
    number. Anything else copies cyclically, and a step is never guessed. **Ctrl**
    swaps copy and series.
  - Cells are validated as the engine would validate them.
- **Actions.** **Open in Data**, **Graph Builder** (with the table's dataset
  preselected), copy, CSV export and **Add tables to report**.

---

## 7. Output, projects and reports

- **Output log.**
  - The Output page's runs are mirrored to the engine's `output_log` table
    (`frontend/src/lib/outputSync.ts` → `/api/output`).
  - Saved entries load at start-up, and each change is sent as it happens.
  - Entries hold the full result, so they render without re-running.
- **Projects.** `.mishkah` files (`engine/project.py`) are zip archives holding:
  - `manifest.json` (format, app version, git SHA, Python packages, R library);
  - `datasets/<id>.parquet` and `.json` (variables, labels, user-missing codes, prep
    log);
  - `output.json`, the typed tables and the report.

  Opening a project re-registers each dataset (under its own id when free) and remaps
  the Output entries. A built-in dataset is saved by id with its variables; its
  data go in too once they differ from the shipped data (`builtin_is_original`). On
  opening, the saved state goes onto the app's copy only while that copy is still as
  shipped; otherwise it opens under the next free name. **Verify** re-runs every result and lists any number that
  changed (`project.verify_project`). Projects autosave.

  Only datasets that Output, a table or a report uses go in. `GET
  /api/project/contents` lists the user's other datasets (`unused`); the Output page
  asks which to add and passes them as `include` to `/api/project/export`. Autosave
  never adds them.
- **Audit trail.** `engine/audit_trail.py` is append-only and hash-chained, with
  signatures (authored, reviewed, approved). `engine/qualification.py` produces the
  IQ/OQ reports.
- **Report builder** (Publication Tables page, `frontend/src/lib/report/`).
  - One document model (`model.ts`) that every exporter renders from, saved in the
    project.
  - Text and heading blocks, ordering, and table and figure numbering with captions.
  - Export to Word and PowerPoint (native tables, footnotes, figures), HTML, Markdown,
    LaTeX (booktabs) and PDF.
  - Journal tables (Table 1, regression tables) come from gtsummary in R, with the
    dataset's labels.
  - **Add to report** is one shared button wherever something can be added. Output
    results, Tabulation and Data Tables add tables. The power calculator adds the
    sample-size paragraph and its table. Study, trial and DOE designs add their
    tables. The Test Catalog adds a methods paragraph, assumptions and citations. The
    publication figure dialog adds a figure.
- **Code.** *Copy code* on every result gives runnable R or Python. For the model
  builder it is readable R generated from the fitted model. Select Cases, weights,
  split files and imputation are named in the code.

---

## 8. Graphs

- **Graph Builder** (`GraphBuilderPage.svelte`, `engine/graph_builder.py`).
  - 87 chart types, chosen in a picker that shows a drawing of each.
  - The options are grouped in tinted boxes, always expanded.
  - The builder keeps its chart when you leave the page.
  - Drag-and-drop roles, with a keyboard alternative.
  - Linked brushing: a box or lasso selection highlights the rows in every linked
    point chart, and the Data page turns it into Select Cases.
  - Exports go through the publication figure dialog (SVG, journal themes, print
    size).
- **Graph Explorer** (`engine/graphs.py`) holds 76 teaching graphs.

---

## 9. Scripting and automation

User code never runs in the FastAPI process.
- **Script runner.** `script_runner.py` starts a child in its own process group, with
  a timeout and cancellation (it kills the tree). It returns a JSON envelope
  (`blocks`, `steps`, `stdout`, `saved_datasets`, `session`).
- **Python SDK** (`statsdesk`): `data`, `datasets`, `table`, `figure`, callouts,
  `step`, `show`, `analyze()` (any registered analysis), `sql()` (DuckDB), `r_call()`,
  `save_dataset()` and `session()`. `analyze()` on the active `data` runs through
  `case_state.run` with the dataset's settings; the runner passes them, with Select
  Cases' row mask, as `case_settings` (also given to R scripts).
- **R SDK** (`sd_*`): `data`, `datasets`, `case_settings`, `sd_table`, `sd_figure` (ggplot),
  `sd_plot` (base graphics), `sd_show` and `sd_save`.
- **Examples.** A searchable gallery of Python and R examples
  (`engine/script_examples.py`, `engine/pipeline_examples.py`).
- **Headless runs.** Recipes, batches and the headless CLI:
  `python main.py --run-script|--run-recipe|--run-batch` with `--dataset`,
  `--language`, `--timeout`, `--stop-on-error` and `--out` (HTML or JSON; exit code 0
  or 1).
- **Pipelines** (`engine/pipelines.py`) are ordered prep, analysis and script steps
  over one working dataset. Destructive steps run on a clone.
- **Scheduler** (`engine/scheduler.py`). It ticks every 30 s and runs pipelines or
  recipes. Scripts and pipelines share one semaphore (`concurrency.SLOTS`).
- **Modules** (`engine/module_sdk.py`).
  - A declarative manifest, an R or Python entry point and the result contract.
  - Modules install from a zip; there is a weighted-kappa example module.
  - Module analyses are kept out of the built-in counts.

---

## 10. Installers, updates and releases

### 10.1 What an installer contains

An installer must run on a machine with no Python or R. It ships three resource
folders next to the app:

| Resource | Contents | Staged by |
|---|---|---|
| `r/<platform>` | bundled R and the locked library | `scripts/build_r_bundle.ps1` / `.sh` |
| `python/<platform>` | relocatable CPython ([python-build-standalone](https://github.com/astral-sh/python-build-standalone/releases)) with `engine/requirements.txt` | `scripts/build_engine_bundle.ps1` / `.sh` |
| `engine` | engine sources and data (no `.venv`, tests, caches or DuckDB files) | the same |

A full interpreter is shipped, rather than a frozen executable, because the script
runner starts user code with `sys.executable`. At launch the shell
(`lib.rs::engine_layout`) looks for the engine in this order:
`STATISTICS_ENGINE_DIR` / `STATISTICS_PYTHON`, then the packaged resources, then
`engine/.venv`. It also sets `STATISTICS_R_HOME` from the packaged R.

### 10.2 Building locally

```powershell
./scripts/build_r_bundle.ps1 -RHome "C:\Program Files\R\R-4.6.1"     # once per platform
./scripts/build_engine_bundle.ps1 -PythonUrl <...-x86_64-pc-windows-msvc-install_only.tar.gz> -PythonSha256 <sha256>
```

The second script stages Python and the engine, then runs `tauri build` with the
release overlay (`desktop/src-tauri/tauri.bundle.conf.json`, plus a generated
`tauri.r-resources.conf.json`). On macOS or Ubuntu, install the locked R version
(`engine/r/r-lock.json`), plus XQuartz on macOS, and use the `.sh` scripts.

- **R is made relocatable** (`scripts/relocate_r.sh`). On macOS, libraries are pointed
  at `@rpath` and re-signed ad hoc. The build fails if any path to the original R is
  left.
- **The `.deb` declares the system libraries** that the bundled R and Python load
  (`scripts/linux_deb_depends.sh`). R binaries come from Posit for Ubuntu 24.04, so
  the `.deb` targets 24.04.
- **Without the signing key**, a build works but makes no updater files.

### 10.3 Continuous integration

- **`ci.yml`** runs the engine and frontend suites on Windows, macOS and Linux with
  the locked R and Python, and uploads the dossier.
- **`installers.yml`** runs on a `v*` tag, by hand, and on pull requests that change
  the installer build.
  - It builds the Windows `.exe` (NSIS) and `.msi`, a `.dmg` and an updater
    `.app.tar.gz` for macOS on Apple silicon and Intel, and an Ubuntu `.deb`.
  - It checks that the bundled R starts with every locked package, with the runner's
    own R hidden.
  - It uploads each installer with its SHA-256.
  - On a tag it also creates a draft release, marked pre-release when the version
    has a suffix such as `-rc.1`, and the Linux job checks the signing key against
    the shipped public key.
  - Third-party actions are pinned to commits, because this job holds the signing
    key.
- **`update-manifest.yml`** runs when a release is published (§10.4).

### 10.4 Releasing

1. **Bump the versions.**
   - Set the same version in `desktop/src-tauri/tauri.conf.json`,
     `desktop/src-tauri/Cargo.toml`, `desktop/package.json`, `frontend/package.json`
     and `engine/provenance.py` (`APP_VERSION`). A test fails until they match.
   - Set `bundle.windows.wix.version` to `msi_version(version)` from
     `scripts/release_versions.py`. Windows upgrades an MSI only to a higher version,
     and the MSI format has no pre-release suffix, so the third field encodes it:
     betas 0–49, release candidates 50–99, finals 100 + patch. For example,
     `0.9.0-beta.3` → `0.9.3`, `1.0.0-rc.1` → `1.0.51`, `1.0.0` → `1.0.100`,
     `1.0.1` → `1.0.101`.
   - `CITATION.cff` changes at release time.
2. **Merge to `main`, then push the tag** `vX` (for example `v1.0.0-rc.1`). The
   publish workflow runs from the default branch. A tag run stops if the updater
   public key is still the placeholder.
   - **A test build for one platform** (a release candidate tried on Windows only,
     say): push the tag, cancel the four-platform run it starts, then run
     `gh workflow run installers.yml --ref vX -f platform=win-x64`. The run builds
     that installer and drafts the release with it. Do not publish such a draft
     as a final release: the other platforms' users would get no update.
3. **Check the draft release.** It needs every installer, its `.sig` and
   `SHA256SUMS.txt`.
4. **Publish it.** `update-manifest.yml` builds `latest.json` from the signatures
   (`scripts/make_latest_json.py`) and uploads it to the fixed release tagged
   `updater`; do not delete that release.
   - It writes nothing if the published manifest already names a newer version, so
     publishing an older release cannot send users back.
   - Runs never overlap.

### 10.5 In-app updates

The app checks
`https://github.com/Muhammad-Nabeel-Sh/MishkahStats/releases/download/updater/latest.json`
about 5 seconds after start-up. The check can be turned off on the About screen,
which opens from the logo and shows the version, revision, R and Python versions,
licence and links.

- **When an update exists,** a notice offers **Update** or **Later**, and the logo
  carries a dot.
- **Installing.**
  - NSIS, macOS and `.deb` installs download with a progress bar, then restart to
    update.
  - `.msi` installs show a link to the release page instead.
- **Signatures** (`frontend/src/lib/updates.ts`, Tauri updater plugin ≥ 2.14,
  `@tauri-apps/cli` ≥ 2.13).
  - Every update is signed with the project's minisign key.
  - `requireSignedVersion` is on: the signature must name the same version that
    `latest.json` announces. This stops a tampered manifest from pairing a new
    version number with an older, genuinely signed release.
  - A package that fails its signature check is reported as "could not be verified"
    and discarded; a network failure is reported as an interrupted download.

**The signing key.**
- It is a minisign key made with `npx tauri signer generate`.
- The private key stays on the maintainer's machine (`$HOME\.mishkah-updater.key`)
  and in the secrets `TAURI_SIGNING_PRIVATE_KEY` and
  `TAURI_SIGNING_PRIVATE_KEY_PASSWORD` of the GitHub environment `release`, which only
  `v*` tags may use (the installer job enters it on tag runs). Only the public key is
  in the repository (`plugins.updater.pubkey`).
- Never commit the private key, and back it up.
- **If it is lost, installed apps can never accept another update.**

### 10.6 Platform notes

- **Unsigned apps.** The app is not code-signed yet. Windows SmartScreen warns, and
  macOS users open it once with right-click → Open. Setting `APPLE_CERTIFICATE`,
  `APPLE_SIGNING_IDENTITY` and Tauri's notarization variables enables signing.
- **XQuartz.** macOS users need it for Word and PowerPoint table export.

---

## 11. Bundled datasets

`engine/data/datasets/` holds the example datasets, one or more per analysis domain.
`engine/data/datasets.json` describes each with its provenance, licence and
`recommended_for`. They register at start-up and appear under **Example datasets**,
and analysis pages have a **Load example** button. `python scripts/fetch_datasets.py`
regenerates them and `LICENSES.md`; it needs the bundled R and network access.

---

## 12. Where things are

| Topic | Location |
|---|---|
| Registry, analyze, grouping | `engine/analyzer.py`, `engine/catalog.py`, `engine/finder.py`, `engine/finder_knowledge.py` |
| Catalog content | `engine/registry_details*.py`, `engine/*_details.py` |
| Security | `engine/security.py`, `engine/sql_guard.py` |
| Provenance and fallback | `engine/provenance.py`, `engine/r_migration.py` |
| Validation | `engine/validation/`, `engine/validation_tiers.py`, `scripts/generate_validation_dossier.py` |
| Generated sections of these docs | `engine/doc_sections.py` |
| Release defaults lock | `engine/release_lock.py`, `engine/release_defaults.json` |
| Case settings | `engine/case_state.py` |
| Projects, audit, IQ/OQ | `engine/project.py`, `engine/audit_trail.py`, `engine/qualification.py` |
| CDISC and data checks | `engine/cdisc.py`, `engine/tests/preparation.py` |
| Power, trial design, DOE | `engine/calculators/power*.py`, `trial_design.py`, `doe*.py`, `taguchi.py` |
| Quality and SPC | `engine/tests/quality.py`, `engine/tests/spc_ts_extra.py`, `engine/tests/doe_extra.py` |
| Spreadsheet structure tracking | `frontend/src/lib/sheetStructure.ts`, `SpreadsheetView.svelte` |
| Updates | `frontend/src/lib/updates.ts`, `scripts/make_latest_json.py`, `scripts/release_versions.py` |
| Accessibility | `frontend/src/app.css`, `frontend/src/lib/contrast.test.ts` |
