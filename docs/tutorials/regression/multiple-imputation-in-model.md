# Multiple imputation inside a model

> **Level:** Core · **Time:** 10–15 min ·
> **Datasets:** `nhanes` ·
> **Manual links:** [Building regression models — Missing data](../../manual/11-model-builder.md) · [Preparing and cleaning data — Multiple imputation](../../manual/10-preparing-and-cleaning-data.md)

## Goal

Compare complete-case and multiple-imputation regression for `bmi ~ age + chl` in the model builder, and understand why only predictors (not the outcome) are imputed here.

## Steps

1. On **Data**, choose **nhanes** (25 rows; missing: `bmi` 9, `hyp` 8, `chl` 10). Open **Analyze → Association & Regression → Linear Models → Linear Models (ANOVA, ANCOVA, Regression)**.
2. Set **Response (Y)** = `bmi`, **Covariates** = `age`, `chl`, **Missing data** = **Listwise deletion (complete cases)** (default). Run. Read the missing-values table, N used and model fit/coefficients.
3. Change **Missing data** to **Multiple imputation of predictors (mice), pooled**, set **Imputations (m)** = 5, **Imputation iterations** = 10, **Imputation seed** = 1 and leave **Interactions in the imputation model** on **Carry them (within groups, or compatible with the model)**. Run.
4. Read the **Imputation Model**, **Pooled Tests of Model Effects**, **Pooled Coefficients** (Rubin's rules), **Assumption Checks Across Imputations** and **Pooled Model Fit** tables; compare with complete-case.
5. Note the caution still shown for missingness, and that `bmi` is the response so rows missing `bmi` are excluded rather than imputing the outcome.

## What you should see

- Complete-case (listwise): **13 of 25** cases used, 12 excluded; `bmi` and `chl` each excluded cases. Model R² **.629** (adjusted .555), F(2,10)=**8.48, p=.007**; age B=**−5.346** (SE 1.471, p=.0046), chl B=**.0845** (SE .0227, p=.0039). Caution panel flags 36% missing `bmi` and 40% missing `chl`.
- Multiple imputation (m=5): **16 of 25** cases used; 3 had imputed `chl` values; **9 excluded** (missing response `bmi`, not imputed; the response is still used to impute `chl`). Pooled coefficients: age **−4.152** (SE 1.249, p=.0072, CI −6.916 to −1.388); chl **.0689** (SE .0224, p=.0115, CI .0191–.1187); intercept 20.835. Pooled R² **.520**; across-imputation assumption checks (Shapiro p .256, BP p .828, 0/5 flagged).
- Pooled model effects use Rubin's rules with small-sample df (age df≈10.56, chl df≈10.20), which widens intervals to reflect the extra uncertainty from imputing.
- The conclusion (age negative, chl positive) is similar, but estimates/SEs change; with n=25 both analyses are fragile.

## Common pitfalls

- Imputing the outcome and then analysing it as if observed; in this dialog, the response is not imputed and rows missing it are excluded.
- Using single mean/median replacement and ignoring between-imputation uncertainty; use MI pooling or report it as a sensitivity analysis.
- Ignoring the missingness caution: MI assumes MAR given the model variables; do sensitivity analysis for MNAR.

## Next steps

- [Multiple imputation in 5 minutes](../first-steps/multiple-imputation.md)
- [Cleaning data and handling missing values](../../course/lab06-cleaning-and-missing-data.md)
