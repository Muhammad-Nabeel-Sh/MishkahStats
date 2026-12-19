# Multiple imputation in 5 minutes

> **Level:** Core · **Time:** 10–15 min ·
> **Datasets:** `nhanes` ·
> **Manual links:** [Preparing and cleaning data — Multiple Imputation](../../manual/10-preparing-and-cleaning-data.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Create an imputed copy of `nhanes` with **Multiple Imputation (new dataset)** and understand how to analyse pooled results.

## Steps

1. On **Data**, choose **NHANES subset (with missing values)** (`nhanes`, 25 rows). Note the missing counts: `bmi` 9, `hyp` 8, `chl` 10.
2. Open **Analyze → Data Preparation → Multiple Imputation (new dataset)**.
3. In the role **Variables to impute and to predict them (include the outcome)** select all four variables (`age`, `bmi`, `hyp`, `chl`); each imputed variable is predicted by all the others. Set **Imputations (m)** = 5, **Iterations** = 10, **Seed** = 1 and **New dataset name** = `nhanes_imputed`.
4. Press **Apply to dataset**. The result says `Created 'nhanes_imputed': 5 imputed copies of 'nhanes' (125 rows)` and lists, in the **Imputed Variables** table, `bmi` (9 missing), `hyp` (8) and `chl` (10), all by predictive mean matching. Open `nhanes_imputed` from **Data**.
5. In **Data View**, check the row count and the `Imputation_` column. Run **Analyze → Explore & Describe → Summary Statistics** on `bmi`: the app analyses each imputation and pools the result. The tables are titled `(median and range over 5 imputations)` and a note explains the pooling.
6. Optional: try **Draw a Sample (new dataset)** or **Multiple Imputation** again on `nhanes_imputed`. Both are refused, because each row is a copy of a case in one imputation.

## What you should see

- New dataset `nhanes_imputed`: **125 rows × 5 columns** (25 original rows × 5 imputations; columns `Imputation_`, `age`, `bmi`, `hyp`, `chl`), `Imputation_` values 1–5 and no missing values.
- The original `nhanes` dataset is unchanged (25 rows, missing counts preserved).
- Analyses of the imputed dataset run once per imputation and are pooled: Rubin's rules where a table gives an estimate with a standard error, otherwise the median and range over the imputations. For example `bmi` N is 25 with 0 missing, and the exact figures vary with the seed and the version of `mice`.
- If the bundled R runtime is missing, the step reports that multiple imputation needs `mice`.

## Common pitfalls

- Using the imputed file as if it were `m` independent datasets and averaging outputs by hand; let the app pool. For regression models, the model builder's own imputation option is preferred because it imputes compatibly with each model.
- Leaving out the outcome or important predictors from the imputation model: include every variable that the later analysis uses.
- Expecting identical values each time: a different seed gives different plausible values; report the uncertainty across imputations.
- Imputing with only 25 rows, as here, is for practice; the imputation model is unstable with so little data.

## Next steps

- [Multiple imputation inside a model](../regression/multiple-imputation-in-model.md)
- [Missing Values Report](missing-values-report.md)
