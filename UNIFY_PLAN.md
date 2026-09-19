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
- `solvedExamples/comp/steps/*.ts` — pure `computeX(inputs)` ported verbatim from
  the SolvedExamplesPage closures, grouped by domain (parametric, anova,
  nonparametric, regression, categorical, agreement, survival, multivariate,
  tabulation), taking `Record<string,string>` CSV inputs.
- `solvedExamples/comp/registry.ts` — `STEPS_TESTS` keyed by engine test id (a thin
  id→compute table + the diagnostics map); re-exports the input types/builder.
- `solvedExamples/comp/inputs/modes.ts` — `StepsInputMode`, `StepsTestDef`,
  `WindowData`, `DiagSpec` and `buildStepsInputs` (the long→wide splitter).
- `components/StepByStepPanel.svelte` — collapsed toggle + lazy compute + render.

The **diagnostics** entries are not re-ported: `registry.ts` reuses the existing
modular `solvedExamples/diagnostics` `TEST_COMPUTE` table and only declares how to
build its `Record<string,string>` inputs from the dialog's selected columns.

Modified: `components/OutputPage.svelte` renders `<StepByStepPanel>` under each
run's result (the step-by-step lives in **Output only**). Separately, the Analyze
configuration dialog (`components/dialogs/GenericDialog.svelte`) gained a
MedCalc-style **Data / Summary-statistics** tab pair for the tests that support
summary input — see §7.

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

**Phase 1k** (this batch):

| engine id         | test                            | inputs / notes                          |
|-------------------|---------------------------------|-----------------------------------------|
| `cox_regression`  | Cox Proportional Hazards        | time, event, predictor                  |
| `hotelling_t2`    | Hotelling's T-Squared           | matrix + group (matrix-group mode)      |
| `pca`             | PCA                             | numeric matrix                          |

New **`matrix-group`** input mode builds a numeric subject × variable matrix plus
the aligned grouping labels (Hotelling's T²). Cox reproduces the engine's Breslow
partial likelihood minimised over β ∈ [−5, 5]. PCA standardises (population SD)
and eigendecomposes the covariance via Jacobi rotation — eigenvalues/variances
match `sklearn`; loading **signs may differ** (SVD sign is arbitrary).

**Phase 1l** (this batch):

| engine id                    | test                        | inputs / notes                       |
|------------------------------|-----------------------------|--------------------------------------|
| `manova`                     | MANOVA                      | matrix + group (matrix-group; all groups) |
| `tab_frequency`              | Frequency Tables            | per-column histograms (`nbins`)      |
| `tab_relative_frequency`     | Relative Frequency Tables   | per-column histograms                |
| `tab_cumulative_frequency`   | Cumulative Frequency Tables | per-column histograms                |
| `tab_proportion`             | Proportion Tables           | per-column category counts           |

New **`per-column`** / **`per-column-labels`** input modes gather each selected
column's values independently (per-column `dropna`, matching the engine — not
listwise across variables). MANOVA reproduces Wilks' Λ and the engine's Rao F
approximation. Histograms mirror `numpy.histogram` equal-width bins (last bin
closed at the max); class-interval labels use a `%g`-style formatter.

**Phase 1m** (this batch):

| engine id                    | test                        | inputs / notes                        |
|------------------------------|-----------------------------|---------------------------------------|
| `tab_distribution_summary`   | Distribution Summary        | per-column histograms + shape stats   |
| `tab_crosstab_2x2`           | 2×2 Contingency Table       | row, column (first 2 levels)          |
| `tab_crosstab_rxc`           | R×C Contingency Table       | row, column                           |
| `tab_odds_ratio`             | Odds Ratio & Relative Risk  | exposure, outcome                     |

Matched to the engine: unbiased pandas skew/kurtosis and their standard errors;
scipy `chi2_contingency` semantics (**Yates-corrected** when df = 1); Fisher's
exact two-sided p; Cramér's V; odds ratio / relative risk with log-scale 95% CIs
and attributable risk / NNT.

