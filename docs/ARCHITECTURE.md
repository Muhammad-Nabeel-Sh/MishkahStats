# Architecture

**Status:** current · last updated 2026-10-19

How the desktop app is put together: the shell, the engine, the result
contract, the R bridge, and the automation layer. Run/build instructions live in
[RUNNING.md](RUNNING.md); the R test inventory lives in
[R_MIGRATION.md](R_MIGRATION.md).

## 1. System overview

```
Tauri 2 shell (Rust)
 ├─ spawns the Python engine on a random port (engine/.venv/Scripts/python.exe)
 ├─ loads the Svelte 5 frontend (Vite dev server, or bundled dist/)
 └─ injects ENGINE_PORT into the webview

Frontend (Svelte 5 + TypeScript)
 └─ HTTP/JSON → FastAPI engine on localhost

Engine (Python 3.14, FastAPI, uvicorn)
 ├─ TEST_REGISTRY (347 analyses, 28 data-preparation steps) → analyze()
 ├─ DuckDB dataset store (~/.mishkah-stats/datasets.duckdb)
 ├─ R bridge: pool of persistent Rscript workers (JSON lines)
 └─ script / pipeline / scheduler runners (isolated child processes)
```

Engine functions are **pure** (data in → result blocks out); there is no session
state. The frontend performs **no statistical computation** — it renders the
engine's typed blocks and LaTeX.

## 2. Analysis flow

1. `GenericDialog` collects roles + options from the test's spec and submits a
   job (`POST /api/jobs`); other pages call `/api/analyze` synchronously.
2. `analyzer.analyze()` looks up the registry entry, calls its `run(df, dataset_id,
   **params)`, and caches by `(test_id, dataset, version, params)`.

**Concurrency and cancellation.** Analyses run concurrently: they only read
datasets and take `concurrency.DATA_RW` shared (`DatasetManager` serializes the
DuckDB calls themselves); data-preparation steps take it exclusively, so no
analysis sees a half-applied change. Jobs run on `job_queue.py`, a fixed pool of
workers (`STATISTICS_JOB_WORKERS`, default `min(4, CPUs)`): when all are busy a
job is `queued`, never rejected. Each job carries a `cancellation.CancelToken`;
`POST /api/jobs/{id}/cancel` drops a queued job, kills the R process computing
for a running R-backed one (no retry, no Python fallback), and stops a Python
one at its next `cancellation.checked()` point in long loops (bootstraps,
permutations, simulations) or discards its result. A data-preparation step,
once started, is never interrupted; its job ends `done`. R calls keep a 30-minute
safety timeout (`STATISTICS_R_TIMEOUT`); cancelling is how long work is stopped.
3. `guardrails.py` inspects the data/fit and attaches `cautions` (with an optional
   one-click `action`).
4. The result is logged to the DuckDB `run_history` table (replay/code/recipe).
5. `OutputPage` renders blocks through `BlockRenderer` and, when `steps` is
   present, `StepByStepPanel`.

## 3. Result contract

`engine/results.py`; schema in `shared/result.schema.json`; generated types in
`frontend/src/lib/result-contract.ts` (`npm run schema:types`).

```python
table(title, columns, rows, footnote=...)
figure(title, plotly_figure)
text/info/success/warning/error(content)          # callout blocks
step(num, title, formula=None, subresult=None, table=None)
result(test_id, title, blocks, dataset_id=..., citations=..., steps=...)
```

- **Blocks** are typed: `text`, `table`, `figure`, `image`, callouts.
- **Table cells are raw values** (numbers, p-values, `[low, high]` intervals,
  text). Their kind and format come from the column (`"type": "float" | "int" |
  "pvalue" | "ci"`, `"format": ".3f"`) or, in mixed Metric/Value columns, from
  the table's sparse `cells` map (`"row,col" → {type, format}`). Builders keep
  writing display text with `format_p_value()`, `num(x, ".4f")` and
  `ci(lo, hi, ".2f")`: these return strings that remember their number
  (`Formatted`), so they read normally in sentences while `table()` stores the
  number. The text is produced at render/export time in the user's **number
  style** (APA 7, AMA, NEJM, exact; Output and Reporting pages) by
  `frontend/src/lib/tableUtils.ts`, whose Python twin is
  `results.format_cell()`; `shared/format_vectors.json` pins both to the same
  output. "Copy as shown" gives the styled text; CSV gives full precision.
