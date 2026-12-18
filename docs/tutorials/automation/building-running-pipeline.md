# Building and running a pipeline

> **Level:** Core · **Time:** 10 min ·
> **Datasets:** `mtcars` ·
> **Manual links:** [Projects and automation — Pipelines](../../manual/08-projects-and-automation.md) · [Projects and automation — Run history](../../manual/08-projects-and-automation.md)

## Goal

Load a built-in pipeline preset, run its steps as a single workflow, save it under a new name, add a script step and inspect the result panel.

## Steps

1. On **Data**, choose **mtcars** (32 rows). Open **Automation → Pipelines**.
2. Press **Presets…** and choose **Regression workflow** (three steps on `mtcars`: `Simple (mpg ~ wt)`, `Multiple`, `Scatter`). Confirm **Dataset** = `mtcars` and read the ordered step list (up/down/✕ controls).
3. Press **Run ▶**. Read the **Pipeline result** panel: its header gives steps ok, failed, and ran of total, and each step lists its blocks. (Presets do not run automatically on load.)
4. Give the pipeline a **Name** (e.g., `Regression workflow saved`) and press **Save**; left list shows it; **Delete** removes it.
5. Press **+ Script step**, choose Python, title `Head`, source `table(data.head())`; press **Run ▶** again. Move step order if desired and save. Notice destructive prep steps run on a clone, leaving source data unchanged.

## What you should see

- **Regression workflow** loaded with **3 steps**: `Simple (mpg ~ wt)`, `Multiple`, `Scatter`. Running shows **3 ok · 0 failed · 3 of 3** in the Pipeline result header (the app's tests run every built-in preset and expect 0 failures); expandable step results include regression tables, fit stats and a scatter figure.
- After adding the Python script step `table(data.head())`, running shows **4 ok · 0 failed · 4 of 4**; `data` in a script step is the pipeline's working dataset (`mtcars`, or its clone if the pipeline has data-prep steps); the result includes a table titled **Table** with the first five rows.
- **Save** stores name, dataset and ordered steps; saved pipelines appear in the left list and can be referenced by Scheduler. They are automation assets separate from `.mishkah` project files.
- If a step errors, it is marked failed, the pipeline stops there and later steps do not run; fix params/roles before relying on the pipeline.

## Common pitfalls

- Editing the preset but forgetting **Save** before switching/using in Scheduler.
- Using a **Test step** without checking its **Fields** JSON roles (e.g., `dv` vs `predictor`); the test picker shows the expected role names.
- Assuming pipelines include Report blocks/project results: pipelines store steps and output, not a `.mishkah` report.

## Next steps

- [Scheduling a weekly QC pipeline](scheduling-weekly-qc.md)
- [Automation capstone](../../course/lab29-automation-capstone.md)