**Phase 1n** (this batch):

| engine id                      | test                     | inputs / notes                        |
|--------------------------------|--------------------------|---------------------------------------|
| `tab_effect_sizes`             | Effect Size Table        | group + numeric variables             |
| `tab_outliers`                 | Outlier Detection        | per-column + method/threshold         |
| `tab_regression_coefficients`  | Regression Coefficients  | dependent + predictors (y-predictors) |

New **`y-predictors`** input mode builds a dependent vector + predictor matrix
(listwise). Effect sizes use pooled SD (Cohen's d, Hedges' g, Glass's Δ, CLES,
pooled t); outliers use numpy-style linear-interpolation quartiles or population
z-scores; regression uses the normal-equations OLS with `1.96`-based CIs to match
the engine.

**Phase 1o** (this batch):

| engine id              | test                        | inputs / notes                     |
|------------------------|-----------------------------|------------------------------------|
| `sign_test_one_sample` | Sign Test (One-sample)      | univ + `theta`                     |
| `chi_square_2x2`       | Chi-Square Test (2×2)       | col1, col2 (Yates)                 |
| `stuart_maxwell`       | Stuart-Maxwell Test         | col1, col2 (paired k×k)            |
| `tab_pivot`            | Pivot Table                 | row, column, values, aggfunc       |
| `tab_multiple_testing` | Multiple Testing Correction | variables + group, corrections     |
| `tab_anova`            | One-Way ANOVA Table         | dependent, factor                  |

## 4c. Coverage summary and consciously-deferred tests

The step engine covers the analysis families that map deterministically to
selected columns. Tests with no step-by-step entry render "not yet available" in
Output (and nothing in the dialog). Remaining gaps:

- **Full ML / model fits** that would duplicate a Python library bit-for-bit:
  `hosmer_lemeshow`, `calibration`, `polynomial_regression`,
  `discriminant_analysis`, `factor_analysis`, `mixed_anova`,
  `parametric_survival`.
- **Multi-predictor diagnostics** whose frontend `diagnostics` counterparts take
  a single predictor: `breusch_pagan`, `white_test`, `cooks_distance`, `dffits`,
  `leverage`, `dfbetas`, `reset_test`, `breusch_godfrey`, `mauchly_sphericity`,
  `robust_outliers_mcd`.
- **statsmodels-specific** outputs not reproduced exactly: `posthoc`,
  `posthoc_repeated`, `tab_diagnostic_accuracy`, `tab_agreement`, `tab_posthoc`.
- **Data prep / exploration** (`prep_*`, `explore_*`) are not analyses and are
  out of scope.

**Best-effort coverage** (step-by-step available, but not engine-numeric-matched
because the test is stochastic or uses a different algorithm):
`permutation_test`, `permutation_manova`, `cluster_analysis`, `cmh_test`,
`two_sample_proportion`. These were the monolith-only solvers, ported in Phase 1p
(§8).

## 5. Correctness contract

The toggle must reproduce the **same numbers** the Analyze statistic shows for
the same selection. That holds because both consume the same source columns.

## 5b. Verification (acceptance gates)

- `solvedExamples/__tests__/comp.test.ts` — unit coverage of the splitter and the
  solvers' final values (worked numeric examples per family).
- `solvedExamples/__tests__/stepRegistry.test.ts` — registry guards (valid modes,
  callable computes, snake_case ids) **plus one end-to-end run through
  `buildStepsInputs` → `compute` for every input mode** (univ, two/multi-group,
  paired, correlation, biserial, wide-groups, matrix(-labels/-group),
  per-column(-labels), y-predictors, labelCols, mapped cols/pairs, diag, Cox).
- `components/__tests__/StepByStepPanel.test.ts` — server-renders the panel to
  assert it mounts and takes the correct branch (toggle vs "not yet available"),
  keyed by test id.
