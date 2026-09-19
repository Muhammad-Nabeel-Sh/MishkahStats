# Unify Step-by-Step Solving into Analyze

Goal: let a user who is already configuring a test in **Analyze** view the same
step-by-step derivation the Solved Examples module produces — without re-typing
raw data — derived from the columns they already selected.

## 1. Verified architecture (what actually exists)

- `AnalyzePage.svelte` — a searchable grid of test buttons. Clicking one opens a
  modal that mounts `GenericDialog`. There is **no result card in Analyze**: the
  dialog submits to the engine and navigates to the **Output** page.
- `components/dialogs/GenericDialog.svelte` — a spec-driven form. It receives
  `test: TestInfo` (id, name, `spec`) and `datasetId`, collects `params`, and
  `submitJob`s to the backend. `params` holds the selected columns, e.g.
  `dv`, `group`, `group1`, `group2` (for `independent_ttest`) or `dv1`/`dv2`
  (for `paired_ttest`).
- Engine specs (`engine/analyzer.py`) already name the columns we need:
  `DV_ROLE = "dv"`, `GROUP_ROLE = "group"`; paired tests use `dv1`/`dv2`.
- `SolvedExamplesPage.svelte` (6.6k lines) — the monolith. Its `computeX()`
  functions are **closures over local `$state`** (raw CSV textareas), so they are
  **not reusable** outside that component.
- `solvedExamples/diagnostics/` — the **already-modular** pattern:
  `TEST_COMPUTE: Record<name, (inputs: Record<string,string>) => ProduceResult>`,
  `ProduceResult = { steps, summary, summaryCsv, summaryCsvFilename }`. This is
  the contract the unification reuses.
- `solvedExamples/math.ts` — all numeric helpers (`parseNums`, `tCDF`, `fCDF`,
  `chi2CDF`, `normalCDF`, `rankdata`, `fmt`, `fmt6`, `f`, `toCsv`…).

## 2. Design (corrected)

The step-by-step solvers are **pure frontend** computations over numeric data.
They do not need the backend. The result of an Analyze run is shown in the
**Output** page (`runs` store), so the step-by-step toggle is rendered there —
**inside each run, under its result** — exactly where the result card lives.

```
GenericDialog.svelte  ─► submitJob ─► runs store ─► OutputPage.svelte
   spec form → params                                    └─ result blocks
   { dv, group, group1, group2, mu, … }                     └─ StepByStepPanel (collapsed)
                                                                 ├─ getWindow(entry.datasetId)  → column data
                                                                 ├─ buildStepsInputs(mode, data, entry.params)
                                                                 │     · univ        : x = dv column
                                                                 │     · two-group   : x1/x2 = dv split by group1/group2
                                                                 │     · multi-group : groups = dv split by every level
                                                                 │     · paired      : x1/x2 = dv1/dv2 column, row-wise
                                                                 └─ STEPS_TESTS[entry.testId].compute(inputs)
                                                                       → render steps (RichText / InlineText)
```

Each `RunEntry` already carries `datasetId`, `testId` and `params`, so the panel
needs no new state — it reads the stored selection and the live dataset.

The panel is keyed by the engine **test id** (stable), not the display name
(names differ between the engine and the solvedExamples catalog, e.g.
`welch_ttest` is "Welch's t-test (Unequal Variances)" in the engine but
"Welch's t-test (Independent, Unequal Variances)" in the catalog).

## 3. New files

- `solvedExamples/comp/types.ts` — `ProduceResult` (reuses `Step`/`SummaryTable`).
- `solvedExamples/comp/util.ts` — shared helpers (`mean`, `sd`, `parseGroups`…).
- `solvedExamples/comp/solvers.ts`, `solvers2.ts`, `solvers3.ts` — pure
  `computeX(inputs)` ported verbatim from the SolvedExamplesPage closures, taking
  `Record<string,string>` CSV inputs.
- `solvedExamples/comp/registry.ts` — `STEPS_TESTS` keyed by engine test id +
  `StepsInputMode` + `buildStepsInputs` (the long→wide splitter + diagnostics map).
