# Step-by-Step Solving in Analyze — Current State

> **Status as of 2026-10-09:** Accurate; this is a maintained architecture note.
> The engine emits `steps` for every analysis and the frontend solvers are gone.
> Registry: **245 analyses**; engine tests: **386 pass**. Remaining `svelte-check`
> errors are pre-existing and unrelated to the step-by-step path.

The goal: when a user runs a test in **Analyze**, the Output page can show the
step-by-step derivation of that exact result, computed from the same data, without
re-typing inputs and without a second implementation drifting from the real one.

This document describes the **current** architecture and the remaining work. It
replaces the earlier Phase 1a–1p log (that migration is finished).

## 1. Architecture (engine owns the math)

```
GenericDialog ─► analyze/submitJob ─► engine test fn ─► Result{blocks, steps}
                                        │                      │
                                        └── data + numbers ────┘
                                                               ▼
                                              OutputPage ─► StepByStepPanel
```

- Every engine test function returns a `Result` that now carries an optional
  **`steps`** array (see §2). The steps are built from the *same* local variables the
  function used for its tables, so the derivation cannot drift from the reported
  numbers.
- `OutputPage` renders `<StepByStepPanel steps={entry.result.steps} />` whenever a
  run carries steps; otherwise the panel shows "not yet available".
- The frontend performs **no statistical computation**. `StepByStepPanel` only
  formats the engine's raw LaTeX (wrapping it in `$$…$$`) and renders tables.

## 2. Result contract

`engine/results.py`:
```python
def step(num, title, formula=None, subresult=None, table=None) -> dict
def result(test_id, title, blocks, dataset_id=None, citations=None, steps=None) -> dict
```
- `formula` is **raw LaTeX** (no `$`); the frontend wraps it.
- `step.table` is `{"columns": [str], "data": [[...]]}`.
- `steps` is optional; `shared/result.schema.json` defines it and
  `frontend/src/lib/result-contract.ts` is generated from that schema via
  `npm run schema:types` (in `frontend/`).

## 3. Coverage

The engine emits steps for **every test that previously had step-by-step**, plus
the full numeric families. The engine's problem-specific tests live in
`engine/tests/*.py`:

| module | step coverage |
|--------|---------------|
| `parametric.py` | t/z/Welch/paired/Yuen/F/TOST/ANCOVA/PI/non-inferiority, one-/two-way/Welch/RM ANOVA, ANCOVA, MANOVA, Hotelling |
| `nonparametric.py` | Mann-Whitney, Wilcoxon (1- & paired), sign (1- & paired), KS, Brunner-Munzel, Kruskal, Friedman, Mood, Jonckheere, Page, McNemar, Cochran-Q, CMH, runs, Mann-Kendall, permutation test/MANOVA |
| `categorical.py` | χ²/G²/Fisher/Barnard/Boschloo/independence, proportion (1- & 2-sample), binomial, GOF (χ²/G/poisson/multinomial), Stuart-Maxwell |
| `regression.py` | Pearson/Spearman/Kendall/point-biserial, SLR/MLR/logistic/Poisson/NB/ordinal/multinomial, Cox |
| `agreement.py` | κ/AC1/ICC/weighted-κ/Krippendorff/Fleiss/intra-rater/SEM-MDC/Bland-Altman |
| `method_compare.py` | Passing-Bablok, Deming regression, Lin's concordance correlation |
| `quality.py` | SPC control charts (X̄-R/S, I-MR, p/np/c/u, EWMA, CUSUM), capability, Gage R&R, factorial/RSM, Pareto |
| `misc.py` | sensitivity/specificity, ROC, log-rank, Kaplan-Meier, PCA, k-means |
| `tabulation.py` | all `tab_*` tables |
| `diagnostics.py` | all assumptions diagnostics (normality, homogeneity, residuals, outliers, collinearity, sphericity, time-series, influence) |

**All registered analysis tests now emit steps** (including `mixed_anova`,
`polynomial_regression`, `calibration`, `hosmer_lemeshow`,
`hierarchical_clustering`, `discriminant_analysis`, `bootstrap_ci`,
`parametric_survival`, `tab_diagnostic_accuracy`, `tab_agreement`, `tab_posthoc`).

**Out of scope** (not derivations): most `explore_*` (Explore page; note
`explore_summary` and `explore_summary_by_group` now emit step-by-step too), `prep_*`
/ `_apply_prep` (preparation operations), `factor_analysis` (retired stub),
`run_posthoc` (helper; the clickable `tab_posthoc` test does emit steps). This is
enforced by `tests_auto/test_steps_source.py`, which AST-checks that every other
`result(...)`-returning function passes `steps=`.

## 4. Correctness contract

For the same selection, the step-by-step numbers equal the values the Analyze
result shows, because both come from the same engine function invocation. The only
exceptions are tests whose engine implementation is itself stochastic or uses a
library with no closed form; none are step-enabled today.

## 5. Verification

- Engine: `engine\.venv\Scripts\python.exe -m pytest tests_auto -q`
  - `test_result_contract.py::test_results_carry_engine_steps` — schema + sequential
    steps for the parametric/anova/nonparametric/regression/categorical families.
  - `test_steps_families.py` — agreement / survival / multivariate / tabulation /
    parametric extras.
  - `test_diagnostics_steps.py` — assumptions diagnostics.
  - `test_result_contract.py` also validates every payload against
    `shared/result.schema.json`.
- Frontend: `npx vitest run`, `npx svelte-check --tsconfig ./tsconfig.json
  --threshold error`, `npm run build` (all from `frontend/`).
