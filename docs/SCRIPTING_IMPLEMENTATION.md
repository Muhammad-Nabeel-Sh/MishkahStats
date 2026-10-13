# Scripting & Automation — Implementation

> **Status (2026-10-13):** Phases 1–4 shipped — the **Python console** and the
> **R console** (isolated child processes), the `statsdesk` / `sd_*` SDKs, a
> searchable examples gallery (**166 scripts**, Python + R), the reproducibility
> layer (**run history + replay + code export + recipes**), **batch + headless
> CLI**, and a **visual pipeline builder + interval scheduler**.

This document is the implementation companion to
[`competitive_audit.md` §8](./competitive_audit.md) (the cost analysis). It
describes what was built, how it works, and how the R console lands next.

---

## 1. Why this was cheap

The app is already a Python application with a spawned Python engine, a bundled
R runtime, a typed result-block contract, and a subprocess R bridge. Scripting
reuses all of it:

| Need | Reused from |
|---|---|
| Python runtime | the engine venv (`sys.executable`) |
| R runtime + JSON bridge | `engine/r_bridge.py`, `engine/r_scripts/dispatch.R` |
| Output contract | `engine/results.py` block model → existing renderers |
| Dataset access | `DatasetManager` (DuckDB) + Parquet handoff |
| Bounding concurrency | the job-queue semaphore pattern |
| Reproducibility log | generalizes `dataset_ops` |

---

## 2. Architecture

```
ScriptPage.svelte ──POST /api/script/run|jobs──► routers/scripts.py
      (editor + output)                              │
                                                     ▼
                                            script_runner.py
                                     (temp Parquet, process group,
                                      timeout, cancel, run registry)
                                                     │
                              ┌──────────────────────┴───────────────────┐
                              ▼ (python)                                    ▼ (r)
                   .venv python                                             Rscript --vanilla
                   scripting/bootstrap.py + statsdesk SDK                   dispatch.R → run_script
                   exec(user source)                                        eval(user source) + R SDK
                              │                                                 │
                              └──────────► blocks / stdout / saved ◄───────────┘
                                                    │
                              blocks[] ──► BlockRenderer (OutputPage-style)
                              saved_datasets[] ──► DatasetManager.register_dataframe
                              run_history row ──► replay / code export
```