- `components/StepByStepPanel.svelte` — collapsed toggle + lazy compute + render.

The **diagnostics** entries are not re-ported: `registry.ts` reuses the existing
modular `solvedExamples/diagnostics` `TEST_COMPUTE` table and only declares how to
build its `Record<string,string>` inputs from the dialog's selected columns.

Modified: `components/OutputPage.svelte` renders `<StepByStepPanel>` under each
run's result. `GenericDialog` is **not** touched.

## 4. Coverage

**Phase 1a** (initial landing):

| engine id           | test                         | mode        |
|---------------------|------------------------------|-------------|
| `one_sample_ttest`  | One-sample t-test            | univ        |
| `one_sample_z_test` | One-sample z-test            | univ        |
| `independent_ttest` | Student's t-test (Independent)| two-group  |
| `welch_ttest`       | Welch's t-test               | two-group   |
| `mann_whitney`      | Mann-Whitney U Test          | two-group   |
| `paired_ttest`      | Paired t-test                | paired      |
| `one_way_anova`     | One-way ANOVA                | multi-group |
| `kruskal_wallis`    | Kruskal-Wallis Test          | multi-group |

**Phase 1b** (this batch):

| engine id              | test                              | mode        |
|------------------------|-----------------------------------|-------------|
| `one_sample_wilcoxon`  | One-sample Wilcoxon Signed-Rank   | univ        |
| `yuen_ttest`           | Yuen's Trimmed t-test             | two-group   |
| `f_test_variances`     | F-Test for Two Variances          | two-group   |
| `brunner_munzel`       | Brunner-Munzel Test               | two-group   |
| `two_sample_ks`        | Two-Sample Kolmogorov-Smirnov     | two-group   |
| `tost_equivalence`     | Equivalence Test (TOST)           | two-group   |
| `welch_anova`          | One-way Welch ANOVA               | multi-group |
| `moods_median`         | Mood's Median Test                | multi-group |
| `jonckheere_terpstra`  | Jonckheere-Terpstra Test          | multi-group |
| `pearson_correlation`  | Pearson Correlation               | correlation |
| `spearman_correlation` | Spearman Rank Correlation         | correlation |
| `kendall_tau_b`        | Kendall's Tau-b                   | correlation |
| `point_biserial`       | Point-Biserial Correlation        | biserial    |

Tests without an entry render a subtle "step-by-step not yet available" note.

**Phase 1c** (this batch):

| engine id                | test                            | mode / source            |
|--------------------------|---------------------------------|--------------------------|
| `mann_kendall`           | Mann-Kendall Trend Test         | univ                     |
| `simple_linear_regression`| Simple Linear Regression       | correlation (dv,predictor)|
| `shapiro_wilk`, `ks_normality`, `anderson_darling`, `jarque_bera`, `dagostino` | normality | diag (x=dv) |
| `levene_test`, `bartlett_test`, `fligner_killeen`, `brown_forsythe`, `cochran_c` | homogeneity | diag (x=dv, g=group) |
| `rainbow_test`, `durbin_watson`, `chow_test` | regression residuals | diag (y=dv, x=predictor) |
| `grubbs`, `rosner`, `iqr_outliers` | outliers          | diag (x=dv)              |
| `vif`, `condition_index`, `tolerance` | multicollinearity | diag (2 predictors)  |
| `mahalanobis`, `mardia`, `bartlett_sphericity` | multivariate | diag (2 variables)   |
| `chi2_variance`          | variance                        | diag (x=dv, σ₀)          |
| `ljung_box`, `von_neumann`, `kpss`, `adf`, `pettitt`, `transformation_explorer` | time series | diag (x=dv) |

The diagnostics family is wired through the existing `solvedExamples/diagnostics`
`TEST_COMPUTE` module. Pair-based diagnostics require **exactly two** selected
columns (the diagnostics functions take two); more than two throws a clear error
rather than silently using a subset.

**Phase 1d** (this batch):

