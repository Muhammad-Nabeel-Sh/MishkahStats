# Exporting ready-to-use code from any result

> **Level:** Core · **Time:** 5–10 min ·
> **Datasets:** `mtcars` ·
> **Manual links:** [Reading results — Reproducibility and code](../../manual/04-reading-results.md) · [Projects and automation — Run history](../../manual/08-projects-and-automation.md)

## Goal

Use **Copy code** on two different analyses (a Python-backed and an R-backed one), inspect the generated code, and understand what it needs to reproduce the result.

## Steps

1. On **Data**, choose **mtcars** (32 rows). Run **Analyze → Parametric → Student's t-test (Independent)** with `mpg` by `am`. On the Output result card press **Copy code**; paste into a text editor. Note the language, filename/comment header and how it loads data.
2. Next run **Analyze → Association & Regression → Linear Models** with **Response (Y)** = `mpg` and **Covariates (numeric)** = `wt` (R-backed). Press **Copy code** on that result; paste and compare with the first.
3. Read the code: it saves/assumes `data.csv` next to it, inserts the engine path, loads the dataset, passes parameters/roles to the app's engine (Python `TEST_REGISTRY` or R `dispatch.R`), and prints result tables/values. Check how it states provenance/case settings.
4. To test: on **Data**, choose the CSV format next to **Export**, press **Export** and save `mtcars` as `data.csv`; then save the copied code as `independent_ttest.py` or `r_linear_model.R`, and run it with the engine's bundled Python/R from the engine folder. Compare printed numbers with the app.

## What you should see

- **Student's t-test:** **Copy code** button changes briefly to **“Python code copied”** and copies `independent_ttest.py`: header `# Python code for: Student's t-test (Independent)`, engine path, `pd.read_csv("data.csv")`, parameter JSON with `dv`/`group`, call to `TEST_REGISTRY["independent_ttest"]["run"](...)`, and print loop over blocks. Running it reproduces t=**4.106**, df=**30**, p=**0.000285**, means **24.39** vs **17.15**.
- **Linear Models (R-backed):** **Copy code** copies `r_linear_model.R`: header `# R code for: Linear Models (ANOVA, ANCOVA, Regression)`, sets `app_r_scripts` to engine/r_scripts, reads `data.csv`, passes roles/options JSON to `dispatch.R`, calls `dispatch_action(...)` and prints result. Running it reproduces `wt` B=**−5.344**, F(1,30)=**91.38**.
- The generated code runs the app's own engine/R code against `data.csv`, not a hand-written equivalent; it is a reproducible audit artifact, but its paths/engine version and dataset snapshot must travel with it. Case settings (Select/Weight/Split) are commented if active; code runs on whole CSV unless handled.
- Result syntax/provenance also includes seed/versions; for R analyses with data-prep steps, see the Dataset syntax log/prep history.

## Common pitfalls

- Running the copied code without `data.csv` or with a different dataset/row order; numbers will differ or errors occur.
- Editing the code and then assuming results still equal the app's output.
- Using the wrong Python/R environment; the code expects the bundled engine libraries (pandas, statsmodels, R packages) and correct engine path.

## Next steps

- [Saving and verifying a project with Verify](save-verify-project.md)
- [Automation capstone](../../course/lab29-automation-capstone.md)
