# Scheduling a weekly QC pipeline

> **Level:** Core · **Time:** 10 min ·
> **Datasets:** `lab_qc_controls` ·
> **Manual links:** [Projects and automation — Scheduler](../../manual/08-projects-and-automation.md) · [Clinical, diagnostic and survival analysis — Laboratory QC](../../manual/14-clinical-and-diagnostic-analysis.md)

## Goal

Create a recurring pipeline for laboratory QC, schedule it weekly in **Scheduler**, run it once with **Run now**, and view the stored output and run history.

## Steps

1. On **Data**, choose **lab_qc_controls** (80 rows; `run`, `level`, `value`). Open **Automation → Pipelines**, press **+ New pipeline** (or preset if available), Name = `Weekly lab QC`, Dataset = `lab_qc_controls`.
2. Press **+ Test step…**, find **Laboratory QC (Levey–Jennings, Westgard Rules, Sigma Metric)** (test id `lab_qc`), add it with parameters JSON:

   ```json
   {"value": "value", "material": "level", "run": "run", "baseline": 20, "tea": 10, "bias": 0}
   ```

   Press **Run ▶** to test, then **Save** the pipeline.
3. Open **Automation → Scheduler**. Fill the form: **Name** = `Weekly lab QC check`, **Kind** = **Pipeline**, select `Weekly lab QC`, **Interval (minutes)** = `10080` (7 days), **Enabled** checked; press **Save**.
4. In the schedule table press **Run now** for your schedule. Read **Last run** (time and status `done`) and press **Output** to view the stored output. Then open **Run history** (Automation group) and confirm the run is logged.
5. Turn **Enabled** off or **Delete** the test schedule when done if you do not want it running in the background. Note schedules tick only while the app is open; for headless weekly runs use the OS scheduler plus the command line (see [Command-line batch runs](cli-batch-runs.md)).

## What you should see

- Pipeline test (`lab_qc`) returns **Control Targets** for low/high levels, **Westgard Rule Violations** (22 rows; message **“19 result(s) break a rejection rule; 3 only warn (1-2s)”**) and **Sigma Metric** (low **2.80 poor**, high **3.70 marginal**).
- Saved schedule row shows Name, Kind `pipeline`, Target `Weekly lab QC`, Every **10080** minutes, Enabled checked; **Run now** updates **Last run** with the time and status `done`; **Output** shows the stored lab QC result tables/messages.
- The scheduled run is recorded in **Run history** under **All runs**: one row of kind `schedule` named after your schedule, plus a row for each step the pipeline ran (here the `lab_qc` analysis on `lab_qc_controls`). The latest **Output** is retained for the schedule.
- With the app closed no ticks occur; a true unattended weekly job needs OS Task Scheduler/cron invoking the engine CLI (`--run-recipe`/`--run-batch`).

## Common pitfalls

- Setting a very short interval and leaving the schedule enabled during class (many runs accumulate); use 10080 for weekly and disable/delete test schedules.
- Choosing **Inline recipe** but pasting empty/invalid JSON (Recipe JSON box required) or referencing a pipeline that was deleted/unsaved.
- Expecting runs while the app is closed; Scheduler is in-app only.

## Next steps

- [Packaging and installing a module](package-install-module.md)
- [Command-line batch runs](cli-batch-runs.md)