- `npm run build` — production build succeeds.
- Engine: `engine/tests_auto` green; the earlier `success`-shadowing fix in
  `engine/tests/categorical.py` is covered.

## 6. Deferred / follow-ups

- **`SolvedExamplesPage` retired** — *done* (§8). Its summary-input playground is
  replaced by the Analyze dialog's Summary tab; its solvers are the shared
  `comp/steps/*.ts`. The 5 monolith-only solvers were ported; the two
  non-portable ones (`hosmer_lemeshow` decile input, `factor_analysis` stub) were
  dropped. `catalog.ts`, `registry.ts`, `defaults.ts`, `catalogBridge.ts` and the
  page/tests are deleted; the `"solved"` nav entry is removed.
- **Engine-side summary stats** — *done*. The 5 summary runs now POST to the
  engine's `solved-examples` endpoint (`/api/solved-examples/compute`) and convert
  its response to Output blocks, so their numbers come from Python rather than the
  frontend solvers. See §7.
- **Multi-predictor diagnostics**: extend the frontend `diagnostics` compute fns
  to k predictors to unlock the 10 blocked tests.
- **Grouped/renamed solvers** — *done*. The flat `comp/solvers.ts`…`solvers16.ts`
  files were regrouped by domain into `comp/steps/` and deleted:
  `parametric.ts` (t/z/Welch/paired/Yuen/F/TOST/ANCOVA/PI/non-inferiority),
  `nonparametric.ts` (Mann-Whitney/Wilcoxon/KS/Brunner-Munzel/sign/χ²-related
  paired/McNemar/Cochran-Q/runs/permutation/CMH), `anova.ts` (one-way/Kruskal/
  Welch/Mood/Jonckheere/Friedman/RM/Page/two-way), `regression.ts` (correlations/
  SLR/MLR/logistic/Poisson/NB/ordinal/multinomial), `categorical.ts` (χ²/G²/
  Fisher/Barnard/Boschloo/proportion/GOF/LR/2×2/Stuart-Maxwell/two-prop),
  `agreement.ts` (κ/AC1/ICC/weighted-κ/sens-spec/ROC/Krippendorff/Fleiss/
  intra-rater/SEM-MDC/Bland-Altman), `survival.ts` (log-rank/KM/Cox),
  `multivariate.ts` (MANOVA/Hotelling/PCA/permutation-MANOVA/k-means), and
  `tabulation.ts`. `registry.ts` and the tests now import from `steps/*`.
- **Registry split** — *done*. `buildStepsInputs`/`WindowData`/`DiagSpec`/
  `StepsTestDef`/`StepsInputMode` moved to `comp/inputs/modes.ts`; `registry.ts` is
  now the thin id→compute table (plus the diagnostics map) and re-exports the
  input types/builder so existing import sites are unchanged.
- **Paired long-form**: `paired_ttest` in Analyze is already wide (two selected
  columns), so no id/time mapping is required.

## 7. Summary-statistics tab (MedCalc-style)

The Analyze dialog can run a test **on the loaded dataset** or **on summary
input** (mean/SD/n), for the tests that support it. This is exposed as a
**Data / Summary statistics** tab pair inside `GenericDialog`.

- **Scope**: `one_sample_ttest`, `one_sample_z_test`, `independent_ttest`,
  `welch_ttest`, `paired_ttest`. Other tests keep the single dataset form.
- **Execution**: engine-backed. The Summary tab's *Run analysis* maps the dialog
  fields to the engine's parameter names (`summarySpecs.ts` `toEngineParams`), calls
  `POST /api/solved-examples/compute` (`engine/solved_examples.py`), and converts the
  response into a synthesized `RunEntry` via `engineExampleToResult`, so the result
  appears on the **Output** page like any engine run (blocks = info callout +
  results table + engine tables + one text block per step). No frontend math.
