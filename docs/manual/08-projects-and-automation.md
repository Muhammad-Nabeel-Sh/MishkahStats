# 8. Projects and automation

The **Automation** group of the navigation rail — and the project controls on
the **Output** page — let you save, repeat and schedule your work.

## Projects (`.mishkah` files)

A project is a single file that holds your work: the Output results, the
report, the data tables and the datasets they use, with their settings. On
the **Output** page's project bar:

- **Save project…** writes the project. If there are datasets nothing has used
  yet, a dialog asks which datasets to include (or name them); name the file
  and save. Choosing a path that exists replaces it.
- **Open project…** loads a project file (`.mishkah`, or a legacy `.sdproj`
  from older versions). If the current output has content, it asks **Replace
  current output?** before loading.
- **Built-in datasets** are saved with their variable definitions, and with their
  data too once you have edited the data. Opening the project puts them back
  on the app's own copy. If you have edited that copy since the app started,
  your copy is left as it is and the project's version opens under a new name
  (for example `mtcars_2`), with the project's results pointing to it.
- **Verify: re-run every result** (in the *Project notes, autosave and
  reproducibility* panel) re-runs every analysis and compares each number
  with the saved result. It reports how many are **identical**, **equal to 9
  digits**, **differ**, **failed** or were **skipped**. Any result that
  differs or failed is listed by title with the status. This is the check to
  run after reopening a project on another computer or after updating the
  app.

The same panel holds:

- **Notes** — free text saved with the project, for aims, decisions and
  what each analysis is for;
- **Autosave file** — enter a path (for example
  `C:\Users\me\Documents\study.mishkah`) and press **Autosave here** to keep
  the project file up to date as you work. Press **Stop autosave** to stop.
  On another computer, open that file and press **Verify** to confirm every
  saved number still reproduces.

Results are also saved automatically between launches: if results from an
earlier session are available, the Output page shows a banner with **Import
them** and **Delete them** (the delete asks for a second confirmation). The
current Output log itself starts empty at each launch.

## Script editor

**Script editor** runs Python or R against the active dataset. The toolbar
sets:

- **Language** — Python or R;
- **Dataset** — the dataset exposed to the script (or none);
- **Timeout (s)** — how long the script may run (1–900 seconds);
- **Seed** — leave blank for a random seed, or set one for a repeatable
  script (the run's seed is reported in the run output);
- **Examples…** — a library of ready-made scripts (166 at present: 84
  Python and 82 R); choose one to load it into the editor;
- **Run ▶** (**Ctrl+Enter** also runs) / **Stop** while it runs;
- **Export**, **Save**, **Load** — download the script, or keep and reload it
  in the local store.

The code editor is on the left; the right pane has **Result** (tables and
figures the script builds), **Console** (standard output, errors and the
traceback) and **Saved** (datasets the script created, with **Open in Data**).

The scripts use the app's SDKs:

- **Python** — `data`, `table()`, `figure()`, `analyze()`, `sql()`,
  `r_call()`, and `save_dataset("name", df)` to save a new dataset;
- **R** — `data`, `sd_table()`, `sd_figure()`, `sd_plot()`, `sd_save()`, and
  the rest of the `sd_*` helpers.

A script runs in an isolated child process with the timeout above, so it
cannot freeze the app. The footer under the pane shows **Completed** or
**Failed**, the run duration and the Python/R session versions.

## Pipelines

A **pipeline** is an ordered list of steps — data preparation, analyses and
scripts — run over a dataset in one go. The page has a list of saved
pipelines on the left (with a **+ New pipeline** button) and the editor on
the right.

- Give the pipeline a **Name** and choose the **Dataset** it runs on.
- **Presets…** loads one of the built-in example pipelines.
- **Save** stores the pipeline; **Delete** removes it.
- Build the steps:
  - **+ Script step** adds a Python or R step with its source;
  - **+ Test step…** lists the registry grouped by category. A test step
    carries its parameters as JSON; the **Fields:** hint shows the role names
    it expects;
  - **+ From recent run…** copies a step from a recent run's recipe.

  Each step has a title, a kind badge, up and down buttons to reorder it, and
  an ✕ to remove it. Click a column chip above the steps to copy its name for
  use in a script.
- **Run ▶** executes the pipeline and shows a **Pipeline result** panel: how
  many steps were ok or failed, each step's blocks and console output, and an
  **Open output dataset** button when the pipeline writes a dataset.

Preparation steps run on a copy of the dataset, so your source data is never
modified by a pipeline. The last step's output dataset (if any) is saved as a
separate dataset.

## Run history

Every analysis, preparation step and script run is recorded in **Run
history**. The page shows a table with time, kind, run title (and duration),
dataset, status and actions:

- filter by **Show**: **All runs**, **Analyses**, **Scripts** or **Data
  prep**; press **Refresh** to reload;
- **Replay** re-runs the recorded run;
- **Code** shows reproducible code for it;
- **Recipe** shows the run's recipe as JSON, with **Copy** and **Download**;
- **Delete** removes the record; **Clear all** empties the history (after
  confirmation);
- select runs with their checkboxes and press **Run selected (n)** to re-run
  them as a **batch**; tick **stop on error** to stop at the first failure.
  The batch result panel lists every step's status and output.

The provenance line of each run (engine, versions, seed) is saved with the
record.

## Scheduler

**Scheduler** runs a saved pipeline or an inline recipe on an interval
**while the app is open**. The table lists each schedule with its **Name**,
**Kind** (`pipeline` or inline recipe), **Target**, **Every** (minutes),
**Enabled** checkbox and **Last run** time and status. Each row has:

- **Output** — view the stored output of the last run (or a note that there
  is none yet);
- **Run now** — run the schedule immediately;
- **Edit** — load it into the form on the right;
- **Delete**.

To create one, fill the form: **Name**, **Kind** (Pipeline or Inline recipe;
choosing Inline recipe shows a **Recipe (JSON)** box), the pipeline to run,
**Interval (minutes)** and **Enabled**, then **Save**. **Reset** clears the
form. Every scheduled run is logged in **Run history** with its output.

## Batch and command line

For running without the interface, the engine also has a headless mode
(see the developer guide):

```sh
python main.py --run-script FILE
python main.py --run-recipe FILE
python main.py --run-batch FILE
```

The batch forms write HTML or JSON output and exit with status 0 or 1 so a
scheduler or continuous-integration job can react to failures. Run them with
the project's engine Python. Full details are in
[docs/DEVELOPER.md](../DEVELOPER.md).

## An end-to-end example

1. Do your cleaning in **Analyze → Data Preparation** and the main analysis
   in **Analyze**.
2. On **Output**, add **Notes** and press **Save project…** to write
   `study.mishkah` into a folder you control.
3. Set the same path in **Autosave file** and press **Autosave here**.
4. Optionally, open **Pipelines**, recreate the cleaning and analysis steps
   (or add them from recent runs), save it as `Monthly analysis`, and press
   **Run ▶**.
5. In **Scheduler**, create a schedule pointing at `Monthly analysis`, set
   an interval, tick **Enabled** and **Save**.
6. When you reopen the project later, run **Verify: re-run every result** to
   confirm the saved numbers reproduce.

For more on projects and verification, see
[Getting started](../guide/getting-started.md#reproducing-a-session). For
scripting internals and the SDK, see [docs/DEVELOPER.md](../DEVELOPER.md).

Next article: [9. Choosing the right analysis](09-choosing-an-analysis.md).
