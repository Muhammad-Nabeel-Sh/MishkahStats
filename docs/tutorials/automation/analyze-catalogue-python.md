# `analyze()` every catalogue test from Python

> **Level:** Core · **Time:** 10 min ·
> **Datasets:** `mtcars` ·
> **Manual links:** [Scripting with Python — Running analyses](../../manual/16-scripting-python.md) · [Projects and automation — Script editor](../../manual/08-projects-and-automation.md)

## Goal

Call the app's registered analyses from a Python script, append their tables/figures to the script result, and discover test ids/parameters.

## Steps

1. On **Data**, choose **mtcars** (32 rows). Open **Automation → Script editor**, Language Python, Dataset `mtcars`.
2. Enter and run:

   ```python
   analyze("independent_ttest", data=data, dv="mpg", group="am")
   analyze("one_way_anova", data=data, dv="mpg", group="cyl")
   ```

   Wait for completion and read the **Result** panel: both analyses' blocks appear after any script output.
3. Find the test ids and roles. **Test Catalog** (Reference group) and the **+ Test step…** picker in Pipelines list analyses by name, and a pipeline Test step shows a **Fields** line with its role names. The ids themselves come from Python: `from analyzer import TEST_REGISTRY; print(sorted(TEST_REGISTRY)[:20])` in a script (print goes to Console). For one test, `print(TEST_REGISTRY["independent_ttest"]["spec"])` lists its roles and options. **Copy code** on any result also shows the test id.
4. Optional: loop over tests or pass options, e.g. `analyze("pearson_correlation", data=data, x_col="mpg", y_col="wt")`; combine with `table(data.describe())`.

## What you should see

- `analyze("independent_ttest", ...)` appends the Student's/Welch's t-test blocks: **Group Statistics** (`am=1` n=13 mean 24.39; `am=0` n=19 mean 17.15), **Test Results** (t=**4.106**, df 30, p=.000285; Welch t=3.767, df 18.33, p=.00137), **Effect Size & Assumption Check** (Cohen's d 1.478, Levene p .021), success message and Boxplots figure. Info messages note automatic group selection (`1` vs `0`) and both tests shown.
- `analyze("one_way_anova", ...)` with `dv="mpg"`, `group="cyl"` appends **Group Statistics** (4 cylinders n=11 mean 26.66; 6 cylinders n=7 mean 19.74; 8 cylinders n=14 mean 15.10), an **ANOVA** table (F(2, 29) = **39.70**, p < .001; η² = **0.732**), **Tukey HSD (95% family-wise)** comparisons (all three pairs p < .05) and a Boxplots figure.
- `analyze()` uses the app's engine registry, so results match the Analyze page and carry method/citation metadata; errors (unknown test id, wrong role name, too few cases) appear as error blocks or exceptions in the Console — read them and fix names/params.

## Common pitfalls

- Passing role names that differ from the registry (e.g., `predictor` vs `covariates`; check the catalog/dialog **Fields**). Use `dv`, `group`, `x_col`, `y_col` etc. exactly as documented for the test.
- Analyzers expect a pandas DataFrame in `data`; do not pass a column name string as `data`.
- Forgetting that scripts run in a fresh process: previous script variables/state do not persist between runs; save datasets or rerun imports/definitions.

## Next steps

- [DuckDB SQL inside a script](duckdb-sql-script.md)
- [Systematic test ids and roles in Test Catalog](../../manual/07-reference-pages.md)