**Isolation is mandatory.** User code never runs in the FastAPI process. The
runner spawns a child in its own **process group**, enforces a timeout, supports
cancellation (kills the whole tree), and reads results from a **JSON envelope**
(Python: a result file; R: the dispatcher's stdout). A crash or infinite loop
cannot take down the engine.

---

## 3. The `statsdesk` SDK (Python)

`engine/scripting/statsdesk.py`. Its public names are injected into the script's
global namespace, so scripts need no imports. Convenience libs `np`, `pd`,
`plt`, `px`, `go` are injected too.

| Symbol | Purpose |
|---|---|
| `data` | active dataset as a `pandas.DataFrame` |
| `datasets["name"]` | any other loaded dataset |
| `dataset_name`, `params` | active dataset id + run options |
| `table(obj, title=…)` | table block from DataFrame/dict/list (per-column dtype preserved) |
| `figure(obj, title=…)` | plotly **or** matplotlib figure → figure block (matplotlib auto-converts; falls back to PNG) |
| `text/info/success/warning/error(s)` | callout blocks |
| `step(num, title, …)` | step-by-step derivation entry |
| `show(obj)` | notebook-style repr (DataFrame-aware) |
| `analyze(test_id, data=None, **params)` | run **any** of the app's registered analyses and append their blocks |
| `sql(query)` | DuckDB query over loaded datasets (`data` is the active one) |
| `r_call(action, params)` | call any registered R action |
| `save_dataset(name, df)` | hand a new dataset back to the app |
| `session()` | language + package versions (provenance) |

Auto-capture: any matplotlib figure left open when the script ends is emitted
automatically.

`analyze()` is the force multiplier — because the child can import the engine, a
script can compose all 245 registered analyses (and R-backed tests) without
re-implementing statistics.

### The R SDK (`sd_*`)

`engine/r_scripts/scripting.R` registers a `run_script` action that evaluates
user R source with a small SDK. The dataset arrives as an R `data.frame`; the
bundle ships `ggplot2`, `dplyr`, `broom`, `tidyr`, `scales`, and `patchwork`.

| Symbol | Purpose |
|---|---|
| `data` | active dataset as an R `data.frame` |
| `datasets[["name"]]` | other loaded datasets |
| `dataset_name`, `params` | active dataset id + run options |
| `sd_text/sd_info/sd_success/sd_warning/sd_error(x)` | callout blocks |
| `sd_table(df, title=…)` | table block from a data.frame / matrix / list |
| `sd_figure(ggplot, title=…)` | ggplot → PNG `image` block |
| `sd_plot({ … }, title=…)` | base graphics → PNG `image` block |
| `sd_show(x)` | print an object as a text block |
| `sd_save(name, df)` | hand an R `data.frame` back to the app (CSV handoff) |

R figures are rendered to PNG because the bundle ships `ggplot2` but not the R
`plotly` package. `print()`/`cat()` output is captured into the Console pane.

---

## 4. HTTP API

| Method | Route | Purpose |
|---|---|---|
| POST | `/api/script/run` | synchronous run → envelope |
| POST | `/api/script/jobs` | background run → `run_id` (shares a 2-slot semaphore) |
| GET | `/api/script/jobs/{id}` | poll status + envelope |
| POST | `/api/script/jobs/{id}/cancel` | kill the process tree |
| GET | `/api/script/sdk` | SDK symbols + docstrings |
| GET | `/api/script/examples` | bundled example scripts |
| GET | `/api/script/session` | Python (+ R) versions/packages |
| POST | `/api/script/export` | standalone `.py` with a preamble |
| GET | `/api/runs` | run history (`?kind=analysis\|script\|prep`) |
| GET | `/api/runs/{id}` | one run record |
| GET | `/api/runs/{id}/code` | reproducible code for a run |
| POST | `/api/runs/{id}/replay` | re-run a recorded run |
| DELETE | `/api/runs/{id}` | delete a record |
| POST | `/api/runs/clear` | clear the log |

Envelope shape (also used for R later):

```json
{ "ok": true, "blocks": [ /* results.py blocks */ ], "steps": [],
  "saved_datasets": [{"name":"clean","dataset_id":"clean","rows":120,"cols":7}],
  "stdout": "...", "stderr": "...", "error": null, "traceback": null,
  "session": {...}, "duration_ms": 412, "run_id": "…" }
```

---

## 5. Frontend

- **Nav group "Automation"** (`App.svelte`): *Script editor* + *Run history*.
- **`ScriptPage.svelte`** — language toggle, dataset picker, timeout/seed,
  run/stop, examples, export, local save/load, and a Result/Console/Saved output
  pane.
- **`ScriptEditor.svelte`** — **CodeMirror 6** with Python (and R) syntax
  highlighting, one-dark theme, and `Ctrl+Enter` to run.
- **Plain charts** — script results render through `BlockRenderer` with
  `plainFigures`, so plotly/matplotlib charts keep their **standard white
  background** (like console output) rather than blending into the dark UI.
  `FigureBlock` gained a `plain` mode (also used for its HTML/PNG/Python exports).
- **`BlockRenderer.svelte`** — extracted from `OutputPage.svelte` so scripts and
  results render through the exact same table/figure/callout renderers.
- **`RunHistoryPage.svelte`** — filterable run log with **Replay**, **Code**, and
  **Delete**; replay renders inline.
- **`ScriptExamplesModal.svelte`** — a searchable gallery of **166 example scripts**
  (84 Python + 82 R) in 12 categories (Getting started, Data wrangling,
  Descriptives, Visualization, Hypothesis tests, Regression & models,
  Quality & SPC, DOE, Survival & clinical, Advanced (R-backed), SQL, Workflow,
  R scripting). Click to preview, "Use this example" to load it into the editor
  (and switch to its recommended dataset and language).
- **`PipelinesPage.svelte`** — a visual pipeline builder (save/load, add/reorder
  steps, run, inspect the report + output dataset). Adding a test step pre-fills
  its params JSON from the test's spec (required roles/levels) so users just type
  the variable names.
- **`PipelineExamplesModal.svelte`** — a gallery of **12 preset pipelines**;
  "Use this pipeline" loads one into the builder.
- **`SchedulerPage.svelte`** — interval schedules (pipeline or inline recipe),
  with enable/disable, run-now, and a **view last output** panel.
- **`DataFloatWindow.svelte`** — a floating, draggable, resizable dataset viewer
  (opened from the Data View) that persists across page switches.
- `api.ts` gained the script + run-history client functions.

---

## 6. Reproducibility

Every fresh run (analysis, script, prep) appends a row to the DuckDB
`run_history` table: `kind, ref, title, dataset_id, language, params, source,
status, duration_ms, seed, engine`. The log is capped at 500 rows.

- **Replay** re-executes a run from its record (scripts re-run their stored
  source; analyses re-run through `analyzer`).
- **Code export** turns any analysis into runnable Python
  (`analyze("independent_ttest", data=data, dv=…, group=…)`) and any script into
  a standalone file with a preamble.

---

## 7. Security & isolation

- Single-user desktop → arbitrary local execution is acceptable (same posture as
  RStudio/jamovi/JASP). Documented, not sandboxed.
- Process-group kill on cancel/timeout; `MPLBACKEND=Agg`; bounded source size
  (400 kB) and output size.
- The engine still uses a placeholder token (`"dev"`) and binds localhost. Add a
  per-session token before any remote exposure — **not** required for this
  feature.

---

## 8. R console (shipped)

1. **`engine/r_scripts/scripting.R`** registers a `run_script` action with the R
   SDK (`sd_text`, `sd_table`, `sd_figure`, `sd_plot`, `sd_show`, `sd_save`).
   ggplot and base graphics render to PNG (`image` blocks) because the bundle
   ships **ggplot2** but not the R `plotly` package.
2. **`script_runner.run(language="r", …)`** materializes datasets to CSV, spawns
   `Rscript --vanilla dispatch.R` via `r_bridge.spawn_r`, registers the process
   for cancel/timeout, and parses the dispatcher envelope. `r_bridge._run_raw`
   was refactored onto `spawn_r`/`parse_envelope` (same behaviour, now
   process-group cancellable).
3. **Frontend** enables the R language toggle; the examples gallery includes 11
   R scripts and switches language + dataset when one is chosen.
4. **Optional next:** add the R `plotly` package to `engine/r/manifest.json` to
   upgrade R figures from static PNG to interactive plotly.

---

## 8b. Automation — recipes, batch runner & headless CLI

**Recipes.** A recipe is a small JSON description of a reproducible run
(`engine/recipes.py`):

```json
{"kind": "analysis", "test_id": "one_way_anova", "dataset_id": "iris",
 "params": {"dv": "Sepal.Length", "group": "Species"}}
{"kind": "script", "language": "r", "dataset_id": "iris",
 "source": "sd_show(summary(data))", "seed": 42}
```

Any run-history record can be exported as a recipe (`GET /api/runs/{id}/recipe`),
which makes runs portable and CLI-executable.

**Batch API.**

| Method | Route | Purpose |
|---|---|---|
| POST | `/api/script/batch` | run a list of recipes sequentially → `{results, summary}` |
| POST | `/api/runs/batch` | re-run selected run-history ids as a batch |
| GET | `/api/runs/{id}/recipe` | export a run as a recipe |

Batches share the analysis semaphore (one slot for the whole batch) and log each
script to the run history.

**Frontend.** The **Run history** page now has per-row checkboxes, "Run selected
(N)", a *stop on error* toggle, a **Recipe** action (view/download JSON), and a
batch-result panel with a summary bar and per-recipe collapsible results (rendered
through the same `BlockRenderer`).

**Headless CLI** (`engine/cli.py`, invoked through `main.py`) runs the same
recipes without starting the server:

```sh
python main.py --run-script analysis.py --dataset iris --out report.html
python main.py --run-recipe recipe.json --out result.json
python main.py --run-batch batch.json --out report.html --stop-on-error
```

Options: `--dataset`, `--language python|r`, `--timeout`, `--no-record`,
`--stop-on-error`, `--out`. A `.html` output is a self-contained report (tables,
images, and interactive plotly via CDN); otherwise JSON is written to `--out` (or
stdout). The exit code is `0` when every recipe succeeds, else `1` — ideal for
cron / Task Scheduler / CI.

---

## 8c. Pipelines & scheduler

**Pipelines** (`engine/pipelines.py`, `pipelines` table) are a saved automation:
a starting dataset plus ordered **steps** (``prep`` / ``analysis`` / ``script``).
Each step is a recipe sharing one working dataset. If any step is a destructive
*prep* step, the pipeline runs on a **clone** of the source dataset (via
`DatasetManager.clone_dataset`) so the original is never mutated; the clone is
returned as `output_dataset_id`.

| Method | Route | Purpose |
|---|---|---|
| GET/POST | `/api/pipelines` | list / create-or-update |
| GET | `/api/pipelines/examples` | bundled **preset pipelines** (gallery) |
| GET/DELETE | `/api/pipelines/{id}` | fetch / delete |
| POST | `/api/pipelines/{id}/run` | run a saved pipeline |
| POST | `/api/pipelines/run` | run unsaved steps (builder's Run button) |

A gallery of **12 preset pipelines** (`engine/pipeline_examples.py`) covers
descriptive reports, group comparison, regression, correlation/PCA, SPC control
reports, Gage R&R, DOE factorial/RSM, survival, and a clean-then-analyse flow
(which exercises the clone). Presets are validated by the test suite and can be
loaded into the editor, adapted, and saved.

**Names vs labels.** Step params are hand-written JSON, but the UI shows friendly
variable *labels* (e.g. "Exposure Status"). The recipe runner resolves an
unambiguous label to its column *name* (`exposure`), and the builder shows a
click-to-copy **column reference** (name · label) for the selected dataset, so
either spelling works.

**Scheduler** (`engine/scheduler.py`, `schedules` table) is a daemon thread that
wakes every 30 s and runs enabled schedules whose interval has elapsed. A schedule
is either a saved **pipeline** (`kind: "pipeline"`, `ref_id`) or an inline
**recipe/batch** (`kind: "recipe"`, `payload`). Each run updates `last_run_ts` /
`last_status` and appends a `schedule` entry to the run history.

| Method | Route | Purpose |
|---|---|---|
| GET/POST | `/api/schedules` | list / create |
| PUT/DELETE | `/api/schedules/{id}` | update (enable/disable, interval) / delete |
| POST | `/api/schedules/{id}/run` | run now |
| GET | `/api/schedules/{id}/result` | stored output of the most recent run |

Each run's result envelope is stored on the schedule (`last_result_json`, with
heavy figures/images trimmed if oversized) so the Scheduler page can show it via
an **Output** button; a `schedule` entry is also appended to the run history.

The scheduler starts and stops with the app (`create_app` lifespan). Long runs
(scripts, pipelines, batches) share one process-wide semaphore
(`engine/concurrency.py`).

**Frontend.** Two new pages under **Automation**:
- **Pipelines** — save named pipelines, add steps (script / test / from a recent
  run), reorder, run, and inspect the report + output dataset.
- **Scheduler** — list schedules, toggle enabled, run now, and create/edit a
  pipeline- or recipe-based schedule with an interval.

---

## 9. File map

**New (engine):** `script_runner.py`, `scripting/{__init__,statsdesk,bootstrap}.py`,
`r_scripts/scripting.R`, `routers/{scripts,automation}.py`, `recipes.py`,
`pipelines.py`, `scheduler.py`, `concurrency.py`, `cli.py`, `script_examples.py`,
`script_examples_r.py`, `pipeline_examples.py`,
`tests_auto/{test_scripts,test_examples,test_r_scripts,test_cli,test_automation}.py`.
**Edited (engine):** `main.py` (routers + CLI flags + scheduler lifespan),
`schemas.py` (requests), `datasets.py` (`run_history`, `register_dataframe`,
`clone_dataset`, pipelines/schedules CRUD), `analyzer.py` (run logging),
`r_bridge.py` (`spawn_r` / `parse_envelope`), `requirements.txt` (matplotlib).
**New (frontend):** `ScriptPage.svelte`, `ScriptEditor.svelte`,
`ScriptExamplesModal.svelte`, `BlockRenderer.svelte`, `RunHistoryPage.svelte`,
`PipelinesPage.svelte`, `PipelineExamplesModal.svelte`, `SchedulerPage.svelte`,
`DataFloatWindow.svelte`.
**Edited (frontend):** `App.svelte`, `stores.ts`, `api.ts`, `package.json`,
`OutputPage.svelte` (uses `BlockRenderer`), `DataPage.svelte` (Float-data button).

---

## 10. Testing

- `engine/tests_auto/test_scripts.py` — SDK (table/figure/analyze/sql),
  run/blocks/stdout/save, contained errors, timeout, discovery, export, run
  history (record/code/replay/delete, analysis recording), batch + recipe
  endpoints, and the R language.
- `engine/tests_auto/test_examples.py` — runs **all 84 Python examples** against
  their recommended datasets and asserts each produces output with no error blocks
  (R-backed examples skip when no R runtime is present; R-language examples are
  covered by `test_r_scripts.py`).
- `engine/tests_auto/test_r_scripts.py` — the **82 R examples** plus R SDK blocks
  (text/table/ggplot/base-plot/save), error containment, and timeout; skipped
  when no R runtime is present.
- `engine/tests_auto/test_cli.py` — headless `--run-script` / `--run-batch`, exit
  codes, `stop-on-error`, and the HTML renderer.
- `engine/tests_auto/test_automation.py` — pipeline CRUD + run, the prep-step
  clone (source untouched), schedule CRUD + run-now + stored output, a scheduler
  tick, and **every preset pipeline runs with no failing step**.
- Frontend: `svelte-check` unchanged from the 34 pre-existing errors; `vitest`
  17 pass; `npm run build` succeeds.
- Engine suite: **~590 collected** (166 examples + scripting/R/CLI/automation).

---

## 11. Incidental fixes

- **`matplotlib` added** to `engine/requirements.txt` — the SDK advertises
  matplotlib figures, so the runtime now includes it (plotly-only before).
- **`quality_pareto` registry bug fixed**: its dialog role was `dv` but the
  function signature is `category(...)`, so the Pareto analysis failed from the
  UI too. The role is now `category`.
- **`r_bridge` refactored** onto `spawn_r` + `parse_envelope` (a Popen with a
  process group) so R actions can be cancelled/timed out; `_run_raw` keeps the
  same behaviour for the 45 R-backed analyses.
- The examples gallery surfaced this class of bug quickly, which is why
  `test_examples.py` runs every example end-to-end.
