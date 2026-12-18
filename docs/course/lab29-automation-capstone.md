# Lab 29: Automation capstone

> **Level:** Core · **Time:** 60–75 min ·
> **Datasets:** `mtcars`, `bcg_meta`, `lab_qc_controls` ·
> **Prerequisites:** Labs 1, 21 and 26 recommended
> **Manual links:** [Scripting with Python](../manual/16-scripting-python.md) ·
> [Scripting with R](../manual/17-scripting-r.md) ·
> [Projects and automation](../manual/08-projects-and-automation.md)

## Learning goals

By the end of this lab, students should be able to:

- run Python and R scripts against a dataset in **Script editor** and read
  Result, Console and Saved tabs;
- save derived tables as new datasets from a script;
- build, save and run a **Pipeline** from a preset and a script step;
- use **Run history** for replay/code/recipes and the **Scheduler** to run a
  pipeline automatically while the app is open;
- decide which tool (script, pipeline, scheduler, CLI) fits a task.

## Before you start

Open **Automation** in the rail: **Script editor**, **Pipelines**, **Run
history**, **Scheduler**. Bundled datasets used here:
`mtcars` (32 cars), `bcg_meta` (13 trials), `lab_qc_controls` (40 runs, two
control levels). R scripts need the bundled runtime; check that scripts/analyses
work.

## Part 1 — Python script editor on `mtcars`

1. Open **Script editor**. Set **Language** = **Python**, **Dataset** =
   `mtcars` (32 actual rows), **Timeout (s)** = 60 and leave **Seed** blank
   for now. At the top right of the editor, press **Examples…** to see the
   gallery (you can browse, then close with Esc/Cancel).
2. Replace the editor contents with this script:

   ```python
   print("Rows:", len(data))
   summary = (data.groupby("am")["mpg"]
                  .agg(["count", "mean", "std"])
                  .round(2)
                  .reset_index())
   table(summary, title="MPG by transmission")
   analyze("independent_ttest", data=data, dv="mpg", group="am")
   save_dataset("mtcars_summary", summary)
   ```

3. Press **Run ▶** (or **Ctrl+Enter** in the editor). Wait for the footer to
   show **Completed** with a duration and Python version.
4. Read the right panel tabs:
   - **Result**: table `MPG by transmission` and the **Student's t-test
     (Independent)** blocks (Group Statistics, Test Results, Effect Size &
     Assumption Check). Check the summary rows and t-test values.
   - **Console**: what does it show from `print`? Is there any error?
   - **Saved**: which dataset was created? Open it with **Open in Data** (or
     check its size).
5. Press **Export** to download the script `.py`; optionally press **Save**
   to save it locally and later **Load** it. Try changing **Timeout** to 30
   or setting **Seed** = 1 and re-running (seed only matters for random code).

**Questions.**

- What does `data` contain in the Python script? What rows/columns does the
  summary table show for `am = 0` and `am = 1`?
- What are the t-test results (test statistic, df, p) from the result blocks?
  Do they match Lab 1? Which two tests are shown and why?
- What appears on the **Console** and **Saved** tabs? How many rows/columns
  does `mtcars_summary` have?
- What does `save_dataset(...)` do and why is it preferable to writing your
  own CSV if you want the result inside the app? What does `analyze(...)` do?
- What job-related features do **Timeout**, **Stop**, and **Seed** provide?
  Where are script runs recorded?

## Part 2 — R script editor on `mtcars`

1. In **Script editor**, set **Language** = **R**, **Dataset** = `mtcars`.
   Enter:

   ```r
   summary <- aggregate(mpg ~ am, data = data, FUN = mean)
   sd_table(summary, title = "MPG by transmission")
   sd_save("mtcars_summary_r", summary)
   ```

2. Press **Run ▶** (Ctrl+Enter). Read **Result**, **Saved** and **Console**.
3. Confirm the two means match the R output; open `mtcars_summary_r` in Data
   or check its Saved entry dimensions. Try adding a base-R plot with
   `sd_plot({ boxplot(mpg ~ am, data = data) }, title = "MPG by transmission")`
   and re-run.
4. Set **Seed** to a number and test `set.seed`-dependent code? (Optional.)

**Questions.**

- What columns/rows does the `sd_table` output have, and what are the two
  **MPG means** for `am = 0` and `am = 1`?
- How many rows/columns does `mtcars_summary_r` have? Why is it 2×2 rather
  than including counts/SDs? (Look at your `aggregate` call.)
- Name the R SDK function used for each purpose: table, ggplot image, base
  plot, save dataset. What Python SDK features have no R equivalent in the
  script editor (`analyze()`, `sql()`, `step()`)?
