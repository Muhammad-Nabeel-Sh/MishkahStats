# Python → R standardization (cautious migration)

**95 of the 345 registry analyses** now compute their statistics with R's
canonical implementations while keeping their **test id, dialog spec and result
contract** unchanged (the registry also carries 108 separately registered
R-backed analyses). The goal is *standardization* (R's `stats` and the CRAN
Task Views are the reference implementations), not new features.

Every migrated test:

- produces the **same block layout** as the Python test it replaced (so the UI
  is unchanged — only the numbers now come from R),
- keeps the original Python implementation as an **automatic fallback**, and
- is **cross-validated** against scipy/statsmodels in its tier test file.

## How it works

- **`engine/r_scripts/*.R`** — R handlers, one file per tier (`classical.R`,
  `classical_np.R`, `classical_cat.R`, `classical_corr.R`, `regression.R`,
  `glm.R`, `extreg.R`, `diag_norm.R`, `diag_indep.R`, `diag_outlier.R`).
  Registered with `.register_actions(list(...))`; auto-sourced by `dispatch.R`.
- **`engine/<tier>_methods.py`** — result builders that map the R payload to the
  original block layout, plus a `MIGRATIONS` dict describing each migrated test
  (`action`, `roles`, `multi`, `options`, `builder`).
- **`engine/r_migration.py`** — `apply_all()` swaps each test's registry `run`
  for an R-backed one, wrapped with a fallback: if **R is unavailable _or the R
  call fails for any reason_, the original Python runner is used**. The fallback
  is never silent: the result's `provenance.engine` says which side ran,
  `provenance.fallback_reason` says why, and a fallback after an R *error* puts
  a warning naming the R error at the top of the result (`engine/provenance.py`).
  R availability is probed
  once and cached; the per-tier modules are auto-discovered (a missing module is
  skipped, so partial rollouts never break the app).
- Wired in `analyzer._register_r_tests()` after the registry is built.

Because the run signature and role/option names are unchanged, everything that
rides on `TEST_REGISTRY` keeps working automatically: **Analyze, Test Catalog,
Test Finder, step-by-step, scripts, pipelines and summary-statistics input**.

## Safety net

Each tier has a test file that runs **both** implementations on the same data and
asserts the key statistics agree (statistics tightly; p-values loosely where R
and scipy use different null methods), plus end-to-end `recipes.run_recipe` smoke
tests. `test_result_contract.py`, `test_summary_input.py` and
`test_registry_specs.py` then confirm the contract, summary-input support and
dialog specs are preserved.

## Migrated (95)

| Tier | # | Tests (R backend) |
|---|---|---|
| **t-test family** | 6 | `independent_ttest`, `welch_ttest`, `one_sample_ttest`, `paired_ttest` (`stats::t.test`), `f_test_variances` (`stats::var`/`pf`), `one_sample_z_test` (`pnorm`/`qnorm`) |
| **ANOVA family** | 5 | `one_way_anova` (`stats::aov`+`TukeyHSD`), `welch_anova` (`onewaytests::welch.test`), `two_way_anova`/`ancova` (`car::Anova`), `repeated_measures_anova` |
| **Nonparametrics** | 11 | `mann_whitney`, `wilcoxon_paired`, `one_sample_wilcoxon` (`stats::wilcox.test`), `kruskal_wallis`, `friedman`, `two_sample_ks`, `sign_test_one_sample`/`sign_test_paired` (`stats::binom.test`), `moods_median`, `brunner_munzel` (`lawstat`), `mann_kendall` (`trend`) |
| **Categorical** | 13 | `chi_square_gof`/`chi_square_2x2`/`chi_square_independence`, `mcnemar_test`, `fisher_exact_test`, `cmh_test`, `one_sample_proportion`, `two_sample_proportion`, `g_test_gof`/`cochrans_q`/`stuart_maxwell` (`DescTools`), `barnard_exact_test` (`Barnard`), `boschloo_exact_test` (`exact2x2`) |
| **Correlation** | 7 | `pearson_correlation`/`spearman_correlation`/`kendall_tau_b`/`point_biserial` (`stats::cor.test`), `partial_correlation` (`ppcor`), `semipartial_correlation` (residuals), `distance_correlation` (`energy`) |
| **Linear regression** | 6 | `simple_linear_regression`, `multiple_linear_regression`, `polynomial_regression` (`stats::lm`), `canonical_correlation` (`stats::cancor`), `hosmer_lemeshow`, `calibration` (`stats::glm`) |
| **GLM family** | 5 | `logistic_regression` (`stats::glm`), `multinomial_logistic` (`nnet::multinom`), `ordinal_logistic` (`MASS::polr`), `poisson_regression` (`stats::glm`), `negative_binomial_regression` (`MASS::glm.nb`) |
| **Extended regression** | 6 | `penalized_regression` (`glmnet`), `robust_regression` (`MASS::rlm`), `quantile_regression` (`quantreg`), `tobit_regression` (`AER`), `beta_regression` (`betareg`), `zero_inflated_regression` (`pscl`) |
| **Diagnostics — normality & homogeneity** | 11 | `shapiro_wilk`, `ks_normality`, `anderson_darling` (`nortest`), `jarque_bera` (`tseries`), `dagostino` (`fBasics`), `mardia` (`psych`), `levene_test`/`brown_forsythe` (`car::leveneTest`), `bartlett_test`, `fligner_killeen`, `cochran_c` |
| **Diagnostics — independence & collinearity** | 13 | `durbin_watson`/`breusch_godfrey`/`reset_test`/`rainbow_test` (`lmtest`), `ljung_box`, `von_neumann`, `chow_test` (`strucchange`), `kpss`/`adf` (`tseries`), `pettitt` (`trend`), `vif`/`tolerance` (`car::vif`), `condition_index` |
| **Diagnostics — outliers & influence** | 12 | `grubbs` (`outliers`), `rosner`/`chi2_variance` (`EnvStats`), `mahalanobis`, `iqr_outliers`, `robust_outliers_mcd` (`robustbase::covMcd`), `cooks_distance`/`dffits`/`leverage`/`dfbetas`, `bartlett_sphericity` (`psych`), `mauchly_sphericity` |

## Conventions & tolerances (documented per tier)

- **Spearman/Kendall p** use R's exact (AS 89/71); scipy uses a t/normal
  approximation — they agree to ~1e-2.
- **Wilcoxon asymptotic p** differs ~5% (R vs scipy tie-corrected variance);
  statistics match exactly.
- **`fisher_exact_test`** reports the **sample** OR (+ Woolf CI) to match the
  original Python, not R's conditional-MLE estimate.
- **Point-biserial** follows appearance-order level coding.
- **`MASS::glm.nb`** conditions SEs on the estimated θ (SEs differ ~2% from
  statsmodels; coefficients/AIC/logLik agree to ~1e-4).
- **Hosmer–Lemeshow / calibration** use the decile χ² (matching the Python
  implementation, not `ResourceSelection`).
- **Robust outlier MCD** uses `robustbase::covMcd` (vs sklearn's `MinCovDet`).

## Not migrated

- **Permutation framework** (`permutation_test`, `permutation_manova`) stays in
  Python — it is a general framework, not a single canonical test.
- **Quality/DOE** stays Python by design.

Each migration: add the R handler + builder, extend the tier `MIGRATIONS`, add a
cross-check test, and flip only after it passes. The Python implementation is
kept in place (the fallback uses it, and it documents the reference numbers).