- **Step-by-step**: the run already carries the engine steps as blocks, so
  `OutputPage` only renders `StepByStepPanel` when `result.dataset_id` is set
  (dataset runs); summary runs don't get the duplicate/broken toggle.
- **Remaining migration**: dataset-run step-by-step still computes in the frontend
  (`StepByStepPanel` → `comp/steps/*`). Moving those families to the engine means
  porting each `comp/steps/*.ts` module to Python and returning steps from
  `/api/analyze` (or extending the solved-examples endpoint to accept raw columns),
  then deleting the frontend solver as each family lands.

## 8. Retiring SolvedExamplesPage (Phase 1p)

The standalone Step-by-Step page is retired in favour of the shared engine and the
Analyze dialog.

Before deleting, the monolith-only solvers (no shared twin) were ported and
registered, so nothing is lost (now folded into `comp/steps/*.ts`):

| engine id                | solver                | inputs                          |
|--------------------------|-----------------------|---------------------------------|
| `two_sample_proportion`  | `computeTwoPropC`     | dv + group (+ success, group1/2)|
| `cmh_test`               | `computeCMHC`         | outcome, exposure, strata       |
| `permutation_test`       | `computePermutationC` | dv + group (+ `n_perm`)         |
| `permutation_manova`     | `computePermMANOVAC`  | variables + group               |
| `cluster_analysis`       | `computeClusterC`     | variables (+ `k`)               |

**Dropped** (not portable): `hosmer_lemeshow` (the monolith takes pre-computed
deciles, not the engine's dv+predictors) and `factor_analysis` (the monolith is a
hardcoded stub with fake eigenvalues).

**Deleted** with the page: `SolvedExamplesPage.svelte`, `catalog.ts`,
`registry.ts`, `defaults.ts`, `catalogBridge.ts`, `catalog.test.ts`,
`catalogBridge.test.ts`; the `"solved"` entry in `App.svelte` nav/route and the
`Page` union member.

**Kept** (still shared): `solvedExamples/math.ts`, `types.ts`, the entire
`diagnostics/` module, and all `comp/*`.

**Caveat**: the five ported solvers are best-effort — stochastic (fixed seed) or a
different algorithm than the engine — so their step-by-step numbers are not
guaranteed to equal the engine's. They are a deliberate exception to §5.

## 9. Backend migration

Goal: the engine owns step generation, the frontend only renders it.

- **Done — summary runs**: the 5 summary tests call
  `POST /api/solved-examples/compute` (`engine/solved_examples.py`) and the frontend
  converts the response to Output blocks (`summarySpecs.ts`). The endpoint already
  accepted summary statistics for these tests, so no Python change was needed; the
  engine test `tests_auto/test_api_app.py::test_solved_examples_summary_shapes`
  guards the five param shapes.
- **Contract** — *done*. The engine `Result` now carries an optional
  `steps: Step[]` (`num`/`title`/`formula?`/`subresult?`/`table?`, raw LaTeX),
  added to `engine/results.py` (`step()` helper + `result(steps=...)`),
  `shared/result.schema.json`, and regenerated into `frontend/src/lib/result-contract.ts`
  via `npm run schema:types`. `/api/analyze` runs therefore carry their derivation
  directly, with no dataset re-fetch.
- **Done — parametric batch (t-tests)**: the engine emits steps for
  `one_sample_ttest`, `one_sample_z_test`, `independent_ttest`, `welch_ttest`,
  `f_test_variances`, `paired_ttest`, built from each test's own computed stats
  (so the derivation matches the reported numbers).
- **Done — anova family**: the engine emits steps for `one_way_anova`,
  `welch_anova`, `two_way_anova`, `repeated_measures_anova`, `kruskal_wallis`,
  `friedman`, `moods_median`, `jonckheere_terpstra`, `page_test` (spanning
  `tests/parametric.py` and `tests/nonparametric.py`). Guarded by
  `tests_auto/test_result_contract.py::test_results_carry_engine_steps`.