| engine id                   | test                         | mode         |
|-----------------------------|------------------------------|--------------|
| `sign_test_paired`          | Sign Test (Paired)           | paired       |
| `wilcoxon_paired`           | Wilcoxon Signed-Rank (paired)| paired       |
| `mcnemar_test`              | McNemar's Test               | paired       |
| `friedman`                  | Friedman Test                | wide-groups  |
| `repeated_measures_anova`   | Repeated Measures ANOVA      | wide-groups  |
| `page_test`                 | Page Test                    | wide-groups  |
| `cochrans_q`                | Cochran's Q Test             | matrix       |
| `runs_test`                 | Runs Test for Randomness     | univ         |

New modes:
- **`wide-groups`** — repeated-measures: every selected column is a condition,
  aligned by row with **listwise deletion** (a row missing any selected value is
  dropped across all conditions, preserving the pairing).
- **`matrix`** — one row per subject; selected columns become a comma-joined row,
  rows joined by `;` (Cochran's Q).

**Phase 1e** (this batch):

| engine id                      | test                             | inputs (mapped columns)  |
|--------------------------------|----------------------------------|--------------------------|
| `logistic_regression`          | Logistic Regression              | y=dv, x=predictor        |
| `poisson_regression`           | Poisson Regression               | y=dv, x=predictor        |
| `negative_binomial_regression` | Negative Binomial Regression     | y=dv, x=predictor        |
| `ordinal_logistic`             | Ordinal Logistic Regression      | y=dv, x=predictor        |
| `multinomial_logistic`         | Multinomial Logistic Regression  | y=dv, x=predictor        |
| `multiple_linear_regression`   | Multiple Linear Regression       | y=dv, x1/x2=predictors   |
| `bland_altman`                 | Bland-Altman Analysis            | x1=col1, x2=col2         |

A general **`mapped`** input mode was added: `cols` maps solver input keys to
engine params holding a single column, `pairs` takes exactly two columns from a
multi-select, `opts` passes scalars. All mapped columns are aligned with
**listwise deletion** (a row missing any referenced value is dropped everywhere),
so paired/regression inputs never desynchronise. The diagnostics entries now use
the same generic builder.

**Phase 1f** (this batch):

| engine id                      | test                          | mode                       |
|--------------------------------|-------------------------------|----------------------------|
| `chi_square_independence`      | Chi-Square Test of Independence | labelCols (col1, col2)   |
| `fisher_exact_test`            | Fisher's Exact Test           | labelCols (col1, col2)     |
| `barnard_exact_test`           | Barnard's Exact Test          | labelCols (col1, col2)     |
| `boschloo_exact_test`          | Boschloo's Exact Test         | labelCols (col1, col2)     |
| `cohens_kappa`                 | Cohen's Kappa                 | labelCols (col1, col2)     |
| `gwets_ac1`                    | Gwet's AC1                    | labelCols (col1, col2)     |
| `icc`                          | Intraclass Correlation (ICC)  | matrix (subjects × raters) |

A **`labelCols`** input mode extracts raw category labels (not numeric values)
with listwise deletion, so tests over categorical columns build the contingency /
confusion table exactly from the selected data. The 2×2 tests require exactly two
categories; the chi-square test accepts r × c.

**Phase 1g** (this batch):

| engine id              | test                          | inputs                          |
|------------------------|-------------------------------|---------------------------------|
| `one_sample_proportion`| One-sample Proportion Test    | label dv + success level, p₀    |
| `binomial_test`        | Binomial Test (Exact)         | label dv + success level, p₀    |
| `chi_square_gof`       | Chi-Square GOF                | label dv (uniform expected)     |
| `multinomial_test`     | Multinomial Test              | label dv (uniform expected)     |
| `g_test_gof`           | Goodness-of-Fit G-Test        | label dv (uniform expected)     |
| `poisson_gof`          | Poisson Goodness-of-Fit       | numeric count dv (pooled bins)  |

The proportion tests use the **exact** binomial p-value (probability-ordered
two-sided), matching the engine's `scipy.stats.binomtest`. The GOF family uses a
uniform expected distribution; the Poisson GOF ports the engine's bin-pooling
procedure. Inputs cross-checked against `engine/tests/categorical.py`.

**Phase 1h** (this batch):

| engine id                | test                          | inputs (label/num cols)        |
|--------------------------|-------------------------------|--------------------------------|
| `weighted_kappa`         | Weighted Kappa                | col1, col2 (quadratic weights) |
| `sensitivity_specificity`| Sensitivity & Specificity     | col1 (actual), col2 (predicted)|
| `roc_curve`              | ROC Curve Analysis            | dv (binary), score (continuous)|
| `log_rank`               | Log-Rank Test                 | time, event, group             |
| `kaplan_meier`           | Kaplan-Meier Survival         | time, event, group             |
| `ancova`                 | ANCOVA                        | dv, group, covariate           |

All six were matched against the engine implementations (`engine/tests/misc.py`,
`agreement.py`, `parametric.py`): weighted kappa uses the engine's **quadratic
similarity** weights (different from the legacy monolith), the confusion matrix
treats the second sorted level as positive, ROC replicates
`sklearn.metrics.roc_curve` + trapezoidal AUC, and ANCOVA reproduces the Type II
group F. Survival inputs resolve `group1`/`group2` exactly like the engine.

**Phase 1i** (this batch):

| engine id            | test                       | inputs / notes                          |
|----------------------|----------------------------|-----------------------------------------|
| `likelihood_ratio`   | Likelihood Ratio Analysis  | col1, col2 (2×2; Se/Sp/LR±)             |
| `krippendorff_alpha` | Krippendorff's Alpha       | rater matrix (matrix-labels), level opt |
| `fleiss_kappa`       | Fleiss' Kappa              | rater matrix (matrix-labels, 3+ raters) |
| `two_way_anova`      | Two-way ANOVA              | dv, factor_a, factor_b (balanced design)|

New **`matrix-labels`** input mode builds a subject × rater matrix of raw
category labels (listwise deletion) for Fleiss/Krippendorff. Codes are assigned
in **first-appearance order** to mirror `pd.factorize` (matters for ordinal/
interval Krippendorff). Two-way ANOVA reproduces the balanced Type II = classic
SS decomposition and **rejects unbalanced designs** rather than mislead.

**Phase 1j** (this batch):

| engine id                   | test                          | inputs                          |
|-----------------------------|-------------------------------|---------------------------------|
| `intra_rater_reliability`   | Intra-Rater Reliability       | col1 (test), col2 (retest)      |
| `sem_mdc`                   | SEM & MDC                     | matrix (subjects × measurements)|
| `prediction_interval`       | Prediction Interval           | dv (y), x_col (predictor)       |
| `non_inferiority`           | Non-Inferiority Test          | dv, group (+ margin, g1/g2)     |

Matched to the engine (`agreement.py`, `parametric.py`): test-retest uses Pearson
r + paired-t bias + Bland-Altman LoA; SEM/MDC uses the pooled-SD /
`MDC = 1.96·√2·SEM` formulation; the prediction interval is the OLS interval
`ŷ ± t·√(MSE(1 + 1/n + (x−x̄)²/Sxx))`; non-inferiority uses the pooled two-sample
t with the one-sided margin test.

## 5. Correctness contract

The toggle must reproduce the **same numbers** the Analyze statistic shows for
the same selection. That holds because both consume the same source columns; the
acceptance check is: run a test in Analyze, expand the toggle, and assert the
solver's final value equals the analyze statistic (unit-tested in
`solvedExamples/__tests__/comp.test.ts` for the math; manual spot-check for the
wiring).

## 6. Deferred / follow-ups

- **Refactor the monolith**: once the comp engine is trusted, `SolvedExamplesPage`
  can dispatch through `STEPS_TESTS` instead of its local closures, removing
  duplication. Not done here (risk isolation).
- **More tests**: remaining tests whose solver only needs a univariate column, a
  dv×group split, or two paired columns are mechanical — add a solver + a
  `STEPS_TESTS` row.
- **Paired long-form**: `paired_ttest` in Analyze is already wide (two selected
  columns), so no id/time mapping is required. A long-form pairing mode (id +
  condition columns) is only needed if a long-form paired test is added.
- **`SolvedExamplesPage` cleanup**: keep as the standalone catalog/playground.