- **`formula` is raw LaTeX** (no `$`); `StepByStepPanel` wraps it in `$$…$$`.
- **Catalog prose/callouts are not auto-wrapped.** Any math in a detail field or
  a result callout must be explicitly delimited (`$…$` or `$$…$$`).
- `steps` is optional, but every registry analysis passes it (enforced by
  `tests_auto/test_steps_source.py`, an AST check).

## 4. Step-by-step

Steps are authored by the **same engine function** that produces the tables, so
the derivation cannot drift from the reported numbers. The frontend only formats
(raw LaTeX → KaTeX, light tables). Coverage includes parametric/ANOVA,
non-parametrics, categorical, regression/GLM, agreement, survival, multivariate,
tabulation and diagnostics; prep/explore operations are out of scope.

**Summary-statistics input.** 48 tests can run from summary inputs via the
dialog's *Data / Summary statistics* tabs. `shared/summary_tests.json` is the
single source of truth; `engine/summary_input.py` synthesizes a dataset whose
moments/counts match the inputs and then calls the ordinary test function, so the
numbers, tables and steps are identical to a dataset run. Summary results carry
`dataset_id: null`.

## 5. R integration

R is a **subprocess**, not `rpy2`. Calls go to a pool of persistent workers
(`r_scripts/worker.R`): each loads the dispatcher once, then answers one JSON
request per line, so a warm call costs milliseconds instead of a fresh
`Rscript` start (~2 s). Between requests the worker restores `options()`,
closes graphics devices, clears the RNG state and removes new globals; workers
are recycled after 200 requests, and one that dies mid-request is replaced and
the request retried as a one-shot `Rscript dispatch.R`. Pool size defaults to
`min(2, CPUs)` (`STATISTICS_R_POOL_SIZE`); `STATISTICS_R_POOL=0` disables it.
User R scripts still run in their own one-shot process (cancelable, isolated).

**Large data goes as binary, not JSON.** Dataset columns of 2,000 rows or more
(`r_bridge.BINARY_MIN_ROWS`) are written to a temporary file as little-endian
doubles (numbers, NaN = missing) or 4-byte level codes plus the level list
(text and factors, -1 = missing); the JSON request carries only their offsets,
and `dispatch.R` (`.decode_binary_columns`) rebuilds the same vectors the JSON
path would give. Large numeric result vectors come back the same way
(`.pack_large_vectors` → `_unpack_result_vectors`). Both are invisible to
handlers and builders, and `tests_auto/test_r_transfer.py` checks that binary
and JSON give identical results (1M-row t-test: 72.6 s → 11.5 s).

| Piece | Location |
|---|---|
| Locate R, worker pool, parse envelope, health, reproducible scripts | `engine/r_bridge.py` |
| Persistent worker loop | `engine/r_scripts/worker.R` |
| Dispatcher + action registry + package allow-list | `engine/r_scripts/dispatch.R` |
| Domain handlers (`meta_analysis.R`, `survival.R`, `reshape.R`, …) | `engine/r_scripts/*.R` |
| Typed wrappers | `engine/r_modules/*.py` |
| R-backed test adapter (`kind: "r"`) | `engine/r_runner.py` |
| Tier result builders + `MIGRATIONS` | `engine/*_methods.py`, `engine/r_registry_extra.py` |
| Package manifest, snapshot date, exact lock / bundle build | `engine/r/manifest.json`, `engine/r/r-lock.json`, `scripts/install_r_packages.R`, `scripts/build_r_bundle.*` |

- The bundled runtime lives in `engine/r/<platform>/` (122 pinned packages,
  transitively ~477 library directories) and is found via `STATISTICS_R_HOME`
  (set by the Tauri launcher). No system R install is required.
- **116 analyses are R-backed** (`"kind": "r"`), covering survival/clinical
  prediction, mixed models/GEE, psychometrics/SEM/IRT, causal inference,
  reporting, Bayesian, meta-analytic extras, extended non-parametrics,
  association/trend/agreement/equivalence, and diagnostics.
- **95 further analyses are Python→R migrations**: same id, dialog spec and result
  contract; the registry `run` is swapped for an R-backed one wrapped in an
  automatic Python fallback. See [R_MIGRATION.md](R_MIGRATION.md).
- Meta-analysis is **not** a catalog test — it has its own **Meta-Analysis** page.

Adding an R-backed analysis: one handler file/action, one wrapper, one registry
entry, one `finder` mapping.