- **Done — nonparametric family**: `mann_whitney`, `one_sample_wilcoxon`,
  `sign_test_one_sample`, `wilcoxon_paired`, `sign_test_paired`, `brunner_munzel`,
  `two_sample_ks`, `mann_kendall`, `permutation_test`, `runs_test`, `mcnemar_test`,
  `cochrans_q`, `cmh_test` (`tests/nonparametric.py`, `tests/misc.py`,
  `tests/categorical.py`). Also fixed a latent CMH bug — `StratifiedTable` now gets
  the required `(2, 2, k)` layout (verified against a hand-computed statistic).
- **Done — regression family**: `pearson_correlation`, `spearman_correlation`,
  `kendall_tau_b`, `point_biserial`, `logistic_regression`,
  `simple_linear_regression`, `multiple_linear_regression`, `multinomial_logistic`,
  `ordinal_logistic`, `poisson_regression`, `negative_binomial_regression`
  (`tests/regression.py`).
- **Done — categorical family**: `one_sample_proportion`, `binomial_test`,
  `chi_square_gof`, `poisson_gof`, `chi_square_2x2`, `chi_square_independence`,
  `fisher_exact_test`, `barnard_exact_test`, `boschloo_exact_test`,
  `two_sample_proportion`, `g_test_gof`, `stuart_maxwell`,
  `likelihood_ratio` (`tests/categorical.py`, `tests/misc.py`).
- **Done — agreement family**: `cohens_kappa`, `gwets_ac1`, `icc`, `weighted_kappa`,
  `bland_altman`, `krippendorff_alpha`, `fleiss_kappa`, `sem_mdc`,
  `intra_rater_reliability`, plus `sensitivity_specificity` / `roc_curve`
  (`tests/agreement.py`, `tests/misc.py`).
- **Done — survival family**: `kaplan_meier`, `log_rank`, `cox_regression`
  (`tests/misc.py`, `tests/regression.py`).
- **Done — multivariate family**: `pca`, `hotelling_t2`, `manova`,
  `permutation_manova`, `cluster_analysis` (`tests/misc.py`,
  `tests/parametric.py`, `tests/nonparametric.py`).
- **Done — parametric extras**: `yuen_ttest`, `tost_equivalence`, `ancova`,
  `prediction_interval`, `non_inferiority` (`tests/parametric.py`).
- **Done — tabulation family**: all `tab_*` tests (`tests/tabulation.py`). Also
  fixed the column `type` drift (`"text"`/`"number"` → `"str"`/`"float"`) so
  tabulation results validate against `shared/result.schema.json`.
- All batches are guarded by
  `tests_auto/test_result_contract.py::test_results_carry_engine_steps` and
  `tests_auto/test_steps_families.py` (65 + 38 cases).
- **Done — assumptions diagnostics**: every `tests/diagnostics.py` function now emits
  steps; guarded by `tests_auto/test_diagnostics_steps.py` (29 cases). Also fixed the
  column `type` drift there where present.
- **Done — frontend solver retirement (complete)**: deleted the nine
  `comp/steps/*.ts` modules, `comp/util.ts`, then `comp/registry.ts`,
  `comp/inputs/`, `comp/types.ts`, `solvedExamples/types.ts`, `solvedExamples/math.ts`
  and the whole `solvedExamples/diagnostics/` module. `StepByStepPanel.svelte` now
  renders `entry.result.steps` only (raw LaTeX wrapped in `$$…$$`); `OutputPage`
  renders it whenever the run carries steps. The `solvedExamples/` tree is down to
  `comp/summarySpecs.ts` (the summary-input mapper). Frontend tests:
  `summarySpecs.test.ts` + `StepByStepPanel.test.ts`.
- **Status**: the engine owns step generation for **every** Analyze test; the
  frontend no longer computes any statistical derivation.
