# Cautious Python → R migration

Some registry tests keep their **test id, dialog spec and result contract**, but
delegate their statistical computation to R's canonical implementation. The goal
is *standardization* (R's `stats` and the CRAN Task Views are the reference
implementations), not new features.

## How it works

- **`engine/r_scripts/classical.R`** — R handlers (e.g. `ttest_independent`)
  that reproduce the numbers of the Python test being replaced.
- **`engine/classical_methods.py`** — result builders that map the R payload to
  the *same* block layout as the original Python test (so the UI is unchanged),
  plus a `MIGRATIONS` dict describing each migrated test.
- **`engine/r_migration.py`** — `apply()` swaps the registry `run` for an
  R-backed one, **wrapped with a Python fallback**: if R is unavailable the
  original Python runner is used. A migration can therefore never make a test
  worse than before. R availability is probed once and cached.
- Wired in `analyzer._register_r_tests()` after the registry is built.

Because the run signature and role/option names are unchanged, everything that
rides on `TEST_REGISTRY` keeps working automatically: **Analyze, Test Catalog,
Test Finder, step-by-step, scripts, pipelines and summary-statistics input**.

## Safety net

`engine/tests_auto/test_r_migration.py` runs **both** implementations on the same
data and asserts the key statistics agree (t, df, p, means, SD, Cohen's d,
Hedges' g, CIs, Levene). `test_result_contract.py` and `test_summary_input.py`
then confirm the contract and summary-input support are preserved.

## Migrated so far

| Test | R action | Package | Cross-checked |
|---|---|---|---|
| `independent_ttest` | `ttest_independent` | `stats::t.test` + `car::leveneTest` | ✅ |
| `welch_ttest` | `ttest_welch` | `stats::t.test` (Welch) | ✅ |
| `one_sample_ttest` | `ttest_one_sample` | `stats::t.test` | ✅ |
| `paired_ttest` | `ttest_paired` | `stats::t.test` (paired) | ✅ |
| `f_test_variances` | `ftest_variances` | `stats::var` + `stats::pf` | ✅ |
| `one_sample_z_test` | `ztest_one_sample` | `stats::pnorm/qnorm` | ✅ |
| `one_way_anova` | `anova_one_way` | `stats::aov` + `TukeyHSD` | ✅ |
| `welch_anova` | `welch_anova` | `onewaytests::welch.test` | ✅ |
| `two_way_anova` | `anova_two_way` | `car::Anova` (Type II) | ✅ |
| `ancova` | `ancova` | `car::Anova` (Type II) | ✅ |
| `repeated_measures_anova` | `repeated_measures_anova` | classical SS decomposition | ✅ |
| `mann_whitney` | `mann_whitney` | `stats::wilcox.test` | ✅ |
| `kruskal_wallis` | `kruskal_wallis` | `stats::kruskal.test` | ✅ |
| `wilcoxon_paired` | `wilcoxon_paired` | `stats::wilcox.test` (paired) | ✅ |
| `two_sample_ks` | `two_sample_ks` | `stats::ks.test` | ✅ |
| `one_sample_wilcoxon` | `one_sample_wilcoxon` | `stats::wilcox.test` (one-sample) | ✅ |
| `sign_test_one_sample` | `sign_test_one_sample` | `stats::binom.test` | ✅ |
| `sign_test_paired` | `sign_test_paired` | `stats::binom.test` | ✅ |
| `friedman` | `friedman` | `stats::friedman.test` | ✅ |
| `moods_median` | `moods_median` | `stats::chisq.test` on above/below | ✅ |
| `brunner_munzel` | `brunner_munzel` | `lawstat::brunner.munzel.test` | ✅ |
| `mann_kendall` | `mann_kendall` | `trend::mk.test` + `sens.slope` | ✅ |
| `chi_square_gof` | `chi_square_gof` | `stats::chisq.test` (GOF) | ✅ |
| `chi_square_2x2` | `chi_square_2x2` | `stats::chisq.test` (Yates) | ✅ |
| `chi_square_independence` | `chi_square_independence` | `stats::chisq.test` | ✅ |
| `mcnemar_test` | `mcnemar_test` | `stats::mcnemar.test` | ✅ |
| `fisher_exact_test` | `fisher_exact_test` | `stats::fisher.test` (+ sample OR) | ✅ |
| `cmh_test` | `cmh_test` | `stats::mantelhaen.test` | ✅ |
| `one_sample_proportion` | `one_sample_proportion` | `stats::binom.test` | ✅ |
| `two_sample_proportion` | `two_sample_proportion` | `stats::prop.test` (score) | ✅ |
| `g_test_gof` | `g_test_gof` | `DescTools::GTest` | ✅ |
| `cochrans_q` | `cochrans_q` | `DescTools::CochranQTest` | ✅ |
| `stuart_maxwell` | `stuart_maxwell` | `DescTools::StuartMaxwellTest` | ✅ |
| `pearson_correlation` | `pearson_correlation` | `stats::cor.test` (Pearson) | ✅ |
| `spearman_correlation` | `spearman_correlation` | `stats::cor.test` (Spearman) | ✅ |
| `kendall_tau_b` | `kendall_tau_b` | `stats::cor.test` (Kendall) | ✅ |
| `point_biserial` | `point_biserial` | `stats::cor.test` (point-biserial) | ✅ |
| `partial_correlation` | `partial_correlation` | `ppcor::pcor.test` | ✅ |
| `semipartial_correlation` | `semipartial_correlation` | residual-based (`lm`) | ✅ |
| `distance_correlation` | `distance_correlation` | `energy::dcor` (permutation) | ✅ |

## Plan (in order)

1. **t-test family** — ✅ done.
2. **ANOVA family** — ✅ done.
3. **Classical nonparametrics** — ✅ done.
4. **Categorical** — ✅ core done.
5. **Correlation** — ✅ done (Pearson/Spearman/Kendall/point-biserial/partial/
   semi-partial/distance). **Regression** — next simple/multiple/polynomial
   (`stats::lm`), then logistic/multinomial/ordinal/Poisson/negative-binomial
   (`glm`, `nnet::multinom`, `MASS::polr`/`glm.nb`), then penalized/robust/
   quantile/Tobit/beta/ZIP.
6. **Diagnostics** — normality/homogeneity/autocorrelation/outliers (`car`,
   `lmtest`, `nortest`, `tseries`, `outliers`, `robustbase`).

Each step: add the R handler + builder, extend `MIGRATIONS`, add a cross-check
test, and flip only after it passes. Keep the Python implementation in place
(the fallback uses it, and it documents the reference numbers).
