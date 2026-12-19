# Saving and verifying a project with Verify

> **Level:** Core · **Time:** 10 min ·
> **Datasets:** `clinical_example` ·
> **Manual links:** [Projects and automation — Projects](../../manual/08-projects-and-automation.md) · [Publication tables and exports](../../manual/20-publication-tables-and-exports.md)

## Goal

Save an analysis session as a `.mishkah` project, reopen it, run **Verify: re-run every result**, and interpret the verification counts.

## Steps

1. On **Data**, choose **clinical_example**, run **One-way ANOVA** (`score` by `group`) and add it to the Output log. Optionally add a Report Table 1 block.
2. On **Output**, expand **Project notes, autosave and reproducibility** and type a short note (e.g., `Verification practice`). Then click **Save project…** in the project bar below that panel. Choose a path/name (e.g., `verify_practice.mishkah`). Datasets that your results use are stored automatically; if the **Include these datasets?** dialog appears, it lists datasets that nothing uses, so tick only those you want stored.
3. In the same panel click **Verify: re-run every result**. Read the sentence it gives: **N identical, N equal to 9 digits, N differ, N failed, N skipped** (differing or failed results are listed under it with details).
4. Close/restart or open another project, then use **Open project…** in the project bar on Output (it asks **Replace current output?** if the log is not empty) to reload `verify_practice.mishkah`. Find the saved results/report and click **Verify: re-run every result** again.
5. Optional: type a path into **Autosave file** and press **Autosave here**, keep working, then press **Stop autosave** (it appears once autosave is on); compare with a one-off **Save project…**.

## What you should see

- `.mishkah` stores results/output, report blocks, data tables, notes and the datasets used/settings. Datasets that no result, data table or report uses are offered in the **Include these datasets?** dialog so you can leave them out; datasets the results use are included.
- For an unchanged project in the same app version, **Verify** should report results as identical/same with **0 differ** and **0 failed** (skipped is 0 unless the log holds entries that are not re-run, such as Graph Builder charts or data-preparation steps). **identical** means an exact match; **equal to 9 digits** means the numbers agree to 9 digits; **differ** means recomputed numbers changed; **failed** means the re-run errored; **skipped** means the entry is not re-run (data-preparation steps, Graph Builder charts, and analyses that save columns).
- Reopening and verifying again should reproduce the same counts (hence 0 differs/failed). App/package version changes, edited data, changed defaults/seeds or missing modules can make `differs` or `skipped` nonzero.
- **Autosave here** repeatedly writes the project to the chosen path as you work; **Stop autosave** disables it. It is not a substitute for one-off saves to different named versions.

## Common pitfalls

- Saving only the Word/PDF report: that loses project state, results, datasets and verification; keep the `.mishkah` project too.
- Ignoring `differs` after an update and publishing the old numbers instead of investigating version/data/seed changes.
- Assuming `skipped` means identical; check why a result couldn't be re-run (e.g., module removed).

## Next steps

- [Exporting ready-to-use code from any result](export-code.md)
- [Reporting and reproducibility capstone](../../course/lab28-reporting-reproducibility-capstone.md)