**User-typed models** (Nonlinear Regression, `r_scripts/nonlinear.R`) are
parsed in R and checked against an allow-list before anything is evaluated:
only the selected variables, the declared parameters, numbers, `pi` and the
arithmetic/elementary functions `stats::deriv()` differentiates may appear, so
a model from a shared project file cannot run code.

## 6. Data layer and preparation

- **DuckDB** is the store; `DatasetManager` (`engine/datasets.py`) handles import
  (CSV/Excel/SPSS/text), CRUD, transforms, Arrow/CSV export, checkpoints and the
  preparation log.
- **Data Preparation** (`engine/tests/preparation.py`) has 23 registry ops with
  preview + checkpoint/undo. `prep_pivot_wider` / `prep_pivot_longer` are
  implemented with **tidyr** (`r_scripts/reshape.R`): wider *unstacks* the key
  column (one column per group, aligned by within-group position), longer
  *stacks* columns into value/name columns grouped by name. Output can replace the
  dataset, create a new one, or paste columns to the right.
- `prep_split_file` / `prep_weight` store metadata consumed by Explore/report
  tests (weighted means/percentages, per-group output).

## 7. Output log and project files

- The Output page's `runs` store is mirrored to the engine's `output_log`
  table (`frontend/src/lib/outputSync.ts` → `/api/output`): saved entries
  load at start-up, then each add / edit / removal / reorder is sent as it
  happens. Entries hold the full result contract, so they render without
  re-running anything.
- **Project files** (`.mishkah`, `engine/project.py`) are zip archives:
  `manifest.json` (format version, app version, git SHA, Python packages, R
  library), `datasets/<id>.parquet` plus `datasets/<id>.json` (variables,
  value labels, user-missing codes, prep syntax log) and `output.json`.
  Bundled datasets are stored by id only. Opening a project registers each
  dataset under its own id when free (otherwise the next free name), remaps
  the Output entries and replaces the Output log.

## 8. Scripting and automation

User code never runs in the FastAPI process.

- `script_runner.py` spawns a child in its own process group, enforces a timeout,
  supports cancellation (kills the tree), and returns a JSON envelope
  (`blocks`, `steps`, `stdout`, `saved_datasets`, `session`).
- **Python SDK** (`statsdesk`): `data`, `datasets`, `table`, `figure` (plotly or
  matplotlib), callouts, `step`, `show`, `analyze()` (any registered test),
  `sql()` (DuckDB), `r_call()`, `save_dataset()`, `session()`.
- **R SDK** (`sd_*`): `data`, `datasets`, `sd_table`, `sd_figure` (ggplot → PNG),
  `sd_plot` (base → PNG), `sd_show`, `sd_save`.
- **166 examples** (84 Python + 82 R) in a searchable gallery.
- **Run history** (DuckDB, capped at 500 rows): replay, reproducible code export,
  recipe export.
- **Recipes / batch / headless CLI**: `python main.py --run-script|--run-recipe|--run-batch`
  with `--dataset`, `--language`, `--timeout`, `--stop-on-error`, `--out`
  (HTML or JSON; exit code 0/1).
- **Pipelines** (`engine/pipelines.py`): ordered prep/analysis/script steps over
  one working dataset; destructive prep runs on a clone; 12 preset pipelines.
- **Scheduler** (`engine/scheduler.py`): 30 s tick, pipelines or inline recipes,
  stores the last output. Scripts and pipelines share one semaphore
  (`concurrency.SLOTS`); analyses run on the job queue (section 2).

## 9. Verification

```sh
# Engine (R-backed tests run when the bundled runtime is present)
$env:STATISTICS_R_HOME="D:\Projects\StatisticsDesktop\engine\r\win-x64"
engine\.venv\Scripts\python.exe -m pytest engine\tests_auto -q

# Frontend
cd frontend && npx vitest run && npm run check && npm run build
```

Contract/schema tests (`test_result_contract.py`, `test_registry_specs.py`,
`test_steps_source.py`) guard the invariants above.

**Accuracy** is checked against external certified values, not against the
libraries the engine calls: `engine/validation/strd.py` runs the 58 NIST
Statistical Reference Datasets (`engine/validation/nist_strd/`) through the
registry analyses and scores each certified value by its log relative error;
`tests_auto/test_validation_strd.py` fails on any regression, and
`scripts/generate_validation_dossier.py` writes [VALIDATION.md](VALIDATION.md).