- Why do R figures render as PNG images while Python `figure()` can produce
  interactive Plotly figures?

## Part 3 — Build, save and run a Pipeline

1. Open **Pipelines**. Press **Presets…** and choose **Regression workflow**
   (it uses three steps on `mtcars`: `Simple (mpg ~ wt)`, `Multiple`,
   `Scatter`). After loading the preset, set **Dataset** = `mtcars`, leave
   the step order as loaded, and read the step list (up/down/✕ controls).
2. Press **Run ▶** with all three steps. Read the **Pipeline result** panel:
   how many steps ok/failed, how many ran vs total? Expand each step to see
   its tables/figure.
3. Save the pipeline under a name (for example `Regression workflow saved`)
   using **Save**. Note it appears in the left pipeline list; **Delete** would
   remove it.
4. Add a **+ Script step** (Language Python) with title `Head` and source
   `table(data.head())`; press **Run ▶** again. Does the result include the
   new step and still have 0 failures? Optionally move it up with ↑ and save.
5. Press **Presets…** again and inspect another preset (for example
   `SPC control report` on `spc_subgroups` or `Clean, then analyse` on
   `iris`) without running it, to see how prep/test/script steps compose.

**Questions.**

- List the three steps of the Regression workflow preset and what each
  produces. What did the pipeline result summary show after Run?
- How does adding the Python script step extend the pipeline? What does the
  `data` variable refer to inside that step?
- What is the difference between **Save** on Pipelines and saving an Output
  project (`.mishkah`)? Can a saved pipeline be reused in the Scheduler?
- The `Clean, then analyse` preset starts with a Standardise prep step: why
  does the app run prep steps on a copy of the dataset rather than the
  original?

## Part 4 — Run history and Scheduler

1. Open **Run history**. Set **Show** to **Scripts** (or **All runs**) and
   find your earlier Python/R script run and/or the analysis runs. Read the
   columns: time, kind, run title/dataset, status, duration.
2. On a recorded run use **Code** (view/copy reproducible code) and **Recipe**
   (view/download JSON recipe). Use **Replay** on a small run.
3. Optional: tick two or three runs, tick **stop on error** and press **Run
   selected (n)** to execute them as a batch; read the batch result panel.
4. Open **Scheduler**. Create a new schedule:
   - **Name** = `Pipeline check`; **Kind** = **Pipeline**; **Pipeline** =
     your saved pipeline from Part 3 (or any saved pipeline);
   - **Interval (minutes)** = 60; **Enabled** checked; press **Save**.
5. In the schedule table press **Run now**. Read the status/last run; press
   **Output** to view the stored output of that run. Toggle **Enabled** off
   and press **Edit → Save**, or delete the test schedule if you do not want
   it to keep running.
6. Note that schedules run only while the app is open and each run is logged
   in **Run history**.

**Questions.**

- Where are script and analysis runs recorded? What actions can you perform
  from **Run history**?
- What does a schedule reference: a pipeline or an inline recipe? What is
  the interval and what happens to the output?
- Why must the app stay open for the Scheduler? How would you produce a
  periodic report without keeping the app open? (Hint: batch/CLI commands in
  the manual/developer docs.)

## Discussion questions

- Match the tool to the task: (a) one-off exploration, (b) repeatable monthly
  cleaning + analysis, (c) automatically checking every morning, (d)
  reproducing one result outside the app. Which of Script editor, Pipeline,
  Scheduler, Run history/Code/Recipe, Copy code, or CLI would you use?
- Why is a saved pipeline sometimes better than a single script for a lab
  workflow? When is a script better?
- What are the reproducibility obligations of scripted analyses (seed,
  language, versions, data snapshot)? Where does the app record them?

## Instructor notes and answers

**Answers.**

- **Python Part 1:** `data` is the mtcars DataFrame (32 rows × selected
  columns; e.g. 12 columns incl. model). `summary` rows: **am = 0: count 19,
  mean 17.15, std 3.83**; **am = 1: count 13, mean 24.39, std 6.17** (rounded
  to 2 decimals; exact unrounded values 17.147..., 24.392..., 3.834...,
  6.166...). The analysis blocks show Student's and Welch's t-tests side by
  side: group 1 vs 0, mean difference 7.245, Student's t=4.106 df30
  p<.001; Welch t=3.767 df18.33 p=.0014; Cohen's d 1.478; Levene p=.021 and
  caution suggests Welch. **Console** shows `Rows: 32` from print (and no
  error); **Saved** has `mtcars_summary` with **2 rows × 4 columns**
  (`am,count,mean,std`) and Open in Data. `save_dataset` writes a Parquet
  handoff and imports the dataset back into the app for later use;
  `analyze` runs a registered analysis on the supplied frame and appends its
  blocks/steps. Timeout caps runtime; Stop cancels the child; Seed makes
  random output repeatable; runs are logged in Run history.