- Known pre-existing `svelte-check` errors: 36, in `api.ts` (`EpiResult`),
  `DistributionsPage.svelte`, `GlossaryPage.svelte`, `MetaAnalysisPage.svelte`,
  `ReportingPage.svelte`, `TabulationPage.svelte`, `TestCatalogPage.svelte`; none
  relate to the step-by-step path.

## 6. Summary-statistics input

The Analyze dialog can run these tests from summary inputs via a **Data / Summary
statistics** tab pair:

| test | inputs |
|------|--------|
| `one_sample_ttest`, `one_sample_z_test` | mean, SD, n, μ₀ (+ σ for z) |
| `independent_ttest`, `welch_ttest` | n/mean/SD per group |
| `paired_ttest` | mean/SD of differences, n |
| `f_test_variances` | n, SD per group |
| `tost_equivalence`, `non_inferiority` | n/mean/SD per group (+ margin) |
| `one_way_anova`, `welch_anova` | `n, mean, SD; …` per group |
| `bartlett_test`, `cochran_c` | `n, mean, SD; …` per group (Cochran's C requires equal n) |
| `pearson_correlation` | correlation r, n |
| `simple_linear_regression` | x̄, sₓ, ȳ, s_y, r, n |
| `two_way_anova` | cells: `A, B, n, mean, SD; …` |
| `one_sample_proportion`, `binomial_test` | n, successes k, p₀ |
| `two_sample_proportion` | n and successes per group |
| `chi_square_gof`, `g_test_gof`, `multinomial_test`, `poisson_gof` | observed counts/frequencies (comma-separated) |
| `sign_test_one_sample`, `sign_test_paired` | positive/negative sign counts |
| `chi2_variance` | n, sample SD, hypothesized σ₀ |
| `chi_square_2x2`, `chi_square_independence`, `fisher_exact_test`, `barnard_exact_test`, `boschloo_exact_test`, `likelihood_ratio`, `mcnemar_test`, `cohens_kappa`, `weighted_kappa`, `gwets_ac1`, `sensitivity_specificity`, `stuart_maxwell`, `tab_crosstab_2x2`, `tab_crosstab_rxc`, `tab_odds_ratio`, `tab_agreement`, `tab_diagnostic_accuracy` | contingency table: rows split by `;`, cells by `,` |
| `cmh_test` | strata: 2×2 tables separated by `\|` |
| `cochrans_q` | subjects × conditions (0/1 rows) |
| `tab_anova`, `tab_effect_sizes` | group summaries / two-group moments |

Implementation:
- The capability list is a **single source of truth**: `shared/summary_tests.json`,
  loaded by `engine/summary_input.py` (`SUPPORTED`) and asserted against the frontend
  `SUMMARY_TESTS` by tests on both sides. The engine also exposes `summary: true/false`
  per test via `/api/tests`; the dialog shows the Summary tab only then.
- `solvedExamples/comp/summarySpecs.ts` declares the fields, `toEngineParams`,
  `validate`, and `note` (caution for synthesized inputs).
- `POST /api/summary/compute` (`SummaryRequest`) calls
  `engine/summary_input.py::compute_summary`, which **synthesizes a dataset whose
  sample moments / category counts match the requested statistics exactly** and runs
  the ordinary engine test function (`TEST_REGISTRY`). The numbers, tables, and
  `steps` therefore come from the same code as a dataset run. Results are cached in
  memory (keyed by test id + params), matching `/api/analyze` caching.
- The result is a normal `Result` (`dataset_id: null`, `steps` populated), so summary
  runs render through the same `StepByStepPanel` path as everything else.

Notes:
- `n >= 2`; the synthesized column is `mean + sd·z` (`z` = standardized `1..n`),
  giving the exact requested mean and sample SD.
- `pearson_correlation` synthesizes an orthogonal pair with the exact requested
  sample correlation; `two_sample_proportion` synthesizes count-labelled columns.
- Text inputs: `groups` = `n, mean, SD; n, mean, SD; …`; `counts` = comma-separated
  integers; `table` = rows split by `;` with cells by `,`.
- Tests that need raw observations cannot be summary inputs and remain dataset-only:
  Mann-Whitney, Wilcoxon (one-sample/paired), Kruskal-Wallis, Friedman, Mood,
  Jonckheere, Page, Kolmogorov-Smirnov, Brunner-Munzel, runs, Mann-Kendall,
  permutation, Yuen; plus the model/time-series diagnostics that need the actual
  data (normality, regression residual, time-series, influence, VIF, ROC, survival,
  clustering/discriminant, ICC/Krippendorff/Fleiss, etc.).
- `one_sample_z_test` also takes a sample-SD field for display (defaults to σ).
- `paired_ttest` takes only the summary of the differences; the pairing is synthetic,
  so the incidental correlation/boxplot are not meaningful.

Summary results have `dataset_id: null` (correct — no dataset).

## 7. History (short)

The step-by-step logic originally lived in a standalone `SolvedExamplesPage`
monolith, then in `solvedExamples/comp/steps/*.ts` computed in the browser. It was
regrouped by domain, ported into the engine test functions family by family, the
result contract gained `steps`, and finally the frontend solvers were deleted.
`solvedExamples/` now contains only `comp/summarySpecs.ts` (the summary mapper).

## 8. Follow-ups

- Stale references to the old frontend solver layout — *done*. `README.md`,
  `MISSING_TESTS.md`, `MIGRATION_PLAN.md`, and the audit reports now point at the
  engine-authored `steps` / `summary_input.py`; the retired `solved_examples.py`
  and `SolvedExamplesPage` references carry resolution notes.