- **R Part 2:** `sd_table` result: aggregate output has 2 rows × 2 columns
  (`am`, `mpg`): means **17.147** (am=0) and **24.392** (am=1). Saved
  `mtcars_summary_r`: **2 rows × 2 columns** (2×2) because `aggregate`
  computed only `mean`; use `FUN=function(x) c(mean=mean(x), sd=sd(x))` or
  summarize differently if you want counts/SDs (then columns change).
  `sd_table` = tables; `sd_figure(ggplot)` = ggplot image; `sd_plot({...})` =
  base graphics PNG; `sd_save(name, df)` saves a dataset; Python SDK extras
  `analyze()`, `sql()`, `step()` have no R equivalents in the script editor
  (R uses direct R code/packages; `sql`/`analyze` are Python-only). R
  `ggplot2`/base output is rendered to PNG at 110 dpi; Python Plotly objects
  produce interactive figures.
- **Pipeline Part 3:** `Regression workflow` preset has 3 steps (`Simple
  (mpg ~ wt)`, `Multiple`, `Scatter`) on `mtcars`; result should show **3 ok
  / 0 failed / 3 of 3** (all presets are tested to complete with 0 failures).
  Adding a `table(data.head())` script step gives 4 executed steps, 0
  failed; `data` is the pipeline's working dataset (`mtcars` or previous
  step's output), and prep steps run on a clone so source data is untouched.
  Saving a pipeline stores name, dataset, ordered steps; Scheduler can
  reference a saved pipeline. Pipelines are separate from `.mishkah` project
  files (projects hold results/datasets; pipelines are automation assets).
- **Run history/Scheduler:** Run history logs analyses, scripts, preps (and
  pipeline steps) with Replay (re-run), Code (reproducible code), Recipe
  (JSON), Delete, and select+Run batch with time/status/duration; batches
  show per-item results and can stop on error. Scheduler stores name, kind
  (`pipeline` or `recipe`), ref_id/payload, interval minutes, enabled, last
  run/status; **Run now** runs immediately and stores output; Output button
  views it. Schedules only tick while app is open (every 30 s) and runs are
  logged in Run history. For background scheduling outside the app, use the
  headless CLI (`python main.py --run-script|--run-recipe|--run-batch ...`)
  from an OS scheduler.
- Tool mapping: (a) Script editor/Graph Builder/Data Tables; (b) Pipeline
  (saved) or Script + pipeline; (c) Scheduler (app open) or OS
  Task Scheduler/cron + CLI (not app-dependent); (d) Run history Code/Recipe,
  result Copy code, tested script. Scripting gives full custom logic; saved
  pipelines give visually editable, reproducible multi-step workflows without
  writing all code, and make automation reusable by non-programmers. Record
  language, seed, package/engine versions (script footer/provenance), and
  data snapshot/project for reproducibility.

**Teaching notes.** In Part 1, note `am` group stats order: groupby sorts
0 then 1 for summary, while the t-test output auto-selects group 1 vs 0.
Check students don't confuse count 13 with 19. In Part 2, `sd_table` uses
R's aggregate column names; printing result in Console is fine; the Output
renderer shows the table. For the Pipeline preset, remind students to open
**Pipeline result**; a preset is loaded but not run on load, and you must
choose `Dataset` if not auto-filled. R warnings (e.g. from `sd_plot`) go to
Console. When demonstrating Scheduler, set a safe interval (60 min) and turn
it off/delete after Run now so a test job doesn't pile up. R scripts and
Python scripts share the same job queue; running a long script may need
longer timeout (up to 900 s).

**Extension.** Use **Script examples** (`Examples…`) and load an example for
your dataset; run it and identify the three tabs. Or add a second step in the
Python script using `sql()`:
`table(sql("SELECT am, count(*) AS n, round(avg(mpg),2) AS mean_mpg FROM data GROUP BY am"))`.
For Scheduler, choose an inline recipe from a saved analysis Recipe JSON;
run once and view Output. For batch automation, examine `--run-batch` in
[docs/DEVELOPER.md](../DEVELOPER.md#9-scripting-and-automation).

**Checklist for marking.**

- [ ] Python summary/t-test values/saved dataset sizes correct; explains SDK
      helpers and Console/Saved.
- [ ] R aggregate means/saved dataset and SDK function mapping correct.
- [ ] Pipeline preset understood, run succeeds, script step added, saved
      pipeline reusable.
- [ ] Run history/ Scheduler functionality and tool selection discussed;
      reproducibility details included.
