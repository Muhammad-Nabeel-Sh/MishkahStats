# Validation

**Updated:** 2026-12-19.

How Mishkah Stats checks that its numbers are right, what the checks have found and
fixed, and what is still open. Sections 5–7 are generated from the code; do not edit
them by hand. [ROADMAP.md](ROADMAP.md) covers features and the release plan, and
[DEVELOPER.md](DEVELOPER.md) covers how the app is built.

The bar: a reviewer, a regulator or a thesis committee should accept numbers from
this app without re-running them in R.

---

## 1. How results are checked

Four layers, from the strongest evidence to the weakest:

1. **Certified and published values** (§7, the dossier). The analysis a user runs is
   run on the 58 NIST Statistical Reference Datasets, with every certified value to
   15 significant digits and nonlinear models from both of NIST's starting points. It
   is also run on 29 published worked examples: 16 NIST/SEMATECH e-Handbook examples
   computed by Dataplot, and 13 textbook examples (Montgomery, Hosmer & Lemeshow,
   Agresti, Fisher, Hollander & Wolfe, Krippendorff, Fleiss, Mendel). Each must
   match to the printed digits. `tests_auto/test_validation_strd.py` fails on any
   regression, and `scripts/generate_validation_dossier.py` writes §7.
2. **Independent cross-checks.** About 300 analyses are compared in the tests with a
   calculation that does not share their code. The references are R packages
   (PMCMRplus, DescTools, pROC, survival, MASS, polycor, irrCAC, vegan, lmtest, nlme,
   psych, cmprsk and others), scipy, statsmodels, scikit-learn, pandas, and the
   published formulas, including numerical integration for Bayes factors. They live
   in the files `test_cross_checks_*.py`, `test_cross_checks_prep.py` and the
   per-tier migration tests. 28 of the 29 data-preparation steps are compared with
   pandas, missing values included. The 29th, Draw a Sample, is checked against the
   textbook inclusion probabilities and weights (Cochran 1977) and, on its output, against
   R `survey` (`tests_auto/test_draw_sample.py`).
3. **R and Python parity.** The 95 analyses that moved from Python to R keep their
   Python implementation as a fallback. Each tier's tests run both on the same data
   and require the key statistics to agree; DEVELOPER.md §5 lists the conventions
   where they differ.
4. **Runnable code.** Every result's *Copy code* is executed in vanilla R or Python in
   the tests, and must give the app's numbers.

Each analysis carries a **validation tier** derived from this evidence
(`engine/validation_tiers.py`; §6). It is shown in the analysis dialog, on every
result and in the Test Catalog:

- **Validated:** reproduces values printed in a published reference.
- **Cross-checked:** an automated test compares it with another calculation.
- **Experimental:** not yet checked against an independent reference.

A test keeps the tier list in step with the evidence. On an installed copy,
**operational qualification** (OQ) re-runs the checks; **installation
qualification** (IQ) checks the installed engine against the locked release defaults
(§5).

---

## 2. Audits and what they fixed

### 2.1 Validation build-out (October–December 2026)

Building the dossier and the cross-checks found real bugs, all fixed and now pinned
by tests:

- **Core numerics.**
  - `lm()` dropped terms on Filip.
  - One-way ANOVA lost digits to cancellation.
  - Nonlinear tolerances were loose.
  - ARIMA was not the exact maximum-likelihood fit, and its order search compared
    AICs across different differencing.
  - k-means stopped at local optima.
- **Statistics that were not what their names said.**
  - Passing–Bablok was implemented as Theil–Sen.
  - Deming's λ was labelled backwards.
  - Cronbach's alpha was the standardized alpha.
  - Cucconi was a Wilcoxon + Mood sum.
  - Klotz used Blom's scores.
  - The "Zhang" tests were ECDF distances.
  - The Tabulation "Tukey" was Bonferroni.
  - Gwet's AC2 used unweighted chance agreement.
  - The weighted log-rank "Z" was O − E.
- **Post-hoc tests.**
  - Holm ran its step backwards.
  - Dunnett was a Bonferroni z.
  - Games–Howell, Dunn and Conover were unadjusted.
  - Tukey did not use Tukey–Kramer.
  - Nemenyi and Conover after Friedman ranked across subjects.
  - p-values floored at 2.2e-16.
- **Wrong results.**
  - TOST used the wrong tail.
  - Fleiss' kappa had a zero SE.
  - PCA eigenvalues were inflated.
  - Krippendorff's alpha was wrong at every level.
  - Mixed ANOVA sums of squares could be negative.
  - Breslow–Day flipped strata.
  - Jonckheere–Terpstra reversed direction.
  - Siegel–Tukey dropped values (a DescTools bug).
  - Poisson goodness of fit left out the upper tail.
  - EWMA and CUSUM took σ from the overall SD.
  - The response-surface optimum dropped half of each interaction.
  - The survival risk table was one step behind.
- **Data steps that turned missing values into numbers.** Binning, ranking and dummy
  coding did this.
- **Analyses that did not run from their dialogs.** These included the exact r×c
  test, parametric survival, Factor Analysis and grouped Nelson–Aalen.

### 2.2 Statistical and factual audit (2026-12-11)

An audit of the whole app (engine, calculators, graphs, catalog text and docs) found:

- **S-01–S-18, numerical.**
  - Mauchly's test could not detect a violation.
  - The Hosmer–Lemeshow χ² was shrunk by an extra group size.
  - The calibration slope came from OLS on a binary outcome.
  - Cumulative incidence crashed with a blank follow-up time.
  - Tabulation regression CIs used 1.96, and its agreement indices were wrong.
  - NNT and NNH were swapped.
  - The E-value ignored the OR/RR distinction.
  - Box–Cox capability was a no-op.
  - Pettitt's p could exceed 1.
  - The KS normality p ignored estimated parameters.
  - The Q–Q line was not y = x.
  - Graph Builder's trend "CI" was a constant band.
  - SPC limits were drawn as constant where they vary.
  - Capability σ was not pooled.
- **T-01–T-18, catalog formulas and wording.**
- **D-01–D-10, stale counts in the docs.**
- **V-01–V-07, evidence that was circular.** Some "cross-checked" tests mirrored the
  same wrong formula.

All were fixed in commits d67800c, d153a9f, 21d9ae0, 3f2079a and 6e0b04e. The
circular tests now use independent references: Mauchly is compared with R's
`stats::mauchly.test`, Hosmer–Lemeshow and calibration with `glm` recalibration,
and epidemiology and tabulation have their own tests
(`test_audit_epi_tabulation.py`).

### 2.3 Learning-materials check (2026-12-19)

Re-running every analysis in the manual, labs, tutorials and cheat sheets against
the app found these engine faults. Each now has a regression test whose expected
values come from an independent reference.

- **Wrong results.**
  - The MEWMA chart never subtracted the mean, so every point of an in-control
    process was flagged. Checked against a hand computation in R and an
    independent simulation of the limit.
  - The random-effects prediction interval was never shown (metafor 5 keeps it
    only in `predict()`). Checked against `predict()` on BCG and the closed form.
  - Table 1 with Parametric or Non-parametric tests and 3+ groups left the
    p-values blank, and Parametric kept median (Q1, Q3). Checked against
    statsmodels and scipy.
  - EWMA applied run rules to its correlated series (false alarms) and ignored L
    for rule 1. The Bayesian t-test's posterior difference had the opposite sign
    to the classical one, and its table showed one group's n.
  - Reliability printed omega hierarchical for one factor, where psych says it is
    not meaningful. The data summary's distinct counts were HyperLogLog
    estimates.
- **Not reproducible.** The Bayesian posteriors, Calibration Curve, Prediction
  Model Validation and Penalized Cox were unseeded. They now use a reported seed
  (default 20261009).
- **Refused valid input.** Select Cases, Filter and Compute rejected columns named
  after reserved SQL words such as `group`. Log-rank, Kaplan–Meier, Cox and the
  Graph Builder survival charts rejected status coded 1/2. Reset failed for the
  generated example datasets. Define Missing Values stored `90:99` as text.
- **Presentation.** Trim-and-fill, subgroup and network estimates were on the log
  scale without a label, and NMA ranking had no direction option. ROC Curve
  Analysis gained the DeLong AUC CI that ROC Criterion Analysis pointed to
  (checked against pROC). Other fixes cover Gwet's AC1 label, the Levene name in
  the t-test caution, the p-chart constant-size caution, the `y` row label, R
  script export and module installation.

The fixes are in the commits from 1a3070f to 291c376 on `v1-fixes`, and listed in
CHANGELOG.md.

### 2.4 Power and sample-size audit (2026-11-14)

The calculators had four implementations of each power computation that disagreed.
Most also had post-processing that found "the sample size" by searching table labels,
so curves, MDE, dropout and protocol text could describe the wrong study.

- **Phases 0–3 rebuilt them** on one kernel, with typed results, exact TOST, Fisher
  and binomial paths, every mode working, inline validation, saved scenarios, and
  Send to Output and Reporting.
- **Reference values** come from R (`pwr`, `pROC::power.roc.test`, `rpact`,
  `Hmisc::popower`, `pmsampsize`/`pmvalsampsize`, `netmeta`) and from simulation
  (`scripts/generate_power_reference.R`, `generate_power_extra_reference.R`).
- **Each calculator shows its status**: Validated, Mixed, Approximate or Heuristic
  (ROADMAP.md §3.4).

### 2.5 Test Finder audit (2026-11-13)

Before the audit, the finder was a hand-written six-field filter over 184 of 296
catalog entries, with tests that only checked that "something came back".

- **P0–P4 replaced it** with:
  - a validated knowledge model (`finder_knowledge.py`) covering the catalog;
  - one schema vocabulary;
  - server-side ranking and refinement;
  - lazy catalog details;
  - estimation-first guidance;
  - dataset-aware type prefill;
  - hand-offs to power analysis;
  - decision provenance saved with each run.
- **Its tests now assert** that the right analysis is recommended for each scenario.

---

## 3. What is still open

1. **15 experimental analyses** (listed in §6). These need an independent reference
   before 1.0, or a clear label. Most are simulation-based, or the R package is the
   only implementation: Bayes factors from `anovaBF`/`generalTestBF`, Bayesian
   mixed models, GLMM and ordinal mixed models (Laplace), IRT, time-dependent ROC,
   penalized Cox, `cox.zph`, bootstrap calibration, matching, multiple imputation and
   two plot-only views.
2. **The cross-checked tier trusts that its reference is independent.** The tier is
   assigned when a test compares an analysis with another calculation. Nothing checks
   that the other calculation does not copy the same formula, which is how the audit's
   V-01–V-05 slipped through. For 1.0, review the cross-checks for mirrors: an R
   handler that re-implements the Python formula is not a reference.
3. **The dossier in §7 was generated for 0.9.0-beta.1.** Regenerate it for each
   release (`scripts/generate_validation_dossier.py`, with the bundled R).
4. **Golden files from other packages** (blocked; ROADMAP.md §2). This means SPSS,
   Stata or SAS output for the defaults that differ between packages, MedCalc's and
   Prism's worked examples, and Field's *Discovering Statistics* chapters to the
   printed decimals.
5. **Publishing the dossier** with each release.

---

## 4. Validity guardrails, readiness and smart defaults

These act on the user's actual data and fit, rather than on the analysis in general.

**Guardrails** (`engine/guardrails.py`). After every analysis, the engine inspects
the data and fit and attaches `cautions` (severity high, medium or info) to the
result. The Output page shows them under **Validity & assumptions**. A caution can
carry an action that re-runs the recommended analysis with the same roles. The
guardrails suggest rather than switch, and they cite the literature against choosing
a test from a pre-test (Zimmerman 2004; Rochon et al. 2012). Every check is wrapped,
so a guardrail can never break an analysis.

| Family | Cautions |
|---|---|
| t-tests | unequal variances → Welch (high); non-normal and small n → Mann–Whitney (medium); influential outliers → Yuen (info) |
| ANOVA | Levene p < .05 → Welch (high); non-normal small groups → Kruskal–Wallis (medium); severe imbalance (info) |
| χ² / 2×2 | expected < 1, or more than 20% below 5 → Fisher, Freeman–Halton, Barnard (high) |
| Correlation | \|r − ρ\| > .15 → Spearman (medium); outliers (info) |
| Linear regression | heteroscedasticity → robust SE; Cook's D > 1; VIF > 10; fewer than 10 cases per predictor (medium); non-normal residuals (info) |
| Logistic | events per variable < 10 → penalised or Firth (medium); separation (high) |
| Poisson | deviance/df > 1.5 → negative binomial (medium) |
| Proportions | small counts → exact binomial or Fisher |
| Cox | fewer than 10 events (medium); proportional-hazards check (info) |
| General | a used column more than 5% missing (medium); a constant variable (high); n < 10 (info) |

**Analysis checklists** (`engine/checklists.py`) list each analysis's assumptions and
what to report.

**Readiness scan** (`engine/readiness.py`, `GET /api/datasets/{id}/readiness`). The
Data View's **Check data** button reports problems before any analysis:

- missingness above 5%;
- constant columns;
- numeric pairs with |r| ≥ 0.9;
- categories with fewer than 5 rows;
- skewness above 2.

**Smart role defaults.** An analysis dialog pre-selects likely variables for its
required roles from each variable's measurement level: scale variables for continuous
roles, and nominal or ordinal variables for grouping roles. Everything stays
editable.

Tests: `tests_auto/test_guardrails.py`.

---

## 5. Release defaults

Every analysis and the default of each option in this release. IQ recomputes the list
from the installed engine and fails if it differs. Regenerate it with
`python -m release_lock --write` (from `engine/`) after a deliberate change, and list
changed defaults in the changelog.

<!-- BEGIN release-defaults: generated by engine/release_lock.py; do not edit -->

Every analysis and the default of each of its options in this release. Installation qualification recomputes this list from the installed engine and fails if it differs (SHA-256 `1cee0eff5110cec9980d22c2376bc844ffc8621f55ad86aa3ca72f20d7676589`, 386 analyses).

Regenerate with `python -m release_lock --write` after a deliberate change.

- **Actuarial Life Table** (`actuarial_life_table`): `intervals` = 10
- **Augmented Dickey-Fuller Test (Unit Root)** (`adf`): `alpha` = 0.05
- **ANCOVA** (`ancova`): `alpha` = 0.05
- **Anderson-Darling Test (Normality)** (`anderson_darling`): `alpha` = 0.05
- **Ansari–Bradley Scale Test** (`ansari_bradley_test`): `alpha` = 0.05
- **ARIMA / SARIMA Forecast** (`arima_forecast`): `D` = 0, `P` = 0, `Q` = 0, `alpha` = 0.05, `auto` = false, `d` = 1, `p` = 1, `q` = 1, `s` = 0, `steps` = 10
- **Barnard's Exact Test** (`barnard_exact_test`): `alpha` = 0.05, `tails` = "two"
- **Bartlett's Test of Sphericity** (`bartlett_sphericity`): `alpha` = 0.05
- **Bartlett's Test (Variance Homogeneity)** (`bartlett_test`): `alpha` = 0.05
- **Beta Regression** (`beta_regression`): no options
- **Binomial Test** (`binomial_test`): `alpha` = 0.05, `p0` = 0.5, `tails` = "two"
- **Bland-Altman Analysis** (`bland_altman`): `alpha` = 0.05
- **Bootstrap Confidence Intervals** (`bootstrap_ci`): `alpha` = 0.05, `estimator` = "mean", `n_boot` = 1000
- **Boschloo's Exact Test** (`boschloo_exact_test`): `alpha` = 0.05, `tails` = "two"
- **Bowker Symmetry Test** (`bowker_test`): `alpha` = 0.05
- **Breslow–Day Test** (`breslow_day`): `alpha` = 0.05
- **Breusch-Godfrey Test (Serial Correlation)** (`breusch_godfrey`): `alpha` = 0.05, `lags` = 2
- **Breusch-Pagan Test (Heteroscedasticity)** (`breusch_pagan`): `alpha` = 0.05
- **Brown-Forsythe Test (Variance Homogeneity)** (`brown_forsythe`): `alpha` = 0.05
- **Brunner-Munzel Test** (`brunner_munzel`): `alpha` = 0.05
- **Calibration Assessment** (`calibration`): `alpha` = 0.05
- **Canonical Correlation** (`canonical_correlation`): `alpha` = 0.05
- **χ² Test for Population Variance** (`chi2_variance`): `alpha` = 0.05, `sigma0` = 1.0
- **Chi-Square Test (2×2)** (`chi_square_2x2`): `alpha` = 0.05, `bayesian` = false
- **Chi-Square Goodness-of-Fit Test** (`chi_square_gof`): `alpha` = 0.05, `expected` = ""
- **Chi-Square Test of Independence** (`chi_square_independence`): `alpha` = 0.05, `bayesian` = false
- **Chow Test (Structural Break)** (`chow_test`): `alpha` = 0.05, `break_frac` = 0.5
- **Cluster Analysis (K-Means)** (`cluster_analysis`): `k` = 3
- **Cochran-Mantel-Haenszel Test** (`cmh_test`): `alpha` = 0.05
- **Cochran–Armitage Trend Test** (`cochran_armitage`): `alpha` = 0.05
- **Cochran's C Test (Outlier Variance)** (`cochran_c`): `alpha` = 0.05
- **Cochran's Q Test** (`cochrans_q`): `alpha` = 0.05
- **Cohen's Kappa (Agreement Analysis)** (`cohens_kappa`): `alpha` = 0.05
- **Condition Index (Multicollinearity)** (`condition_index`): `alpha` = 0.05
- **Conger's Kappa (Multiple Raters)** (`conger_kappa`): `conflev` = 0.95
- **Cook's Distance (Influential Points)** (`cooks_distance`): `alpha` = 0.05
- **Cox Proportional Hazards Regression** (`cox_regression`): `alpha` = 0.05
- **Cramér–von Mises Test (Normality)** (`cramer_von_mises`): `alpha` = 0.05
- **Cross-Correlation & Granger Causality** (`cross_correlation`): `alpha` = 0.05, `granger_lags` = 2, `max_lag` = 10
- **Cucconi Location–Scale Test** (`cucconi_test`): `alpha` = 0.05, `permutations` = 1000, `seed` = 42
- **Curve Fitting (equation library, global fits, ROUT, interpolation)** (`curve_fit_pro`): `alpha` = 0.05, `compare` = "", `constraints` = null, `equation` = "logistic4", `outliers` = "none", `rout_q` = 1.0, `shared` = null, `unknowns` = null, `weighting` = "none"
- **Custom Tables (banners, nesting, significance letters)** (`custom_tables`): `adjust` = true, `alpha` = 0.05, `nesting` = "stacked", `percent` = "column", `sig_test` = true, `totals` = true
- **D'Agostino-Pearson Test (Normality)** (`dagostino`): `alpha` = 0.05
- **Degradation Analysis (pseudo failure times)** (`degradation`): `alpha` = 0.05, `dist` = "weibull", `threshold` = null
- **Deming Regression** (`deming_regression`): `alpha` = 0.05, `lambda_ratio` = 1.0
- **DFBETAs (Influential Points)** (`dfbetas`): `alpha` = 0.05
- **DFFITS (Influential Points)** (`dffits`): `alpha` = 0.05
- **Linear Discriminant Analysis** (`discriminant_analysis`): `alpha` = 0.05
- **Distance Correlation** (`distance_correlation`): `alpha` = 0.05, `permutations` = 1000, `seed` = 42
- **Desirability Optimisation (several responses)** (`doe_desirability`): `goals` = "", `model` = "quadratic"
- **Dose–Response (4PL / 5PL)** (`dose_response`): `alpha` = 0.05, `model` = "4pl"
- **Durbin-Watson Test (Autocorrelation)** (`durbin_watson`): `alpha` = 0.05
- **Effect Sizes (k Groups)** (`effect_size_generalized_eta`): `alpha` = 0.05
- **Effect Sizes (Two Groups)** (`effect_sizes_two_group`): `alpha` = 0.05
- **Boxplot** (`explore_boxplot`): `group_by` = null
- **Correlation Matrix Heatmap** (`explore_corr_matrix`): `method` = "pearson"
- **Crosstabulation** (`explore_crosstab`): `col_pct` = true, `expected` = false, `row_pct` = true, `total_pct` = false
- **Frequencies** (`explore_frequencies`): `bar_chart` = true, `cumulative_pct` = true, `pareto` = false
- **Histogram (+ Normal Curve)** (`explore_histogram`): `group_by` = null, `n_bins` = 0, `overlay_normal` = true
- **Missing Values Profile** (`explore_missing`): no options
- **Frequencies (Numeric, Binned)** (`explore_numeric_bins`): `n_bins` = 10
- **Q-Q Plot (Normal)** (`explore_qq`): no options
- **Scatter / Scatter Matrix** (`explore_scatter`): `color_by` = null
- **Summary Statistics** (`explore_summary`): `boxplot` = true, `ci_mean` = true, `histogram` = true, `lag1_autocorrelation` = false, `normality_test` = true, `percentile_def` = "r7", `percentiles` = true, `skew_kurtosis` = true
- **Descriptives by Group** (`explore_summary_by_group`): no options
- **Data Dictionary / Variable Summary** (`explore_variable_overview`): no options
- **Violin Plot** (`explore_violin`): `group_by` = null
- **Exponential Smoothing (Holt–Winters)** (`exponential_smoothing`): `alpha` = 0.05, `seasonal` = "add", `seasonal_periods` = 12, `steps` = 10, `trend` = "add"
- **F-Test for Two Variances** (`f_test_variances`): `alpha` = 0.05
- **Factor Analysis (PCA / PAF)** (`factor_analysis`): `alpha` = 0.05, `criterion` = "Eigenvalue > 1 (Kaiser)", `method` = "Principal Component Analysis (PCA)", `n_factors` = 3, `rotation` = "Varimax (Orthogonal)", `show_biplot` = true, `suppress` = true
- **Fagan Nomogram (post-test probability)** (`fagan`): `lr_negative` = 0.2, `lr_positive` = 5.0, `pretest` = 0.2
- **Fisher's Exact Test** (`fisher_exact_test`): `alpha` = 0.05, `tails` = "two"
- **Fisher–Freeman–Halton Exact Test (R×C)** (`fisher_freeman_halton`): `alpha` = 0.05, `seed` = 42, `sims` = 2000
- **Fleiss' Kappa** (`fleiss_kappa`): `alpha` = 0.05
- **Fligner-Killeen Test (Variance Homogeneity)** (`fligner_killeen`): `alpha` = 0.05
- **Friedman Test** (`friedman`): `alpha` = 0.05
- **Goodness-of-Fit G-Test** (`g_test_gof`): `alpha` = 0.05
- **G-Test of Independence** (`g_test_independence`): `alpha` = 0.05
- **Grubbs' Test (Outlier Detection)** (`grubbs`): `alpha` = 0.05
- **Gwet's AC1** (`gwets_ac1`): `alpha` = 0.05
- **Hierarchical Clustering** (`hierarchical_clustering`): `alpha` = 0.05, `n_clusters` = 3
- **Hosmer-Lemeshow Test** (`hosmer_lemeshow`): `alpha` = 0.05
- **Hotelling's T-Squared** (`hotelling_t2`): `alpha` = 0.05
- **Intraclass Correlation Coefficient (ICC)** (`icc`): `alpha` = 0.05, `icc_type` = "ICC(1,1)"
- **Student's t-test (Independent)** (`independent_ttest`): `alpha` = 0.05, `bayesian` = false, `tails` = "two"
- **Intra-Rater Reliability (Test-Retest)** (`intra_rater_reliability`): `alpha` = 0.05
- **IQR Method (Outlier Detection)** (`iqr_outliers`): `alpha` = 0.05
- **Jarque-Bera Test (Normality)** (`jarque_bera`): `alpha` = 0.05
- **Jonckheere-Terpstra Test** (`jonckheere_terpstra`): `alpha` = 0.05
- **Kaplan-Meier Survival Analysis** (`kaplan_meier`): `alpha` = 0.05
- **Kendall's Tau-b** (`kendall_tau_b`): `alpha` = 0.05
- **Kendall's W (Coefficient of Concordance)** (`kendalls_w`): `alpha` = 0.05
- **Klotz Scale Test** (`klotz_test`): `alpha` = 0.05
- **KPSS Test (Stationarity)** (`kpss`): `alpha` = 0.05
- **Krippendorff's Alpha** (`krippendorff_alpha`): `alpha` = 0.05, `level` = "Nominal"
- **Kruskal-Wallis Test** (`kruskal_wallis`): `alpha` = 0.05
- **Kolmogorov-Smirnov Test (Normality)** (`ks_normality`): `alpha` = 0.05
- **Laboratory QC (Levey–Jennings, Westgard Rules, Sigma Metric)** (`lab_qc`): `baseline` = 20, `bias` = null, `target_mean` = null, `target_sd` = null, `tea` = null
- **Lepage Location–Scale Test** (`lepage_test`): `alpha` = 0.05
- **Levene's Test (Variance Homogeneity)** (`levene_test`): `alpha` = 0.05
- **Leverage (Influential Points)** (`leverage`): `alpha` = 0.05
- **Life Data Analysis (Weibull, lognormal; censoring; B10 life; warranty)** (`life_data`): `alpha` = 0.05, `dist` = "weibull", `fleet` = null, `percentiles` = "10, 50", `times` = null, `warranty` = null
- **Likelihood Ratio Analysis** (`likelihood_ratio`): `alpha` = 0.05
- **Lin's Concordance Correlation** (`lins_concordance`): `alpha` = 0.05
- **Ljung-Box Test (Autocorrelation)** (`ljung_box`): `alpha` = 0.05, `lags` = 10
- **Bland–Altman Limits of Agreement (Proportional Bias)** (`loa_trend`): `conf` = 0.95
- **Log-Rank Test** (`log_rank`): `alpha` = 0.05
- **Logistic Regression** (`logistic_regression`): `alpha` = 0.05
- **Mahalanobis Distance (Multivariate Outliers)** (`mahalanobis`): `alpha` = 0.05
- **Mann-Kendall Trend Test** (`mann_kendall`): `alpha` = 0.05
- **Mann-Whitney U Test** (`mann_whitney`): `alpha` = 0.05, `method` = "auto", `tails` = "two"
- **MANOVA** (`manova`): `alpha` = 0.05
- **Mardia's Test (Multivariate Normality)** (`mardia`): `alpha` = 0.05
- **Mauchly's Test of Sphericity** (`mauchly_sphericity`): `alpha` = 0.05
- **Exact McNemar Test** (`mcnemar_exact_test`): `alpha` = 0.05
- **McNemar's Test** (`mcnemar_test`): `alpha` = 0.05, `correction` = "yes"
- **Method Comparison Report (CLSI EP09: Bland–Altman, Passing–Bablok, Deming)** (`method_comparison`): `alpha` = 0.05, `lambda_ratio` = 1.0, `scale` = "absolute", `weighted` = false
- **Mixed ANOVA (Between × Within)** (`mixed_anova`): `alpha` = 0.05
- **Mood Scale Test** (`mood_scale_test`): `alpha` = 0.05
- **Mood's Median Test** (`moods_median`): `alpha` = 0.05
- **Multiple Response Crosstabs** (`mr_crosstabs`): no options
- **Multiple Response Frequencies** (`mr_frequencies`): no options
- **Multinomial Logistic Regression** (`multinomial_logistic`): `alpha` = 0.05
- **Multinomial Test** (`multinomial_test`): `alpha` = 0.05
- **Multiple Linear Regression** (`multiple_linear_regression`): `alpha` = 0.05, `intercept` = true
- **Negative Binomial Regression** (`negative_binomial_regression`): `alpha` = 0.05
- **Nelson–Aalen Cumulative Hazard** (`nelson_aalen`): no options
- **Non-Inferiority Test** (`non_inferiority`): `alpha` = 0.05, `margin` = 1.0
- **Nonlinear Curve Fit** (`nonlinear_curve_fit`): `alpha` = 0.05, `model` = "exponential_decay"
- **NRI / IDI (reclassification)** (`nri_idi`): no options
- **One-sample Proportion Test** (`one_sample_proportion`): `alpha` = 0.05, `p0` = 0.5, `tails` = "two"
- **One-sample t-test** (`one_sample_ttest`): `alpha` = 0.05, `bayesian` = false, `mu` = 0.0, `tails` = "two"
- **One-sample Wilcoxon Signed-Rank Test** (`one_sample_wilcoxon`): `alpha` = 0.05, `method` = "auto", `mu` = 0.0, `tails` = "two"
- **One-sample z-test** (`one_sample_z_test`): `alpha` = 0.05, `mu` = 0.0, `sigma` = 1.0, `tails` = "two"
- **One-way ANOVA** (`one_way_anova`): `alpha` = 0.05, `bayesian` = false
- **Ordinal Logistic Regression** (`ordinal_logistic`): `alpha` = 0.05
- **Page Test** (`page_test`): `alpha` = 0.05
- **Paired t-test** (`paired_ttest`): `alpha` = 0.05, `bayesian` = false, `tails` = "two"
- **Parametric Survival Model** (`parametric_survival`): `alpha` = 0.05, `model_type` = "weibull"
- **Partial Correlation** (`partial_correlation`): `alpha` = 0.05
- **Passing-Bablok Regression** (`passing_bablok`): `alpha` = 0.05
- **PCA (Principal Component Analysis)** (`pca`): `n_components` = 5
- **Pearson Correlation** (`pearson_correlation`): `alpha` = 0.05, `bayesian` = false
- **Penalised Regression (Ridge / Lasso / Elastic-Net)** (`penalized_regression`): `alpha` = 1.0, `l1_ratio` = 0.5, `model` = "ridge", `standardize` = true
- **Permutation MANOVA** (`permutation_manova`): `alpha` = 0.05
- **Permutation Test** (`permutation_test`): `alpha` = 0.05, `n_perm` = 5000, `stat` = "mean_diff"
- **Pettitt Test (Change Point)** (`pettitt`): `alpha` = 0.05
- **Point-Biserial Correlation** (`point_biserial`): `alpha` = 0.05
- **Poisson Goodness-of-Fit Test** (`poisson_gof`): `alpha` = 0.05
- **Poisson Regression** (`poisson_regression`): `alpha` = 0.05
- **Polynomial Regression** (`polynomial_regression`): `alpha` = 0.05, `degree` = "2"
- **Post-hoc Tests (Between Groups)** (`posthoc`): `alpha` = 0.05, `method` = "tukey_hsd"
- **Post-hoc Tests (Repeated Measures)** (`posthoc_repeated`): `alpha` = 0.05, `method` = "holm_paired"
- **Prediction Interval** (`prediction_interval`): `alpha` = 0.05
- **Aggregate (Group Summary)** (`prep_aggregate`): `new_dataset_name` = null, `statistic` = "mean"
- **Bin / Group into Intervals** (`prep_bin`): `cutpoints` = null, `labels` = null, `n` = 4, `new_name` = null, `strategy` = "Equal-width"
- **CDISC Check (SDTM / ADaM)** (`prep_cdisc_check`): no options
- **Compute New Variable** (`prep_compute`): `column` = null, `expr` = null
- **Define Missing Values** (`prep_define_missing`): `codes` = null
- **Draw a Sample (new dataset)** (`prep_draw_sample`): `allocation` = "proportional", `fraction` = null, `interval` = null, `method` = "simple", `n` = null, `n_clusters` = null, `n_per_stratum` = null, `new_dataset_name` = null, `replace` = false, `seed` = null
- **Drop Cases with Missing** (`prep_drop_missing`): `mode` = "any"
- **Delete Variables** (`prep_drop_vars`): no options
- **Dummy-Code Indicator Variables** (`prep_dummy_code`): `prefix` = null, `reference` = null
- **Replace Missing Values** (`prep_fill_missing`): `strategy` = "mean", `value` = null
- **Filter Cases** (`prep_filter`): `expr` = null
- **Math Transform** (`prep_math_transform`): `fn` = "log", `winsorize_pct` = 0.05
- **Merge / Append Datasets** (`prep_merge`): `how` = "append", `left_on` = null, `name` = null, `right` = null, `right_on` = null
- **Create Missing-Value Indicators** (`prep_missing_indicator`): no options
- **Missing Values Report** (`prep_missing_profile`): no options
- **Multiple Imputation (new dataset)** (`prep_multiple_imputation`): `m` = 5, `maxit` = 10, `new_dataset_name` = null, `seed` = 1
- **Restructure: Wide → Long** (`prep_pivot_longer`): `drop_empty` = false, `groups` = [], `index_name` = "index", `names_to` = "variable", `new_dataset_name` = null, `output` = "replace", `values_to` = "value"
- **Restructure: Long → Wide** (`prep_pivot_wider`): `new_dataset_name` = null, `output` = "replace"
- **Rank Cases** (`prep_rank`): `direction` = "asc", `new_name` = null, `ties` = "mean"
- **Recode Values** (`prep_recode`): `into_new` = null, `mapping` = null
- **Rename Variable(s)** (`prep_rename`): `rename_map` = null
- **Rescale Range** (`prep_scale_range`): `to` = "01"
- **Select Cases** (`prep_select_cases`): `expr` = null
- **Select / Keep Variables** (`prep_select_vars`): no options
- **Sort Cases** (`prep_sort`): `direction` = "asc"
- **Split File / Group Processing** (`prep_split_file`): no options
- **Z-Score Standardize** (`prep_standardize`): no options
- **Change Variable Type** (`prep_type_convert`): `format` = null, `to` = "numeric"
- **Validate Data** (`prep_validate_data`): `rules` = null
- **Weight Cases** (`prep_weight`): no options
- **Mediation & Moderation (PROCESS models 1, 4, 6, 7, 14)** (`process`): `alpha` = 0.05, `center` = false, `model` = "4", `n_boot` = 5000
- **Q-Values (FDR)** (`q_values`): `alpha` = 0.05, `lambda` = 0.5
- **Attribute Agreement Analysis** (`quality_attribute_agreement`): `alpha` = 0.05
- **c-Chart (Defect Count)** (`quality_c_chart`): `rules` = true
- **Process Capability (Cp/Cpk/Pp/Ppk)** (`quality_capability`): `lsl` = null, `method` = "normal", `target` = null, `usl` = null
- **CUSUM Control Chart** (`quality_cusum`): `h` = 5.0, `k` = 0.5
- **EWMA Control Chart** (`quality_ewma`): `L` = 3.0, `lam` = 0.2
- **Factorial Design Analysis** (`quality_factorial`): `alpha` = 0.05, `order` = "two_way"
- **Gage Linearity & Bias** (`quality_gage_linearity`): `alpha` = 0.05
- **Gage R&R (Crossed ANOVA)** (`quality_gage_rr`): `k` = 6.0, `tolerance` = null
- **Hotelling T² Control Chart** (`quality_hotelling_t2_chart`): `alpha` = 0.05, `baseline` = null
- **Individuals & Moving Range (I-MR) Chart** (`quality_imr`): `lsl` = null, `rules` = true, `target` = null, `usl` = null
- **Multivariate EWMA (MEWMA) Chart** (`quality_mewma`): `alpha` = 0.05, `lam` = 0.1
- **np-Chart (Number Defective)** (`quality_np_chart`): `rules` = true, `size` = 100
- **p-Chart (Proportion Defective)** (`quality_p_chart`): `rules` = true, `size` = 100
- **Pareto Chart** (`quality_pareto`): no options
- **Pre-Control Chart** (`quality_precontrol`): `lsl` = null, `usl` = null
- **Response Surface Analysis** (`quality_rsm`): `alpha` = 0.05
- **Short-Run Z-MR Chart** (`quality_short_run`): `rules` = true, `sigma` = "by_part"
- **u-Chart (Defects per Unit)** (`quality_u_chart`): `rules` = true, `size` = 1
- **X̄-R Control Chart** (`quality_xbar_r`): `lsl` = null, `rules` = true, `subgroup_size` = 5, `target` = null, `usl` = null
- **X̄-S Control Chart** (`quality_xbar_s`): `lsl` = null, `rules` = true, `subgroup_size` = 5, `target` = null, `usl` = null
- **Zone Chart** (`quality_zone_chart`): no options
- **Quantile Regression** (`quantile_regression`): `alpha` = 0.05, `quantile` = 0.5
- **Accelerated Failure Time Model** (`r_aft`): `dist` = "weibull"
- **Doubly-Robust AIPW** (`r_aipw`): `outcome_type` = "continuous", `trim` = 0.01
- **Alexander–Govern Test** (`r_alexander_govern`): `alpha` = 0.05
- **Bangdiwala's B (Agreement Chart)** (`r_bangdiwala_b`): `conflev` = 0.95
- **Bayesian ANOVA** (`r_bayes_anova`): `iterations` = 10000, `seed` = 20261009
- **Bayesian Contingency Table** (`r_bayes_contingency`): `fixed_margin` = "rows", `iterations` = 10000, `sampling` = "jointMulti", `seed` = 20261009
- **Bayesian Correlation** (`r_bayes_correlation`): `iterations` = 10000, `seed` = 20261009
- **Bayesian General Linear Model** (`r_bayes_general`): `iterations` = 10000, `seed` = 20261009
- **Bayesian Meta-Analysis (t-tests)** (`r_bayes_meta_ttest`): `direction` = "greater", `iterations` = 10000, `n` = "", `rscale` = 0.707, `seed` = 20261009, `t` = ""
- **Bayesian Random-Effects Linear Model** (`r_bayes_mixed`): `iterations` = 10000, `rscale` = 0.354, `seed` = 20261009
- **Bayesian Binomial Test** (`r_bayes_proportion`): `iterations` = 10000, `n` = 10, `p` = 0.5, `seed` = 20261009, `successes` = 1
- **Bayesian Linear Regression** (`r_bayes_regression`): `iterations` = 10000, `seed` = 20261009
- **Bayesian All-Subsets Regression** (`r_bayes_regression_subsets`): `iterations` = 10000, `seed` = 20261009
- **Bayesian t-test** (`r_bayes_ttest`): `iterations` = 10000, `mu` = 0, `paired` = false, `rscale` = 0.707, `seed` = 20261009
- **Directional Bayesian t-test** (`r_bayes_ttest_directional`): `direction` = "greater", `iterations` = 10000, `mu` = 0, `paired` = false, `rscale` = 0.707, `seed` = 20261009
- **Bhapkar Test (Marginal Homogeneity)** (`r_bhapkar`): no options
- **Brennan–Prediger Coefficient** (`r_brennan_prediger`): `conflev` = 0.95, `weights` = "unweighted"
- **Brown–Forsythe (ANOVA) Test** (`r_brown_forsythe_anova`): `alpha` = 0.05
- **Buishand Range Homogeneity Test** (`r_buishand`): `n_boot` = 20000
- **Baumgartner–Weiss–Schindler Test** (`r_bws_test`): `alpha` = 0.05
- **Case-Crossover Analysis (Conditional Logistic)** (`r_case_crossover`): no options
- **Cause-Specific Hazard Model** (`r_cause_specific`): `cause` = 1
- **Confirmatory Factor Analysis** (`r_cfa`): `estimator` = "ML", `missing` = "listwise", `model` = "F1 =~ x1 + x2 + x3\nF2 =~ x4 + x5 + x6"
- **Competing Risks: Cumulative Incidence and Gray's Test** (`r_competing_risks`): no options
- **Complex Samples (Survey Design: Means, Proportions, Crosstabs, Regression)** (`r_complex_samples`): `alpha` = 0.05, `family` = "gaussian"
- **Conover Squared-Ranks Test (Scale)** (`r_conover_squared_ranks`): `alpha` = 0.05
- **Continuous Outcome by Group** (`r_continuous_table`): `add_p` = false
- **Cox PH Assumptions (Schoenfeld)** (`r_cox_assumptions`): no options
- **Cox Frailty Model** (`r_cox_frailty`): no options
- **Cox–Stuart Trend Test** (`r_cox_stuart`): `alpha` = 0.05
- **Cox Model with Time-Varying Covariates** (`r_cox_time_varying`): no options
- **Cross-tabulation Table** (`r_cross_table`): `add_p` = false, `percent` = "column"
- **Two-Sample Cramér–von Mises Test** (`r_cvm_two_sample`): `alpha` = 0.05, `nboot` = 1000
- **Causal DAG (adjustment sets)** (`r_dag`): `dag` = "dag { X -> Y; Z -> X; Z -> Y }", `exposure` = "X", `outcome` = "Y"
- **Decision Curve Analysis** (`r_decision_curve`): `outcome_type` = "binary"
- **Difference-in-Differences** (`r_did`): no options
- **Differential Item Functioning** (`r_dif`): `method` = "MH"
- **Durbin Test (Balanced Incomplete Blocks)** (`r_durbin`): `alpha` = 0.05
- **Exploratory Factor Analysis** (`r_efa`): `fm` = "minres", `nfactors` = 1, `parallel` = false, `polychoric` = false, `rotation` = "oblimin"
- **Estimated Marginal Means** (`r_emmeans_compare`): `by` = "", `contrast` = "pairwise", `spec` = ""
- **Epps–Singleton Test** (`r_epps_singleton`): `alpha` = 0.05, `nboot` = 500
- **Exact Test for Contingency Tables** (`r_exact_rxc`): no options
- **Exact Wilcoxon–Mann–Whitney Test** (`r_exact_wilcoxon`): `alpha` = 0.05
- **Fine-Gray Competing-Risks Regression** (`r_finegray`): `cause` = 1
- **Fligner–Policello Test** (`r_fligner_policello`): `alpha` = 0.05
- **Generalized Estimating Equations** (`r_gee`): `corstr` = "exchangeable", `family` = "gaussian"
- **Generalized Estimating Equations (Population-Averaged GEE)** (`r_gee_model`): `adjust` = "tukey", `alpha` = 0.05, `compat` = "app", `contrast` = "treatment", `corstr` = "exchangeable", `emm` = null, `event` = null, `factor_coding` = null, `family` = "gaussian", `intercept` = true, `link` = "auto", `planned` = null, `planned_adjust` = "none", `save_fitted` = false, `save_pearson` = false, `std_err` = "san.se", `terms` = null
- **Generalized Linear Models (Logistic, Poisson, Negative Binomial, Gamma)** (`r_generalized_linear_model`): `adjust` = "tukey", `alpha` = 0.05, `blocks` = null, `ci_method` = "wald", `compat` = "app", `contrast` = "treatment", `cutoff` = 0.5, `emm` = null, `event` = null, `factor_coding` = null, `family` = "binomial", `imputations` = 20, `intercept` = true, `link` = "auto", `mi_interactions` = "auto", `mi_iterations` = 10, `mi_seed` = 1, `missing` = "listwise", `mnar_deltas` = null, `mnar_variable` = null, `planned` = null, `planned_adjust` = "none", `robust` = "none", `save_cooks` = false, `save_deviance` = false, `save_fitted` = false, `save_leverage` = false, `save_linear` = false, `save_pearson` = false, `save_standardized` = false, `ss_type` = "3", `terms` = null, `test` = "LR"
- **Generalized Mixed Models (Logistic, Poisson, Negative Binomial)** (`r_generalized_mixed_model`): `adjust` = "tukey", `alpha` = 0.05, `compat` = "app", `contrast` = "treatment", `emm` = null, `estimation` = "laplace", `event` = null, `factor_coding` = null, `family` = "binomial", `intercept` = true, `link` = "auto", `nagq` = 15, `planned` = null, `planned_adjust` = "none", `random` = null, `random_tests` = true, `save_fitted` = false, `save_marginal` = false, `save_pearson` = false, `ss_type` = "3", `terms` = null, `vc_ci` = false
- **Generalized Linear Mixed Model** (`r_glmm`): `family` = "binomial", `re_terms` = "", `type3` = false, `zero_inflated` = false
- **Goodman–Kruskal Gamma** (`r_goodman_kruskal_gamma`): no options
- **Latent Growth Curve** (`r_growth`): `estimator` = "ML", `missing` = "listwise", `model` = "F1 =~ x1 + x2 + x3\nF2 =~ x4 + x5 + x6"
- **Gwet's AC2 (Weighted Agreement)** (`r_gwet_ac2`): `conflev` = 0.95, `n_boot` = 2000, `weights` = "quadratic"
- **ICC — Average-Measures Reliability** (`r_icc_average`): `conflev` = 0.95
- **Item Response Theory** (`r_irt`): `dim` = 1, `itemtype` = "graded"
- **Item Analysis** (`r_item_analysis`): no options
- **k-Sample Anderson–Darling Test** (`r_k_sample_ad`): `alpha` = 0.05
- **Kendall's τ-c (Stuart's τ-c)** (`r_kendall_tau_c`): no options
- **Lehmacher Test (Marginal Homogeneity)** (`r_lehmacher`): no options
- **Linear Mixed Model** (`r_linear_mixed`): `p_method` = "satterthwaite", `re_terms` = "", `reml` = true, `robust` = false, `type3` = false
- **Linear Models (ANOVA, ANCOVA, Regression)** (`r_linear_model`): `adjust` = "tukey", `alpha` = 0.05, `assumptions` = true, `blocks` = null, `compat` = "app", `contrast` = "treatment", `descriptives` = true, `emm` = null, `factor_coding` = null, `imputations` = 20, `intercept` = true, `levene_center` = "mean", `mi_interactions` = "auto", `mi_iterations` = 10, `mi_seed` = 1, `missing` = "listwise", `mnar_deltas` = null, `mnar_variable` = null, `planned` = null, `planned_adjust` = "none", `robust` = "none", `save_cooks` = false, `save_deleted` = false, `save_fitted` = false, `save_leverage` = false, `save_residuals` = false, `save_standardized` = false, `save_studentized` = false, `ss_type` = "3", `terms` = null
- **MANCOVA — Multivariate Analysis of Covariance** (`r_mancova`): no options
- **Cox Martingale Residuals** (`r_martingale_residuals`): no options
- **Causal Mediation** (`r_mediation`): `boot` = 500
- **Missing-Data Patterns** (`r_missing_patterns`): no options
- **Mixed-Model Diagnostics** (`r_mixed_diagnostics`): `family` = "gaussian"
- **Cluster Influence** (`r_mixed_influence`): no options
- **Mixed Models (Repeated Measures, Clustered Data)** (`r_mixed_model`): `adjust` = "tukey", `alpha` = 0.05, `blups` = false, `compat` = "app", `contrast` = "treatment", `covariance` = "none", `ddf` = "satterthwaite", `emm` = null, `factor_coding` = null, `imputations` = 20, `intercept` = true, `method` = "reml", `mi_interactions` = "auto", `mi_iterations` = 10, `mi_seed` = 1, `missing` = "listwise", `planned` = null, `planned_adjust` = "none", `random` = null, `random_tests` = true, `save_fitted` = false, `save_marginal` = false, `save_marginal_residuals` = false, `save_residuals` = false, `save_standardized` = false, `ss_type` = "3", `terms` = null, `vc_ci` = false
- **Simple Slopes** (`r_mixed_slopes`): `spec` = "", `trend_var` = ""
- **Mixed Model for Repeated Measures** (`r_mmrm`): `cov_struct` = "us"
- **Moses Test of Extreme Reactions** (`r_moses_test`): `alpha` = 0.05
- **Multiple Imputation (pooled)** (`r_multiple_imputation`): `m` = 5, `maxit` = 5, `model_type` = "linear", `seed` = 123
- **Nonlinear Regression (Custom Model)** (`r_nonlinear_regression`): `algorithm` = "lm", `alpha` = 0.05, `ci_method` = "wald", `max_iter` = 200, `model` = null, `start` = null, `tolerance` = 1e-05
- **One-Sample Hotelling's T²** (`r_one_sample_hotelling`): `mu` = "0,0"
- **Ordinal Mixed Model** (`r_ordinal_mixed`): `link` = "logit", `re_terms` = ""
- **Partial AUC (FPR range)** (`r_partial_auc`): `fpr_high` = 0.2, `fpr_low` = 0.0
- **Penalized Cox (Elastic Net)** (`r_penalized_cox`): `alpha` = 1, `nfolds` = 10, `seed` = 20261009
- **Phillips-Perron Unit-Root Test** (`r_phillips_perron`): `type` = "Z(alpha)"
- **Pitman–Morgan Test for Paired Variances** (`r_pitman_morgan`): `alpha` = 0.05
- **Polychoric Correlation** (`r_polychoric`): `ml` = "yes"
- **Polyserial Correlation** (`r_polyserial`): `ml` = "yes"
- **Calibration Curve** (`r_prediction_calibration`): `B` = 200, `model_type` = "logistic", `seed` = 20261009
- **Prediction Model Validation** (`r_prediction_validate`): `B` = 200, `model_type` = "logistic", `seed` = 20261009
- **Propensity-Score Matching** (`r_ps_match`): `caliper` = "", `estimand` = "ATT", `method` = "nearest", `ratio` = 1
- **Propensity-Score Weighting** (`r_ps_weight`): `estimand` = "ATE", `method` = "glm", `stabilize` = false
- **Quade Test (Blocked)** (`r_quade`): `alpha` = 0.05
- **Rayleigh Test of Circular Uniformity** (`r_rayleigh_test`): `units` = "degrees"
- **Regression Table** (`r_regression_table`): `model_type` = "logistic"
- **Reliability (omega / alpha)** (`r_reliability`): `nfactors` = 1
- **Repeated-Measures MANOVA** (`r_rm_manova`): no options
- **Restricted Mean Survival Time** (`r_rmst`): `tau` = 0
- **ROC Comparison (DeLong)** (`r_roc_compare`): no options
- **Seasonal Mann-Kendall Trend Test** (`r_seasonal_mann_kendall`): `frequency` = 12
- **Structural Equation Model** (`r_sem`): `estimator` = "ML", `missing` = "listwise", `model` = "F1 =~ x1 + x2 + x3\nF2 =~ x4 + x5 + x6"
- **Siegel–Tukey Test for Scale** (`r_siegel_tukey`): `alpha` = 0.05
- **Skillings–Mack Test** (`r_skillings_mack`): `alpha` = 0.05
- **Standard Normal Homogeneity Test (SNHT)** (`r_snht`): `n_boot` = 20000
- **Somers' D** (`r_somers_d`): `direction` = "row"
- **Table 1 — Baseline Characteristics** (`r_summary_table`): `add_ci` = false, `add_difference` = false, `add_n` = false, `add_overall` = false, `add_p` = false, `add_q` = false, `missing` = "ifany", `test` = "auto"
- **Kaplan-Meier Curves (R)** (`r_survival_curves`): no options
- **Survival Models (Cox Regression, Kaplan–Meier)** (`r_survival_model`): `adjust` = "holm", `adjusted` = null, `adjusted_times` = null, `alpha` = 0.05, `blocks` = null, `compat` = "app", `contrast` = "treatment", `emm` = null, `event` = null, `factor_coding` = null, `imputations` = 20, `mi_interactions` = "auto", `mi_iterations` = 10, `mi_seed` = 1, `missing` = "listwise", `mnar_deltas` = null, `mnar_variable` = null, `ph_test` = true, `planned` = null, `planned_adjust` = "none", `save_deviance` = false, `save_linear` = false, `save_martingale` = false, `save_risk` = false, `ss_type` = "3", `terms` = null, `test` = "LR", `ties` = "efron"
- **Survival Summary Table** (`r_survival_table`): no options
- **Breslow–Day Test with Tarone Correction** (`r_tarone_breslow_day`): no options
- **Time-Dependent ROC / AUC** (`r_tdroc`): `cause` = 1
- **Tetrachoric Correlation** (`r_tetrachoric`): `ml` = "yes"
- **Theil-Sen Slope Estimate** (`r_theil_sen`): `conf_level` = 0.95
- **TOST — One-Sample Equivalence** (`r_tost_one`): `alpha` = 0.05, `high` = 0.5, `low` = -0.5, `mu` = 0
- **TOST — Paired Equivalence** (`r_tost_paired`): `alpha` = 0.05, `high` = 0.5, `low` = -0.5
- **TOST — Equivalence of Two Proportions** (`r_tost_prop`): `alpha` = 0.05, `high` = 0.1, `low` = -0.1, `n1` = 100, `n2` = 100, `prop1` = 0.4, `prop2` = 0.45
- **Univariate Regression (screening)** (`r_univariate_regression`): `model_type` = "logistic"
- **Van der Waerden Normal-Scores Test** (`r_van_der_waerden`): `alpha` = 0.05
- **Watson's U² Test of Circular Uniformity** (`r_watson_u2`): `units` = "degrees"
- **Woolf Test (Homogeneity of Odds Ratios)** (`r_woolf`): no options
- **Youden Index (optimal cutpoint)** (`r_youden_index`): no options
- **Yule's Q** (`r_yule_q`): no options
- **Yule's Y** (`r_yule_y`): no options
- **Zelen's Exact Test (Homogeneity of Odds Ratios)** (`r_zelen_test`): no options
- **Omnibus ECDF Two-Sample Tests (CvM, AD, KL)** (`r_zhang_two_sample`): `alpha` = 0.05, `nboot` = 1000
- **Rainbow Test (Linearity)** (`rainbow_test`): `alpha` = 0.05
- **Kruskal–Wallis Rank ε²** (`rank_epsilon_squared`): `alpha` = 0.05
- **Reference Intervals (CLSI EP28-A3c)** (`reference_intervals`): `coverage` = 0.95, `exclude_outliers` = false, `method` = "nonparametric", `outliers` = "dixon"
- **Repeated Measures ANOVA** (`repeated_measures_anova`): `alpha` = 0.05
- **Ramsey RESET Test (Specification)** (`reset_test`): `alpha` = 0.05
- **Robust Outlier Detection (MCD)** (`robust_outliers_mcd`): `alpha` = 0.05
- **Robust Regression (M-estimator)** (`robust_regression`): `norm` = "huber"
- **ROC Criterion Analysis (cut-offs, likelihood ratios, predictive values)** (`roc_criteria`): `alpha` = 0.05, `cost_ratio` = 1.0, `direction` = "higher", `intervals` = null, `method` = "youden", `n_boot` = 1000, `positive` = null, `prevalence` = null
- **ROC Curve Analysis** (`roc_curve`): `alpha` = 0.05
- **Optimal ROC Cut-off (Youden, Liu, Closest-to-(0,1), Cost)** (`roc_cutpoints`): `alpha` = 0.05, `cost_ratio` = 1.0, `n_boot` = 1000
- **Rosner's Test (Multiple Outliers)** (`rosner`): `alpha` = 0.05, `max_outliers` = 3
- **Runs Test for Randomness** (`runs_test`): `alpha` = 0.05
- **Seasonal Decomposition** (`seasonal_decomposition`): `alpha` = 0.05, `model` = "additive", `period` = 12
- **SEM & MDC (Measurement Error)** (`sem_mdc`): `alpha` = 0.05
- **Semi-partial (Part) Correlation** (`semipartial_correlation`): `alpha` = 0.05
- **Sensitivity & Specificity Analysis** (`sensitivity_specificity`): `alpha` = 0.05
- **Shapiro–Francia Test (Normality)** (`shapiro_francia`): `alpha` = 0.05
- **Shapiro-Wilk Test (Normality)** (`shapiro_wilk`): `alpha` = 0.05
- **Sign Test (One-sample)** (`sign_test_one_sample`): `alpha` = 0.05, `theta` = 0.0
- **Sign Test (Paired)** (`sign_test_paired`): `alpha` = 0.05
- **Simple Linear Regression** (`simple_linear_regression`): `alpha` = 0.05
- **Spearman Rank Correlation** (`spearman_correlation`): `alpha` = 0.05
- **Spectral Analysis (Periodogram)** (`spectral_analysis`): `alpha` = 0.05, `detrend` = "linear", `smooth` = 0
- **Stuart-Maxwell Test** (`stuart_maxwell`): `alpha` = 0.05
- **Inter-Rater Agreement** (`tab_agreement`): no options
- **One-Way ANOVA Table** (`tab_anova`): no options
- **2×2 Contingency Table** (`tab_crosstab_2x2`): `show_deviations` = true, `show_expected` = true, `show_heatmap` = true
- **R×C Contingency Table** (`tab_crosstab_rxc`): `show_col_pct` = true, `show_expected` = true, `show_heatmap` = true, `show_row_pct` = true
- **Cumulative Frequency Tables** (`tab_cumulative_frequency`): `nbins` = 10
- **Diagnostic Accuracy** (`tab_diagnostic_accuracy`): `cutoff` = null
- **Distribution Summary** (`tab_distribution_summary`): `nbins` = 10
- **Effect Size Table** (`tab_effect_sizes`): no options
- **Frequency Tables** (`tab_frequency`): `nbins` = 10, `show_cumulative` = true
- **Multiple Testing Correction** (`tab_multiple_testing`): `corrections` = "all"
- **Odds Ratio & Relative Risk** (`tab_odds_ratio`): no options
- **Outlier Detection** (`tab_outliers`): `method` = "iqr", `threshold` = 1.5
- **Pivot Table** (`tab_pivot`): `aggfunc` = "mean"
- **Post-Hoc Comparisons** (`tab_posthoc`): `method` = "tukey"
- **Proportion Tables** (`tab_proportion`): no options
- **Regression Coefficients** (`tab_regression_coefficients`): `include_intercept` = true
- **Relative Frequency Tables** (`tab_relative_frequency`): `nbins` = 10
- **Taguchi Analysis (S/N Ratios)** (`taguchi_analysis`): `sn` = "larger"
- **Tobit Regression (Censored)** (`tobit_regression`): `alpha` = 0.05, `lower` = null, `upper` = null
- **Tolerance (Multicollinearity)** (`tolerance`): `alpha` = 0.05
- **Tolerance Interval** (`tolerance_interval`): `alpha` = 0.05, `confidence` = 0.95, `coverage` = 0.95, `method` = "normal", `sides` = "two"
- **Equivalence Test (TOST)** (`tost_equivalence`): `alpha` = 0.05, `delta` = 1.0
- **Data Transformation Explorer** (`transformation_explorer`): `alpha` = 0.05
- **Two-Sample Kolmogorov-Smirnov Test** (`two_sample_ks`): `alpha` = 0.05
- **Two-sample Proportion Test** (`two_sample_proportion`): `alpha` = 0.05
- **Two-way ANOVA** (`two_way_anova`): `alpha` = 0.05
- **Variance Inflation Factor (Multicollinearity)** (`vif`): `alpha` = 0.05
- **von Neumann Ratio Test (Randomness)** (`von_neumann`): `alpha` = 0.05
- **Weighted Kappa** (`weighted_kappa`): `alpha` = 0.05
- **Weighted Log-Rank Test** (`weighted_logrank`): `alpha` = 0.05, `gamma` = 0, `rho` = 1, `weights` = "logrank"
- **One-way Welch ANOVA** (`welch_anova`): `alpha` = 0.05
- **Welch's t-test (Unequal Variances)** (`welch_ttest`): `alpha` = 0.05, `tails` = "two"
- **White's Test (Heteroscedasticity)** (`white_test`): `alpha` = 0.05
- **Wilcoxon Signed-Rank Test (paired)** (`wilcoxon_paired`): `alpha` = 0.05, `method` = "auto", `tails` = "two"
- **Yuen's Trimmed t-test** (`yuen_ttest`): `alpha` = 0.05, `trim` = 0.2
- **Zero-Inflated Regression** (`zero_inflated_regression`): `model` = "poisson"

<!-- END release-defaults -->

---

## 6. Validation tiers

Regenerate with `python -m validation_tiers --write` (from `engine/`).

<!-- BEGIN tiers: generated by engine/validation_tiers.py; do not edit -->

How well each analysis is checked, derived from the evidence in this repository (`engine/validation_tiers.py`). The app shows the tier in each analysis dialog and on every result.

| Tier | Analyses | Meaning |
|---|---|---|
| **Validated** | 33 of 357 | Reproduces values printed in a published reference. |
| **Cross-checked** | 309 of 357 | An automated test compares its numbers with another calculation (another library, a formula, or an equivalent model). |
| **Experimental** | 15 of 357 | Not yet checked against an independent reference; check important results. |

A result's tier describes the analysis, not your data: a validated analysis can still be the wrong one for a question, and an experimental one may be right. Reports of wrong results are welcome and are treated as the most serious kind of bug.

### Validated

- **Bartlett's Test (Variance Homogeneity)** (`bartlett_test`): Bartlett's test (https://www.itl.nist.gov/div898/handbook/eda/section3/eda357.htm)
- **Brown-Forsythe Test (Variance Homogeneity)** (`brown_forsythe`): Levene's test (median) (https://www.itl.nist.gov/div898/handbook/eda/section3/eda35a.htm)
- **χ² Test for Population Variance** (`chi2_variance`): Chi-square test for a variance (https://www.itl.nist.gov/div898/handbook/eda/section3/eda358.htm)
- **Chi-Square Goodness-of-Fit Test** (`chi_square_gof`): Chi-square goodness of fit (Mendel's peas, 9:3:3:1) (Mendel (1866), dihybrid cross 315 : 108 : 101 : 32)
- **Chi-Square Test of Independence** (`chi_square_independence`): Chi-square test of independence (https://www.itl.nist.gov/div898/handbook/prc/section4/prc45.htm)
- **Summary Statistics** (`explore_summary`): NIST StRD univariate summary statistics (9 datasets)
- **F-Test for Two Variances** (`f_test_variances`): F-test for two variances (https://www.itl.nist.gov/div898/handbook/eda/section3/eda359.htm)
- **Fisher's Exact Test** (`fisher_exact_test`): Fisher's exact test (https://www.itl.nist.gov/div898/handbook/prc/section3/prc33.htm)
- **Fleiss' Kappa** (`fleiss_kappa`): Fleiss' kappa (psychiatric diagnoses, 6 raters) (Fleiss (1971), Measuring nominal scale agreement among many raters, Psychol Bull 76:378-382)
- **Grubbs' Test (Outlier Detection)** (`grubbs`): Grubbs' test (https://www.itl.nist.gov/div898/handbook/eda/section3/eda35h1.htm)
- **Student's t-test (Independent)** (`independent_ttest`): Two-sample t-test (https://www.itl.nist.gov/div898/handbook/eda/section3/eda353.htm)
- **Kendall's Tau-b** (`kendall_tau_b`): Kendall's tau (Hollander & Wolfe, Nonparametric Statistical Methods (1973))
- **Krippendorff's Alpha** (`krippendorff_alpha`): Krippendorff's alpha, nominal (reliability data with missing values) (Krippendorff (2011), Computing Krippendorff's alpha-reliability (worked example)); Krippendorff's alpha, ordinal (reliability data with missing values) (Krippendorff (2011), Computing Krippendorff's alpha-reliability (worked example)); Krippendorff's alpha, interval (reliability data with missing values) (Krippendorff (2011), Computing Krippendorff's alpha-reliability (worked example))
- **Kruskal-Wallis Test** (`kruskal_wallis`): Kruskal–Wallis test (https://www.itl.nist.gov/div898/handbook/prc/section4/prc41.htm)
- **Mann-Whitney U Test** (`mann_whitney`): Wilcoxon rank-sum / Mann–Whitney test (Hollander & Wolfe, Nonparametric Statistical Methods (1973))
- **McNemar's Test** (`mcnemar_test`): McNemar's test (presidential approval, two surveys) (Agresti, An Introduction to Categorical Data Analysis (2nd ed.), Section 2.2-2.3)
- **Multiple Linear Regression** (`multiple_linear_regression`): NIST StRD linear regression (11 datasets)
- **One-sample t-test** (`one_sample_ttest`): One-sample t-test and CI of the mean (https://www.itl.nist.gov/div898/handbook/eda/section3/eda352.htm)
- **One-way ANOVA** (`one_way_anova`): One-way ANOVA (3 groups) (https://www.itl.nist.gov/div898/handbook/prc/section4/prc433.htm); One-way ANOVA (4 groups) (https://www.itl.nist.gov/div898/handbook/prc/section4/prc436.htm); Tukey's method (https://www.itl.nist.gov/div898/handbook/prc/section4/prc471.htm); +1 more
- **Paired t-test** (`paired_ttest`): Paired t-test (Student's sleep data) (Fisher, Statistical Methods for Research Workers (1925), Section 24)
- **Generalized Linear Models (Logistic, Poisson, Negative Binomial, Gamma)** (`r_generalized_linear_model`): Logistic regression (low birth weight) (Hosmer & Lemeshow, Applied Logistic Regression (2nd ed.), Table 2.2); Dobson (1990) Poisson example (tests_auto/test_glm_model.py)
- **Generalized Mixed Models (Logistic, Poisson, Negative Binomial)** (`r_generalized_mixed_model`): lme4's published cbpp fit (tests_auto/test_glmm_model.py)
- **Linear Models (ANOVA, ANCOVA, Regression)** (`r_linear_model`): Two-way factorial ANOVA (battery life) (Montgomery, Design and Analysis of Experiments, Example 5.1)
- **Mixed Models (Repeated Measures, Clustered Data)** (`r_mixed_model`): Bates, Mächler, Bolker & Walker (2015) sleepstudy results (tests_auto/test_mixed_model.py)
- **Nonlinear Regression (Custom Model)** (`r_nonlinear_regression`): NIST StRD nonlinear regression (27 models, both starting points)
- **Survival Models (Cox Regression, Kaplan–Meier)** (`r_survival_model`): Gehan (1965) 6-MP leukaemia trial (tests_auto/test_survival_model.py)
- **Reference Intervals (CLSI EP28-A3c)** (`reference_intervals`): CLSI EP28-A3c nonparametric rank table (tests_auto/test_lab_methods.py)
- **Rosner's Test (Multiple Outliers)** (`rosner`): Generalized ESD (Rosner) test (https://www.itl.nist.gov/div898/handbook/eda/section3/eda35h3.htm)
- **Runs Test for Randomness** (`runs_test`): Runs test (https://www.itl.nist.gov/div898/handbook/eda/section3/eda35d.htm)
- **Odds Ratio & Relative Risk** (`tab_odds_ratio`): Odds ratio and relative risk (aspirin and heart attacks) (Agresti, An Introduction to Categorical Data Analysis (2nd ed.), Section 2.2-2.3)
- **Tolerance Interval** (`tolerance_interval`): Natrella (1963) and Odeh & Owen factor tables (tests_auto/test_spc_ts_extra.py)
- **Two-way ANOVA** (`two_way_anova`): Two-way ANOVA (https://www.itl.nist.gov/div898/handbook/prc/section4/prc438.htm)
- **Wilcoxon Signed-Rank Test (paired)** (`wilcoxon_paired`): Wilcoxon signed-rank test (Hamilton depression scale) (Hollander & Wolfe, Nonparametric Statistical Methods (1973))

### Cross-checked

- **Actuarial Life Table** (`actuarial_life_table`): tests_auto/test_cross_checks_batch4.py::test_actuarial_life_table_matches_the_formulas
- **Augmented Dickey-Fuller Test (Unit Root)** (`adf`): tests_auto/test_diag_indep_migration.py::test_adf_r_matches_statsmodels
- **ANCOVA** (`ancova`): tests_auto/test_r_migration.py::test_ancova_r_matches_statsmodels
- **Anderson-Darling Test (Normality)** (`anderson_darling`): tests_auto/test_diag_norm_migration.py::test_anderson_darling_r_matches_scipy
- **Ansari–Bradley Scale Test** (`ansari_bradley_test`): tests_auto/test_cross_checks_batch3.py::test_ansari_bradley_matches_scipy
- **ARIMA / SARIMA Forecast** (`arima_forecast`): tests_auto/test_cross_checks_batch4.py::test_arima_matches_r_arima_ml
- **Barnard's Exact Test** (`barnard_exact_test`): tests_auto/test_r_migration.py::test_barnard_r_matches_scipy
- **Bartlett's Test of Sphericity** (`bartlett_sphericity`): tests_auto/test_diag_outlier_migration.py::test_bartlett_sphericity_r_matches_numpy
- **Beta Regression** (`beta_regression`): tests_auto/test_extreg_migration.py::test_beta_r_matches_python
- **Binomial Test** (`binomial_test`): tests_auto/test_cross_checks_common.py::test_binomial_test_matches_scipy
- **Bland-Altman Analysis** (`bland_altman`): tests_auto/test_cross_checks_common.py::test_bland_altman_matches_the_formula
- **Bootstrap Confidence Intervals** (`bootstrap_ci`): tests_auto/test_cross_checks_batch5.py::test_bootstrap_ci_matches_scipy_percentile
- **Boschloo's Exact Test** (`boschloo_exact_test`): tests_auto/test_r_migration.py::test_boschloo_r_matches_scipy
- **Bowker Symmetry Test** (`bowker_test`): tests_auto/test_cross_checks_batch3.py::test_bowker_symmetry_matches_the_formula
- **Breslow–Day Test** (`breslow_day`): tests_auto/test_cross_checks_batch3.py::test_breslow_day_woolf_and_tarone_match_r
- **Breusch-Godfrey Test (Serial Correlation)** (`breusch_godfrey`): tests_auto/test_diag_indep_migration.py::test_breusch_godfrey_r_matches_statsmodels
- **Breusch-Pagan Test (Heteroscedasticity)** (`breusch_pagan`): tests_auto/test_cross_checks_common.py::test_breusch_pagan_matches_lmtest
- **Brunner-Munzel Test** (`brunner_munzel`): tests_auto/test_r_migration.py::test_brunner_munzel_r_matches_python_formula
- **Calibration Assessment** (`calibration`): tests_auto/test_regression_migration.py::test_calibration_is_a_logistic_recalibration
- **Canonical Correlation** (`canonical_correlation`): tests_auto/test_regression_migration.py::test_canonical_correlation_r_matches_numpy
- **Chi-Square Test (2×2)** (`chi_square_2x2`): tests_auto/test_r_migration.py::test_chi_square_2x2_r_matches_scipy
- **Chow Test (Structural Break)** (`chow_test`): tests_auto/test_diag_indep_migration.py::test_chow_r_matches_pooled_segment_formula
- **Cluster Analysis (K-Means)** (`cluster_analysis`): tests_auto/test_cross_checks_batch5.py::test_kmeans_reaches_rs_best_within_ss
- **Cochran-Mantel-Haenszel Test** (`cmh_test`): tests_auto/test_r_migration.py::test_cmh_r_matches_statsmodels
- **Cochran–Armitage Trend Test** (`cochran_armitage`): tests_auto/test_cross_checks_common.py::test_cochran_armitage_matches_the_formula
- **Cochran's C Test (Outlier Variance)** (`cochran_c`): tests_auto/test_audit_spc_graphs.py::test_cochran_c_critical_value_matches_the_published_table; tests_auto/test_diag_norm_migration.py::test_cochran_c_r_matches_python_formula
- **Cochran's Q Test** (`cochrans_q`): tests_auto/test_extra_tests.py::test_cochran_posthoc_pairs_match_mcnemar_exact; tests_auto/test_r_migration.py::test_cochrans_q_r_matches_statsmodels
- **Cohen's Kappa (Agreement Analysis)** (`cohens_kappa`): tests_auto/test_audit_catalog.py::test_cohens_kappa_ci_and_test_match_desctools_and_irr; tests_auto/test_cross_checks_common.py::test_cohens_kappa_matches_the_formula; tests_auto/test_extra_tests.py::test_cohens_kappa_reports_pabak
- **Condition Index (Multicollinearity)** (`condition_index`): tests_auto/test_diag_indep_migration.py::test_condition_index_r_matches_svd
- **Conger's Kappa (Multiple Raters)** (`conger_kappa`): tests_auto/test_extra_tests.py::test_conger_kappa_matches_irrcac
- **Cook's Distance (Influential Points)** (`cooks_distance`): tests_auto/test_diag_outlier_migration.py::test_cooks_r_matches_statsmodels
- **Cox Proportional Hazards Regression** (`cox_regression`): tests_auto/test_cross_checks_common.py::test_cox_regression_matches_coxph
- **Cramér–von Mises Test (Normality)** (`cramer_von_mises`): tests_auto/test_extra_tests.py::test_cramer_von_mises_matches_nortest
- **Cross-Correlation & Granger Causality** (`cross_correlation`): tests_auto/test_cross_checks_batch4.py::test_cross_correlation_and_granger_match_r
- **Cucconi Location–Scale Test** (`cucconi_test`): tests_auto/test_cross_checks_batch4.py::test_cucconi_statistic_matches_marozzis_formula
- **Curve Fitting (equation library, global fits, ROUT, interpolation)** (`curve_fit_pro`): tests_auto/test_curve_fit_pro.py::test_global_fit_shares_parameters_and_constraints_fix_them; tests_auto/test_curve_fit_pro.py::test_interpolation_inverts_the_curve; tests_auto/test_curve_fit_pro.py::test_matches_scipy_on_noisy_data; +5 more
- **Custom Tables (banners, nesting, significance letters)** (`custom_tables`): tests_auto/test_custom_tables.py::test_mean_letters_use_the_pooled_variance
- **D'Agostino-Pearson Test (Normality)** (`dagostino`): tests_auto/test_diag_norm_migration.py::test_dagostino_r_matches_scipy
- **Degradation Analysis (pseudo failure times)** (`degradation`): tests_auto/test_life_data.py::test_degradation_pseudo_failure_times
- **Deming Regression** (`deming_regression`): tests_auto/test_lab_methods_extra.py::test_deming_unweighted_matches_the_existing_estimator_and_weighted_tracks_cv_data; tests_auto/test_method_compare.py::test_deming_recovers_exact_line
- **DFBETAs (Influential Points)** (`dfbetas`): tests_auto/test_diag_outlier_migration.py::test_dfbetas_r_matches_statsmodels
- **DFFITS (Influential Points)** (`dffits`): tests_auto/test_diag_outlier_migration.py::test_dffits_r_matches_statsmodels
- **Linear Discriminant Analysis** (`discriminant_analysis`): tests_auto/test_cross_checks_batch3.py::test_lda_matches_mass_lda
- **Distance Correlation** (`distance_correlation`): tests_auto/test_corr_extra.py::test_distance_correlation_detects_nonlinear; tests_auto/test_r_migration.py::test_distance_r_matches_python
- **Desirability Optimisation (several responses)** (`doe_desirability`): tests_auto/test_doe_spc_more.py::test_desirability_finds_a_known_optimum
- **Dose–Response (4PL / 5PL)** (`dose_response`): tests_auto/test_cross_checks_batch5.py::test_four_parameter_logistic_matches_r_nls
- **Durbin-Watson Test (Autocorrelation)** (`durbin_watson`): tests_auto/test_diag_indep_migration.py::test_durbin_watson_r_matches_statsmodels
- **Effect Sizes (k Groups)** (`effect_size_generalized_eta`): tests_auto/test_cross_checks_common.py::test_k_group_effect_sizes_match_the_formulas
- **Effect Sizes (Two Groups)** (`effect_sizes_two_group`): tests_auto/test_effects.py::test_two_group_effect_sizes; tests_auto/test_rank_biserial_sign.py::test_rank_biserial_agrees_with_cliffs_delta
- **Boxplot** (`explore_boxplot`): tests_auto/test_cross_checks_batch6.py::test_explore_boxplot_scatter_and_qq_summaries
- **Correlation Matrix Heatmap** (`explore_corr_matrix`): tests_auto/test_cross_checks_batch5.py::test_explore_correlation_matrix_matches_pandas
- **Crosstabulation** (`explore_crosstab`): tests_auto/test_cross_checks_common.py::test_frequencies_and_crosstab_match_pandas
- **Frequencies** (`explore_frequencies`): tests_auto/test_cross_checks_common.py::test_frequencies_and_crosstab_match_pandas
- **Missing Values Profile** (`explore_missing`): tests_auto/test_cross_checks_batch5.py::test_explore_missing_profile_counts
- **Frequencies (Numeric, Binned)** (`explore_numeric_bins`): tests_auto/test_cross_checks_batch5.py::test_explore_binned_frequencies_match_numpy
- **Q-Q Plot (Normal)** (`explore_qq`): tests_auto/test_cross_checks_batch6.py::test_explore_boxplot_scatter_and_qq_summaries
- **Scatter / Scatter Matrix** (`explore_scatter`): tests_auto/test_cross_checks_batch6.py::test_explore_boxplot_scatter_and_qq_summaries
- **Descriptives by Group** (`explore_summary_by_group`): tests_auto/test_cross_checks_common.py::test_descriptives_by_group_match_pandas
- **Data Dictionary / Variable Summary** (`explore_variable_overview`): tests_auto/test_cross_checks_batch6.py::test_explore_variable_overview_counts
- **Factor Analysis (PCA / PAF)** (`factor_analysis`): tests_auto/test_cross_checks_batch5.py::test_principal_axis_factoring_matches_psych
- **Fagan Nomogram (post-test probability)** (`fagan`): tests_auto/test_cross_checks_batch4.py::test_fagan_nomogram_is_bayes_in_odds_form
- **Fisher–Freeman–Halton Exact Test (R×C)** (`fisher_freeman_halton`): tests_auto/test_exact.py::test_ffh_enumerates_and_runs
- **Fligner-Killeen Test (Variance Homogeneity)** (`fligner_killeen`): tests_auto/test_diag_norm_migration.py::test_fligner_killeen_r_matches_scipy
- **Friedman Test** (`friedman`): tests_auto/test_r_migration.py::test_friedman_r_matches_scipy
- **Goodness-of-Fit G-Test** (`g_test_gof`): tests_auto/test_r_migration.py::test_g_test_r_matches_formula
- **G-Test of Independence** (`g_test_independence`): tests_auto/test_extra_tests.py::test_g_test_independence_matches_desctools_and_scipy
- **Gwet's AC1** (`gwets_ac1`): tests_auto/test_cross_checks_common.py::test_gwet_ac1_matches_the_formula; tests_auto/test_gwet_message.py::test_message_matches_table_label
- **Hierarchical Clustering** (`hierarchical_clustering`): tests_auto/test_cross_checks_batch5.py::test_ward_clustering_matches_r_hclust
- **Hosmer-Lemeshow Test** (`hosmer_lemeshow`): tests_auto/test_regression_migration.py::test_hosmer_lemeshow_r_matches_pearson_form
- **Hotelling's T-Squared** (`hotelling_t2`): tests_auto/test_cross_checks_batch3.py::test_hotelling_two_sample_matches_the_formula
- **Intraclass Correlation Coefficient (ICC)** (`icc`): tests_auto/test_cross_checks_common.py::test_icc_matches_irr
- **Intra-Rater Reliability (Test-Retest)** (`intra_rater_reliability`): tests_auto/test_cross_checks_batch4.py::test_intra_rater_reliability_matches_scipy
- **IQR Method (Outlier Detection)** (`iqr_outliers`): tests_auto/test_diag_outlier_migration.py::test_iqr_r_matches_numpy
- **Jarque-Bera Test (Normality)** (`jarque_bera`): tests_auto/test_diag_norm_migration.py::test_jarque_bera_r_matches_scipy
- **Jonckheere-Terpstra Test** (`jonckheere_terpstra`): tests_auto/test_cross_checks_batch3.py::test_jonckheere_terpstra_matches_the_pair_count
- **Kaplan-Meier Survival Analysis** (`kaplan_meier`): tests_auto/test_cross_checks_common.py::test_kaplan_meier_and_log_rank_match_survival
- **Kendall's W (Coefficient of Concordance)** (`kendalls_w`): tests_auto/test_extra_tests.py::test_kendall_w_matches_irr_with_ties
- **Klotz Scale Test** (`klotz_test`): tests_auto/test_cross_checks_batch4.py::test_klotz_matches_the_normal_scores_formula
- **KPSS Test (Stationarity)** (`kpss`): tests_auto/test_diag_indep_migration.py::test_kpss_r_matches_statsmodels
- **Kolmogorov-Smirnov Test (Normality)** (`ks_normality`): tests_auto/test_audit_spc_graphs.py::test_ks_normality_python_and_r_both_use_lilliefors; tests_auto/test_diag_norm_migration.py::test_ks_normality_r_matches_python_lilliefors
- **Laboratory QC (Levey–Jennings, Westgard Rules, Sigma Metric)** (`lab_qc`): tests_auto/test_lab_methods.py::test_lab_qc_counts_rejections_and_the_sigma_metric
- **Lepage Location–Scale Test** (`lepage_test`): tests_auto/test_cross_checks_batch4.py::test_lepage_matches_wilcoxon_and_ansari_bradley_scores
- **Levene's Test (Variance Homogeneity)** (`levene_test`): tests_auto/test_diag_norm_migration.py::test_levene_r_matches_scipy
- **Leverage (Influential Points)** (`leverage`): tests_auto/test_diag_outlier_migration.py::test_leverage_r_matches_statsmodels
- **Life Data Analysis (Weibull, lognormal; censoring; B10 life; warranty)** (`life_data`): tests_auto/test_cross_checks_batch3.py::test_life_data_weibull_matches_r_survreg
- **Likelihood Ratio Analysis** (`likelihood_ratio`): tests_auto/test_cross_checks_batch3.py::test_likelihood_ratios_match_the_formula
- **Lin's Concordance Correlation** (`lins_concordance`): tests_auto/test_method_compare.py::test_lins_perfect_and_scaled_concordance
- **Ljung-Box Test (Autocorrelation)** (`ljung_box`): tests_auto/test_diag_indep_migration.py::test_ljung_box_r_matches_statsmodels
- **Bland–Altman Limits of Agreement (Proportional Bias)** (`loa_trend`): tests_auto/test_cross_checks_batch4.py::test_loa_trend_regression_matches_scipy
- **Log-Rank Test** (`log_rank`): tests_auto/test_cross_checks_common.py::test_kaplan_meier_and_log_rank_match_survival; tests_auto/test_status_12_coding.py::test_log_rank_on_lung_status_12
- **Logistic Regression** (`logistic_regression`): tests_auto/test_glm_migration.py::test_logistic_r_matches_statsmodels; tests_auto/test_logit_fallback.py::test_binary_logit_matches_r_glm; tests_auto/test_logit_fallback.py::test_text_outcome_r_matches_python_and_names_the_event
- **Mahalanobis Distance (Multivariate Outliers)** (`mahalanobis`): tests_auto/test_diag_outlier_migration.py::test_mahalanobis_r_matches_numpy; tests_auto/test_diag_outlier_migration.py::test_mcd_r_matches_sklearn_and_threshold
- **Mann-Kendall Trend Test** (`mann_kendall`): tests_auto/test_r_migration.py::test_mann_kendall_r_matches_python_formula
- **MANOVA** (`manova`): tests_auto/test_manova.py::test_manova_statistics_match_generalized_eigenvalues
- **Mardia's Test (Multivariate Normality)** (`mardia`): tests_auto/test_diag_norm_migration.py::test_mardia_r_matches_python_formula
- **Mauchly's Test of Sphericity** (`mauchly_sphericity`): tests_auto/test_diag_outlier_migration.py::test_mauchly_sphericity_python_matches_r_mauchly_test
- **Exact McNemar Test** (`mcnemar_exact_test`): tests_auto/test_exact.py::test_mcnemar_exact_matches_binom
- **Method Comparison Report (CLSI EP09: Bland–Altman, Passing–Bablok, Deming)** (`method_comparison`): tests_auto/test_lab_methods_extra.py::test_method_comparison_report_runs_on_each_scale
- **Mixed ANOVA (Between × Within)** (`mixed_anova`): tests_auto/test_cross_checks_common.py::test_mixed_anova_matches_r_aov
- **Mood Scale Test** (`mood_scale_test`): tests_auto/test_cross_checks_batch3.py::test_mood_scale_test_matches_scipy
- **Mood's Median Test** (`moods_median`): tests_auto/test_r_migration.py::test_moods_median_r_matches_scipy
- **Multiple Response Crosstabs** (`mr_crosstabs`): tests_auto/test_mr_sets.py::test_crosstab_hand_counts; tests_auto/test_mr_sets.py::test_crosstabs_against_r_survey
- **Multiple Response Frequencies** (`mr_frequencies`): tests_auto/test_mr_sets.py::test_frequencies_against_r_survey; tests_auto/test_mr_sets.py::test_no_response_cases_reported
- **Multinomial Logistic Regression** (`multinomial_logistic`): tests_auto/test_glm_migration.py::test_multinomial_r_matches_statsmodels; tests_auto/test_logit_fallback.py::test_multinomial_matches_nnet_multinom
- **Multinomial Test** (`multinomial_test`): tests_auto/test_cross_checks_batch3.py::test_multinomial_test_matches_scipy
- **Negative Binomial Regression** (`negative_binomial_regression`): tests_auto/test_ci_portability.py::test_negative_binomial_without_overdispersion_is_the_poisson_fit; tests_auto/test_glm_migration.py::test_negbin_r_matches_statsmodels
- **Nelson–Aalen Cumulative Hazard** (`nelson_aalen`): tests_auto/test_cross_checks_common.py::test_nelson_aalen_matches_the_hand_cumulative_hazard
- **Non-Inferiority Test** (`non_inferiority`): tests_auto/test_cross_checks_batch3.py::test_non_inferiority_matches_the_shifted_t_test
- **Nonlinear Curve Fit** (`nonlinear_curve_fit`): tests_auto/test_cross_checks_batch5.py::test_exponential_decay_matches_r_nls
- **NRI / IDI (reclassification)** (`nri_idi`): tests_auto/test_cross_checks_batch4.py::test_nri_and_idi_match_the_formulas
- **One-sample Proportion Test** (`one_sample_proportion`): tests_auto/test_r_migration.py::test_one_prop_r_matches_scipy
- **One-sample Wilcoxon Signed-Rank Test** (`one_sample_wilcoxon`): tests_auto/test_r_migration.py::test_one_sample_wilcoxon_r_matches_scipy
- **One-sample z-test** (`one_sample_z_test`): tests_auto/test_cross_checks_common.py::test_one_sample_z_test_matches_the_formula
- **Ordinal Logistic Regression** (`ordinal_logistic`): tests_auto/test_glm_migration.py::test_ordinal_r_matches_statsmodels
- **Page Test** (`page_test`): tests_auto/test_cross_checks_batch3.py::test_page_test_matches_scipy
- **Parametric Survival Model** (`parametric_survival`): tests_auto/test_cross_checks_batch4.py::test_parametric_survival_matches_r_survreg
- **Partial Correlation** (`partial_correlation`): tests_auto/test_corr_extra.py::test_partial_correlation_removes_confounder; tests_auto/test_r_migration.py::test_partial_r_matches_residual_formula
- **Passing-Bablok Regression** (`passing_bablok`): tests_auto/test_method_compare.py::test_passing_bablok_recovers_exact_line
- **PCA (Principal Component Analysis)** (`pca`): tests_auto/test_cross_checks_common.py::test_pca_eigenvalues_are_those_of_the_correlation_matrix
- **Pearson Correlation** (`pearson_correlation`): tests_auto/test_r_migration.py::test_pearson_r_matches_scipy; tests_auto/test_summary_input.py::test_pearson_synthesis_reproduces_requested_r
- **Penalised Regression (Ridge / Lasso / Elastic-Net)** (`penalized_regression`): tests_auto/test_extreg_migration.py::test_penalized_r_matches_sklearn
- **Permutation MANOVA** (`permutation_manova`): tests_auto/test_cross_checks_batch4.py::test_permutation_manova_pseudo_f_matches_vegan
- **Permutation Test** (`permutation_test`): tests_auto/test_cross_checks_batch4.py::test_permutation_test_matches_scipy
- **Pettitt Test (Change Point)** (`pettitt`): tests_auto/test_audit_spc_graphs.py::test_pettitt_matches_r_trend_and_caps_p; tests_auto/test_diag_indep_migration.py::test_pettitt_r_matches_rank_formula
- **Point-Biserial Correlation** (`point_biserial`): tests_auto/test_r_migration.py::test_point_biserial_r_matches_scipy
- **Poisson Goodness-of-Fit Test** (`poisson_gof`): tests_auto/test_cross_checks_batch3.py::test_poisson_gof_matches_the_pooled_chi_square
- **Poisson Regression** (`poisson_regression`): tests_auto/test_ci_portability.py::test_negative_binomial_without_overdispersion_is_the_poisson_fit; tests_auto/test_glm_migration.py::test_poisson_r_matches_statsmodels
- **Polynomial Regression** (`polynomial_regression`): tests_auto/test_cross_checks_common.py::test_polynomial_regression_matches_numpy
- **Post-hoc Tests (Between Groups)** (`posthoc`): tests_auto/test_cross_checks_batch3.py::test_between_group_post_hoc_methods_match_r; tests_auto/test_cross_checks_common.py::test_tukey_hsd_matches_r
- **Post-hoc Tests (Repeated Measures)** (`posthoc_repeated`): tests_auto/test_cross_checks_batch3.py::test_paired_post_hoc_holm_is_the_default_and_matches_scipy; tests_auto/test_cross_checks_batch3.py::test_repeated_measures_post_hoc_methods_match_r
- **Prediction Interval** (`prediction_interval`): tests_auto/test_cross_checks_common.py::test_prediction_interval_matches_statsmodels
- **Missing Values Report** (`prep_missing_profile`): tests_auto/test_cross_checks_prep.py::test_drop_missing_indicator_and_profile
- **Mediation & Moderation (PROCESS models 1, 4, 6, 7, 14)** (`process`): tests_auto/test_process_models.py::test_moderated_mediation_index; tests_auto/test_process_models.py::test_moderation_and_johnson_neyman; tests_auto/test_process_models.py::test_parallel_mediation_total_equals_direct_plus_indirect; +1 more
- **Q-Values (FDR)** (`q_values`): tests_auto/test_cross_checks_common.py::test_q_values_bh_column_matches_statsmodels
- **Attribute Agreement Analysis** (`quality_attribute_agreement`): tests_auto/test_cross_checks_batch5.py::test_attribute_agreement_kappas_match_sklearn
- **c-Chart (Defect Count)** (`quality_c_chart`): tests_auto/test_quality.py::test_c_chart_limits_golden
- **Process Capability (Cp/Cpk/Pp/Ppk)** (`quality_capability`): tests_auto/test_audit_spc_graphs.py::test_within_sigma_is_pooled_sd_over_c4; tests_auto/test_quality.py::test_capability_golden
- **CUSUM Control Chart** (`quality_cusum`): tests_auto/test_cross_checks_batch3.py::test_cusum_signals_where_the_tabular_cusum_crosses_h
- **EWMA Control Chart** (`quality_ewma`): tests_auto/test_audit_spc_graphs.py::test_ewma_draws_the_exact_time_varying_limits; tests_auto/test_cross_checks_batch4.py::test_ewma_chart_matches_the_recursion
- **Factorial Design Analysis** (`quality_factorial`): tests_auto/test_quality.py::test_factorial_recovers_effects
- **Gage Linearity & Bias** (`quality_gage_linearity`): tests_auto/test_cross_checks_batch5.py::test_gage_linearity_regresses_bias_on_the_reference
- **Gage R&R (Crossed ANOVA)** (`quality_gage_rr`): tests_auto/test_cross_checks_batch5.py::test_gage_rr_matches_the_crossed_anova_components
- **Hotelling T² Control Chart** (`quality_hotelling_t2_chart`): tests_auto/test_cross_checks_batch4.py::test_hotelling_t2_chart_uses_the_phase_one_beta_limit
- **Individuals & Moving Range (I-MR) Chart** (`quality_imr`): tests_auto/test_quality.py::test_imr_limits_golden
- **Multivariate EWMA (MEWMA) Chart** (`quality_mewma`): tests_auto/test_cross_checks_batch6.py::test_mewma_statistic_and_signals_match_the_recursion; tests_auto/test_quality.py::test_mewma_is_centred_on_the_mean
- **np-Chart (Number Defective)** (`quality_np_chart`): tests_auto/test_cross_checks_batch3.py::test_p_np_and_u_chart_limits_match_the_formulas
- **p-Chart (Proportion Defective)** (`quality_p_chart`): tests_auto/test_audit_spc_graphs.py::test_p_chart_draws_limits_that_vary_with_subgroup_size; tests_auto/test_cross_checks_batch3.py::test_p_np_and_u_chart_limits_match_the_formulas
- **Pareto Chart** (`quality_pareto`): tests_auto/test_cross_checks_batch4.py::test_pareto_table_matches_the_weighted_counts
- **Pre-Control Chart** (`quality_precontrol`): tests_auto/test_cross_checks_batch6.py::test_precontrol_zone_counts
- **Response Surface Analysis** (`quality_rsm`): tests_auto/test_cross_checks_batch5.py::test_response_surface_matches_statsmodels
- **Short-Run Z-MR Chart** (`quality_short_run`): tests_auto/test_cross_checks_batch4.py::test_short_run_chart_targets_and_sigmas
- **u-Chart (Defects per Unit)** (`quality_u_chart`): tests_auto/test_cross_checks_batch3.py::test_p_np_and_u_chart_limits_match_the_formulas
- **X̄-R Control Chart** (`quality_xbar_r`): tests_auto/test_quality.py::test_xbar_r_limits_golden
- **X̄-S Control Chart** (`quality_xbar_s`): tests_auto/test_quality.py::test_xbar_s_limits_golden
- **Zone Chart** (`quality_zone_chart`): tests_auto/test_cross_checks_batch4.py::test_zone_chart_bands_match_the_individuals_sigma
- **Quantile Regression** (`quantile_regression`): tests_auto/test_extreg_migration.py::test_quantile_r_matches_statsmodels
- **Accelerated Failure Time Model** (`r_aft`): tests_auto/test_cross_checks_batch5.py::test_weibull_aft_matches_a_hand_maximum_likelihood
- **Doubly-Robust AIPW** (`r_aipw`): tests_auto/test_cross_checks_batch6.py::test_aipw_matches_the_influence_function_formula
- **Alexander–Govern Test** (`r_alexander_govern`): tests_auto/test_cross_checks_common.py::test_alexander_govern_matches_scipy
- **Bangdiwala's B (Agreement Chart)** (`r_bangdiwala_b`): tests_auto/test_cross_checks_batch4.py::test_bangdiwala_b_matches_the_formula
- **Bayesian Contingency Table** (`r_bayes_contingency`): tests_auto/test_cross_checks_batch6.py::test_bayes_contingency_matches_gunel_dickey
- **Bayesian Correlation** (`r_bayes_correlation`): tests_auto/test_cross_checks_batch6.py::test_bayes_correlation_matches_the_exact_likelihood_integral
- **Bayesian Meta-Analysis (t-tests)** (`r_bayes_meta_ttest`): tests_auto/test_cross_checks_batch6.py::test_bayes_meta_t_matches_the_product_likelihood_integral
- **Bayesian Binomial Test** (`r_bayes_proportion`): tests_auto/test_cross_checks_batch6.py::test_bayes_proportion_matches_the_logistic_prior_integral
- **Bayesian Linear Regression** (`r_bayes_regression`): tests_auto/test_cross_checks_batch6.py::test_bayes_regression_and_subsets_match_the_zellner_siow_integral
- **Bayesian All-Subsets Regression** (`r_bayes_regression_subsets`): tests_auto/test_cross_checks_batch6.py::test_bayes_regression_and_subsets_match_the_zellner_siow_integral
- **Bayesian t-test** (`r_bayes_ttest`): tests_auto/test_bayes_toggle.py::test_two_group_t_test_toggle_equals_the_bayesian_t_test
- **Directional Bayesian t-test** (`r_bayes_ttest_directional`): tests_auto/test_cross_checks_batch6.py::test_directional_bayes_t_test_matches_the_jzs_integral
- **Bhapkar Test (Marginal Homogeneity)** (`r_bhapkar`): tests_auto/test_cross_checks_batch4.py::test_bhapkar_and_lehmacher_match_the_formulas
- **Brennan–Prediger Coefficient** (`r_brennan_prediger`): tests_auto/test_cross_checks_batch4.py::test_brennan_prediger_and_gwet_ac2_match_irrcac
- **Brown–Forsythe (ANOVA) Test** (`r_brown_forsythe_anova`): tests_auto/test_cross_checks_common.py::test_brown_forsythe_anova_matches_the_formula
- **Buishand Range Homogeneity Test** (`r_buishand`): tests_auto/test_cross_checks_batch4.py::test_buishand_and_snht_statistics_match_the_formulas
- **Baumgartner–Weiss–Schindler Test** (`r_bws_test`): tests_auto/test_cross_checks_batch3.py::test_bws_statistic_matches_scipy
- **Case-Crossover Analysis (Conditional Logistic)** (`r_case_crossover`): tests_auto/test_extra_tests.py::test_case_crossover_matches_the_conditional_likelihood_maximum
- **Cause-Specific Hazard Model** (`r_cause_specific`): tests_auto/test_cross_checks_batch5.py::test_cause_specific_cox_matches_statsmodels
- **Confirmatory Factor Analysis** (`r_cfa`): tests_auto/test_cross_checks_batch6.py::test_cfa_matches_direct_maximum_likelihood
- **Competing Risks: Cumulative Incidence and Gray's Test** (`r_competing_risks`): tests_auto/test_extra_tests.py::test_competing_risks_matches_aalen_johansen
- **Complex Samples (Survey Design: Means, Proportions, Crosstabs, Regression)** (`r_complex_samples`): tests_auto/test_complex_samples.py::test_design_based_regression_matches_the_cluster_sandwich; tests_auto/test_complex_samples.py::test_finite_population_correction_without_clusters; tests_auto/test_complex_samples.py::test_weighted_mean_and_total_with_linearised_ses; +2 more
- **Conover Squared-Ranks Test (Scale)** (`r_conover_squared_ranks`): tests_auto/test_cross_checks_batch4.py::test_conover_squared_ranks_matches_the_formula
- **Continuous Outcome by Group** (`r_continuous_table`): tests_auto/test_cross_checks_batch4.py::test_continuous_table_matches_welch; tests_auto/test_table1_group_tests.py::test_continuous_table_row_is_named_after_the_variable
- **Cox Frailty Model** (`r_cox_frailty`): tests_auto/test_cox_frailty.py::test_few_clusters_no_longer_fails; tests_auto/test_cox_frailty.py::test_many_clusters_matches_r
- **Cox–Stuart Trend Test** (`r_cox_stuart`): tests_auto/test_cross_checks_batch3.py::test_cox_stuart_matches_the_sign_test
- **Cox Model with Time-Varying Covariates** (`r_cox_time_varying`): tests_auto/test_cross_checks_batch6.py::test_time_varying_cox_matches_statsmodels_counting_process
- **Cross-tabulation Table** (`r_cross_table`): tests_auto/test_cross_checks_batch3.py::test_cross_table_uses_fisher_when_expected_counts_are_small
- **Two-Sample Cramér–von Mises Test** (`r_cvm_two_sample`): tests_auto/test_cross_checks_batch4.py::test_cramer_von_mises_two_sample_matches_scipy
- **Causal DAG (adjustment sets)** (`r_dag`): tests_auto/test_cross_checks_batch6.py::test_dag_adjustment_set_is_the_backdoor_set
- **Decision Curve Analysis** (`r_decision_curve`): tests_auto/test_cross_checks_batch6.py::test_decision_curve_net_benefit_matches_the_formula
- **Difference-in-Differences** (`r_did`): tests_auto/test_cross_checks_batch5.py::test_did_matches_ols_with_hc2
- **Differential Item Functioning** (`r_dif`): tests_auto/test_cross_checks_batch6.py::test_mantel_haenszel_dif_matches_the_formula
- **Durbin Test (Balanced Incomplete Blocks)** (`r_durbin`): tests_auto/test_cross_checks_batch4.py::test_complete_block_rank_tests_reduce_to_friedman
- **Exploratory Factor Analysis** (`r_efa`): tests_auto/test_cross_checks_batch5.py::test_ml_efa_matches_factanal
- **Estimated Marginal Means** (`r_emmeans_compare`): tests_auto/test_cross_checks_batch6.py::test_emmeans_match_the_cell_means_of_the_mixed_model
- **Epps–Singleton Test** (`r_epps_singleton`): tests_auto/test_cross_checks_batch6.py::test_epps_singleton_matches_scipy
- **Exact Test for Contingency Tables** (`r_exact_rxc`): tests_auto/test_cross_checks_batch4.py::test_exact_rxc_matches_full_enumeration
- **Exact Wilcoxon–Mann–Whitney Test** (`r_exact_wilcoxon`): tests_auto/test_cross_checks_batch3.py::test_exact_wilcoxon_matches_scipy_exact
- **Fine-Gray Competing-Risks Regression** (`r_finegray`): tests_auto/test_cross_checks_batch5.py::test_fine_gray_matches_cmprsk
- **Fligner–Policello Test** (`r_fligner_policello`): tests_auto/test_cross_checks_batch4.py::test_fligner_policello_matches_the_placement_formula
- **Generalized Estimating Equations** (`r_gee`): tests_auto/test_mixed_legacy.py::test_gee_does_not_depend_on_row_order
- **Generalized Estimating Equations (Population-Averaged GEE)** (`r_gee_model`): tests_auto/test_gee_model.py::test_exchangeable_matches_statsmodels; tests_auto/test_gee_model.py::test_independence_matches_statsmodels; tests_auto/test_gee_model.py::test_row_order_does_not_matter; +2 more
- **Goodman–Kruskal Gamma** (`r_goodman_kruskal_gamma`): tests_auto/test_cross_checks_common.py::test_goodman_kruskal_gamma_matches_pair_counts
- **Latent Growth Curve** (`r_growth`): tests_auto/test_cross_checks_batch6.py::test_linear_growth_model_matches_direct_maximum_likelihood
- **Gwet's AC2 (Weighted Agreement)** (`r_gwet_ac2`): tests_auto/test_cross_checks_batch4.py::test_brennan_prediger_and_gwet_ac2_match_irrcac
- **ICC — Average-Measures Reliability** (`r_icc_average`): tests_auto/test_cross_checks_batch4.py::test_average_measures_icc_match_the_anova_formulas
- **Item Analysis** (`r_item_analysis`): tests_auto/test_cross_checks_batch4.py::test_item_analysis_matches_alpha_and_corrected_item_total
- **k-Sample Anderson–Darling Test** (`r_k_sample_ad`): tests_auto/test_cross_checks_batch3.py::test_k_sample_anderson_darling_matches_scipy
- **Kendall's τ-c (Stuart's τ-c)** (`r_kendall_tau_c`): tests_auto/test_cross_checks_common.py::test_kendall_tau_c_matches_pair_counts
- **Lehmacher Test (Marginal Homogeneity)** (`r_lehmacher`): tests_auto/test_cross_checks_batch4.py::test_bhapkar_and_lehmacher_match_the_formulas
- **Linear Mixed Model** (`r_linear_mixed`): tests_auto/test_mixed_legacy.py::test_asymptotic_is_a_z_test_with_a_normal_interval; tests_auto/test_mixed_legacy.py::test_coefficients_match_the_mixed_model_dialog; tests_auto/test_mixed_legacy.py::test_kenward_roger_changes_the_df_and_the_inference; +5 more
- **MANCOVA — Multivariate Analysis of Covariance** (`r_mancova`): tests_auto/test_cross_checks_batch5.py::test_mancova_pillai_matches_statsmodels
- **Cox Martingale Residuals** (`r_martingale_residuals`): tests_auto/test_cross_checks_batch5.py::test_martingale_residuals_match_the_breslow_formula
- **Causal Mediation** (`r_mediation`): tests_auto/test_cross_checks_batch6.py::test_mediation_point_estimates_are_products_of_coefficients
- **Missing-Data Patterns** (`r_missing_patterns`): tests_auto/test_cross_checks_batch4.py::test_missing_patterns_count_missing_values
- **Mixed-Model Diagnostics** (`r_mixed_diagnostics`): tests_auto/test_cross_checks_batch6.py::test_mixed_diagnostics_icc_and_r2_match_the_variance_components
- **Cluster Influence** (`r_mixed_influence`): tests_auto/test_cross_checks_batch6.py::test_cluster_cooks_distance_matches_refits
- **Simple Slopes** (`r_mixed_slopes`): tests_auto/test_mixed_legacy.py::test_simple_slopes_match_the_interaction_model
- **Mixed Model for Repeated Measures** (`r_mmrm`): tests_auto/test_cross_checks_batch6.py::test_mmrm_unstructured_matches_nlme_gls
- **Moses Test of Extreme Reactions** (`r_moses_test`): tests_auto/test_cross_checks_batch6.py::test_moses_extreme_reactions_matches_the_formula
- **One-Sample Hotelling's T²** (`r_one_sample_hotelling`): tests_auto/test_cross_checks_batch3.py::test_one_sample_hotelling_matches_the_formula
- **Partial AUC (FPR range)** (`r_partial_auc`): tests_auto/test_cross_checks_batch5.py::test_partial_auc_matches_the_trapezoid_and_mcclish_correction
- **Phillips-Perron Unit-Root Test** (`r_phillips_perron`): tests_auto/test_cross_checks_batch6.py::test_phillips_perron_statistic_matches_the_formula
- **Pitman–Morgan Test for Paired Variances** (`r_pitman_morgan`): tests_auto/test_cross_checks_batch4.py::test_pitman_morgan_matches_the_formula
- **Polychoric Correlation** (`r_polychoric`): tests_auto/test_cross_checks_batch3.py::test_polychoric_matches_polycor
- **Polyserial Correlation** (`r_polyserial`): tests_auto/test_cross_checks_batch4.py::test_polyserial_matches_polycor
- **Prediction Model Validation** (`r_prediction_validate`): tests_auto/test_cross_checks_batch6.py::test_prediction_validation_apparent_indices
- **Propensity-Score Weighting** (`r_ps_weight`): tests_auto/test_cross_checks_batch5.py::test_ipw_ate_matches_the_hajek_estimator
- **Quade Test (Blocked)** (`r_quade`): tests_auto/test_cross_checks_batch4.py::test_quade_matches_the_formula
- **Rayleigh Test of Circular Uniformity** (`r_rayleigh_test`): tests_auto/test_cross_checks_batch3.py::test_rayleigh_test_matches_the_formula
- **Regression Table** (`r_regression_table`): tests_auto/test_cross_checks_batch3.py::test_regression_table_matches_r_glm
- **Reliability (omega / alpha)** (`r_reliability`): tests_auto/test_cross_checks_common.py::test_cronbach_alpha_matches_the_formula
- **Repeated-Measures MANOVA** (`r_rm_manova`): tests_auto/test_cross_checks_batch6.py::test_repeated_measures_manova_matches_statsmodels_on_differences
- **Restricted Mean Survival Time** (`r_rmst`): tests_auto/test_cross_checks_common.py::test_rmst_matches_the_area_under_kaplan_meier
- **ROC Comparison (DeLong)** (`r_roc_compare`): tests_auto/test_cross_checks_batch3.py::test_roc_comparison_matches_delong
- **Seasonal Mann-Kendall Trend Test** (`r_seasonal_mann_kendall`): tests_auto/test_cross_checks_batch4.py::test_seasonal_mann_kendall_matches_the_formula
- **Structural Equation Model** (`r_sem`): tests_auto/test_cross_checks_batch6.py::test_observed_path_model_equals_ols
- **Siegel–Tukey Test for Scale** (`r_siegel_tukey`): tests_auto/test_cross_checks_batch3.py::test_siegel_tukey_matches_the_rank_definition
- **Skillings–Mack Test** (`r_skillings_mack`): tests_auto/test_cross_checks_batch4.py::test_complete_block_rank_tests_reduce_to_friedman
- **Standard Normal Homogeneity Test (SNHT)** (`r_snht`): tests_auto/test_cross_checks_batch4.py::test_buishand_and_snht_statistics_match_the_formulas
- **Somers' D** (`r_somers_d`): tests_auto/test_cross_checks_common.py::test_somers_d_matches_pair_counts
- **Table 1 — Baseline Characteristics** (`r_summary_table`): tests_auto/test_cross_checks_batch3.py::test_summary_table_matches_the_underlying_tests; tests_auto/test_table1_group_tests.py::test_nonparametric_four_groups; tests_auto/test_table1_group_tests.py::test_parametric_four_groups; +1 more
- **Kaplan-Meier Curves (R)** (`r_survival_curves`): tests_auto/test_cross_checks_batch5.py::test_survival_curves_match_km_and_the_risk_set
- **Survival Summary Table** (`r_survival_table`): tests_auto/test_cross_checks_batch3.py::test_survival_table_matches_r_survfit
- **Breslow–Day Test with Tarone Correction** (`r_tarone_breslow_day`): tests_auto/test_cross_checks_batch3.py::test_breslow_day_woolf_and_tarone_match_r
- **Tetrachoric Correlation** (`r_tetrachoric`): tests_auto/test_cross_checks_batch3.py::test_tetrachoric_matches_the_two_step_estimate
- **Theil-Sen Slope Estimate** (`r_theil_sen`): tests_auto/test_cross_checks_batch3.py::test_theil_sen_and_mann_kendall_match_the_formulas
- **TOST — One-Sample Equivalence** (`r_tost_one`): tests_auto/test_cross_checks_batch3.py::test_one_sample_tost_matches_the_t_formulas
- **TOST — Paired Equivalence** (`r_tost_paired`): tests_auto/test_cross_checks_common.py::test_paired_tost_matches_two_one_sided_tests
- **TOST — Equivalence of Two Proportions** (`r_tost_prop`): tests_auto/test_cross_checks_batch5.py::test_tost_for_two_proportions_matches_the_wald_formulas
- **Univariate Regression (screening)** (`r_univariate_regression`): tests_auto/test_cross_checks_batch6.py::test_univariate_screening_regression_matches_logistic_fits
- **Van der Waerden Normal-Scores Test** (`r_van_der_waerden`): tests_auto/test_cross_checks_common.py::test_van_der_waerden_matches_the_formula
- **Watson's U² Test of Circular Uniformity** (`r_watson_u2`): tests_auto/test_cross_checks_batch4.py::test_watson_u2_matches_the_formula
- **Woolf Test (Homogeneity of Odds Ratios)** (`r_woolf`): tests_auto/test_cross_checks_batch3.py::test_breslow_day_woolf_and_tarone_match_r
- **Youden Index (optimal cutpoint)** (`r_youden_index`): tests_auto/test_cross_checks_batch3.py::test_youden_index_is_the_best_cutpoint
- **Yule's Q** (`r_yule_q`): tests_auto/test_cross_checks_common.py::test_yule_q_matches_the_formula
- **Yule's Y** (`r_yule_y`): tests_auto/test_cross_checks_batch4.py::test_yule_y_matches_the_formula
- **Zelen's Exact Test (Homogeneity of Odds Ratios)** (`r_zelen_test`): tests_auto/test_cross_checks_batch4.py::test_zelen_exact_test_matches_enumeration
- **Omnibus ECDF Two-Sample Tests (CvM, AD, KL)** (`r_zhang_two_sample`): tests_auto/test_cross_checks_batch6.py::test_omnibus_ecdf_statistics_match_their_definitions
- **Rainbow Test (Linearity)** (`rainbow_test`): tests_auto/test_diag_indep_migration.py::test_rainbow_r_matches_central_subset_formula
- **Kruskal–Wallis Rank ε²** (`rank_epsilon_squared`): tests_auto/test_cross_checks_common.py::test_k_group_effect_sizes_match_the_formulas
- **Repeated Measures ANOVA** (`repeated_measures_anova`): tests_auto/test_r_migration.py::test_rm_anova_r_matches_formula
- **Ramsey RESET Test (Specification)** (`reset_test`): tests_auto/test_diag_indep_migration.py::test_reset_r_matches_statsmodels
- **Robust Outlier Detection (MCD)** (`robust_outliers_mcd`): tests_auto/test_diag_outlier_migration.py::test_mcd_r_matches_sklearn_and_threshold
- **Robust Regression (M-estimator)** (`robust_regression`): tests_auto/test_cross_checks_common.py::test_robust_regression_matches_mass_rlm
- **ROC Criterion Analysis (cut-offs, likelihood ratios, predictive values)** (`roc_criteria`): tests_auto/test_lab_methods_extra.py::test_roc_criteria_by_hand
- **ROC Curve Analysis** (`roc_curve`): tests_auto/test_cross_checks_common.py::test_roc_auc_equals_the_mann_whitney_probability; tests_auto/test_roc_auc_ci.py::test_auc_delong_ci_matches_proc
- **Optimal ROC Cut-off (Youden, Liu, Closest-to-(0,1), Cost)** (`roc_cutpoints`): tests_auto/test_extra_tests.py::test_roc_cutpoints_match_a_brute_force_search
- **Seasonal Decomposition** (`seasonal_decomposition`): tests_auto/test_cross_checks_batch3.py::test_seasonal_decomposition_matches_r_decompose
- **SEM & MDC (Measurement Error)** (`sem_mdc`): tests_auto/test_cross_checks_batch4.py::test_sem_and_mdc_follow_from_the_icc
- **Semi-partial (Part) Correlation** (`semipartial_correlation`): tests_auto/test_r_migration.py::test_semipartial_r_matches_residual_formula
- **Sensitivity & Specificity Analysis** (`sensitivity_specificity`): tests_auto/test_cross_checks_common.py::test_sensitivity_and_specificity_match_the_counts
- **Shapiro–Francia Test (Normality)** (`shapiro_francia`): tests_auto/test_extra_tests.py::test_shapiro_francia_matches_nortest
- **Shapiro-Wilk Test (Normality)** (`shapiro_wilk`): tests_auto/test_diag_norm_migration.py::test_shapiro_wilk_r_matches_scipy
- **Sign Test (One-sample)** (`sign_test_one_sample`): tests_auto/test_r_migration.py::test_sign_one_r_matches_scipy
- **Sign Test (Paired)** (`sign_test_paired`): tests_auto/test_r_migration.py::test_sign_paired_r_matches_scipy
- **Simple Linear Regression** (`simple_linear_regression`): tests_auto/test_summary_input.py::test_slr_synthesis_reproduces_requested_slope
- **Spearman Rank Correlation** (`spearman_correlation`): tests_auto/test_r_migration.py::test_spearman_r_matches_scipy
- **Spectral Analysis (Periodogram)** (`spectral_analysis`): tests_auto/test_cross_checks_batch3.py::test_periodogram_matches_r_spec_pgram
- **Stuart-Maxwell Test** (`stuart_maxwell`): tests_auto/test_r_migration.py::test_stuart_maxwell_r_matches_formula
- **Inter-Rater Agreement** (`tab_agreement`): tests_auto/test_cross_checks_batch4.py::test_tabulation_agreement_kappa_matches_sklearn
- **One-Way ANOVA Table** (`tab_anova`): tests_auto/test_cross_checks_batch3.py::test_tabulation_anova_and_regression_match_scipy_and_statsmodels
- **2×2 Contingency Table** (`tab_crosstab_2x2`): tests_auto/test_cross_checks_batch3.py::test_tabulation_crosstabs_match_scipy
- **R×C Contingency Table** (`tab_crosstab_rxc`): tests_auto/test_cross_checks_batch3.py::test_tabulation_crosstabs_match_scipy
- **Cumulative Frequency Tables** (`tab_cumulative_frequency`): tests_auto/test_cross_checks_batch4.py::test_tabulation_relative_and_cumulative_frequencies
- **Diagnostic Accuracy** (`tab_diagnostic_accuracy`): tests_auto/test_cross_checks_batch3.py::test_tabulation_diagnostic_accuracy_gives_a_real_cutoff
- **Distribution Summary** (`tab_distribution_summary`): tests_auto/test_cross_checks_batch4.py::test_tabulation_distribution_summary_shape_statistics
- **Effect Size Table** (`tab_effect_sizes`): tests_auto/test_cross_checks_batch3.py::test_tabulation_effect_sizes_match_the_formulas
- **Frequency Tables** (`tab_frequency`): tests_auto/test_cross_checks_batch3.py::test_tabulation_frequency_and_proportion_tables_count_categories
- **Multiple Testing Correction** (`tab_multiple_testing`): tests_auto/test_cross_checks_batch3.py::test_tabulation_multiple_testing_matches_statsmodels
- **Outlier Detection** (`tab_outliers`): tests_auto/test_cross_checks_batch4.py::test_tabulation_outliers_follow_the_iqr_rule
- **Pivot Table** (`tab_pivot`): tests_auto/test_cross_checks_batch4.py::test_tabulation_pivot_matches_pandas
- **Post-Hoc Comparisons** (`tab_posthoc`): tests_auto/test_cross_checks_batch4.py::test_tabulation_tukey_matches_r
- **Proportion Tables** (`tab_proportion`): tests_auto/test_cross_checks_batch3.py::test_tabulation_frequency_and_proportion_tables_count_categories
- **Regression Coefficients** (`tab_regression_coefficients`): tests_auto/test_audit_epi_tabulation.py::test_tabulation_regression_ci_matches_statsmodels; tests_auto/test_cross_checks_batch3.py::test_tabulation_anova_and_regression_match_scipy_and_statsmodels
- **Relative Frequency Tables** (`tab_relative_frequency`): tests_auto/test_cross_checks_batch4.py::test_tabulation_relative_and_cumulative_frequencies
- **Taguchi Analysis (S/N Ratios)** (`taguchi_analysis`): tests_auto/test_cross_checks_batch5.py::test_taguchi_signal_to_noise_ratios
- **Tobit Regression (Censored)** (`tobit_regression`): tests_auto/test_extreg_migration.py::test_tobit_r_matches_python
- **Tolerance (Multicollinearity)** (`tolerance`): tests_auto/test_diag_indep_migration.py::test_tolerance_r_matches_inverse_vif
- **Equivalence Test (TOST)** (`tost_equivalence`): tests_auto/test_cross_checks_common.py::test_tost_matches_the_two_one_sided_tests
- **Data Transformation Explorer** (`transformation_explorer`): tests_auto/test_cross_checks_batch6.py::test_box_cox_lambda_matches_the_profile_likelihood
- **Two-Sample Kolmogorov-Smirnov Test** (`two_sample_ks`): tests_auto/test_r_migration.py::test_two_sample_ks_r_matches_scipy
- **Two-sample Proportion Test** (`two_sample_proportion`): tests_auto/test_r_migration.py::test_two_prop_r_matches_score_test
- **Variance Inflation Factor (Multicollinearity)** (`vif`): tests_auto/test_diag_indep_migration.py::test_vif_r_matches_statsmodels
- **von Neumann Ratio Test (Randomness)** (`von_neumann`): tests_auto/test_diag_indep_migration.py::test_von_neumann_r_matches_formula
- **Weighted Kappa** (`weighted_kappa`): tests_auto/test_cross_checks_common.py::test_weighted_kappa_matches_irr
- **Weighted Log-Rank Test** (`weighted_logrank`): tests_auto/test_cross_checks_batch4.py::test_weighted_logrank_matches_r_survdiff
- **One-way Welch ANOVA** (`welch_anova`): tests_auto/test_r_migration.py::test_welch_anova_r_matches_formula
- **Welch's t-test (Unequal Variances)** (`welch_ttest`): tests_auto/test_cross_checks_common.py::test_welch_ttest_matches_scipy
- **White's Test (Heteroscedasticity)** (`white_test`): tests_auto/test_cross_checks_batch3.py::test_white_test_matches_statsmodels
- **Yuen's Trimmed t-test** (`yuen_ttest`): tests_auto/test_cross_checks_common.py::test_yuen_trimmed_t_matches_scipy
- **Zero-Inflated Regression** (`zero_inflated_regression`): tests_auto/test_extreg_migration.py::test_zero_inflated_r_matches_statsmodels

### Experimental

- **Histogram (+ Normal Curve)** (`explore_histogram`)
- **Violin Plot** (`explore_violin`)
- **Exponential Smoothing (Holt–Winters)** (`exponential_smoothing`)
- **Bayesian ANOVA** (`r_bayes_anova`)
- **Bayesian General Linear Model** (`r_bayes_general`)
- **Bayesian Random-Effects Linear Model** (`r_bayes_mixed`)
- **Cox PH Assumptions (Schoenfeld)** (`r_cox_assumptions`)
- **Generalized Linear Mixed Model** (`r_glmm`)
- **Item Response Theory** (`r_irt`)
- **Multiple Imputation (pooled)** (`r_multiple_imputation`)
- **Ordinal Mixed Model** (`r_ordinal_mixed`)
- **Penalized Cox (Elastic Net)** (`r_penalized_cox`)
- **Calibration Curve** (`r_prediction_calibration`)
- **Propensity-Score Matching** (`r_ps_match`)
- **Time-Dependent ROC / AUC** (`r_tdroc`)

<!-- END tiers -->

---

## 7. Accuracy dossier

<!-- BEGIN dossier: generated by scripts/generate_validation_dossier.py; do not edit -->

**Generated:** 2026-12-04 · Mishkah Stats 0.9.0-beta.1 (84eba38) · engines used: Python, R · R library: 462 packages, library 4e7e14d31c

Every number below comes from the same analysis a user runs in the app, on
the [NIST Statistical Reference Datasets](https://www.itl.nist.gov/div898/strd/)
(StRD), whose certified results are computed to 15 significant digits, and on
[published worked examples](#published-worked-examples) computed by independent software.

**How to read it.** *LRE* (log relative error) is the number of significant
digits that agree with the certified value, capped at 15 (McCullough, *The
American Statistician* 52, 1998). A full-precision result passes at
9 digits for NIST's lower-difficulty datasets,
8 for average and 5 for higher (on ill-conditioned
problems with large residuals, such as Wampler5, about 6 digits is the limit of
any double-precision least-squares method, and the last digit varies by platform). Values
the app shows as rounded text are checked to the digits shown. Where the data
cannot be stored exactly as binary numbers (SmLs07–09 share 13 leading
digits), the bar is what exact arithmetic on the stored values reaches, minus
one digit; likewise where residuals are only a few hundred rounding units
(Lanczos1), for the residual sum of squares and the quantities built on it.
*Not supported* means the app has no analysis that computes that quantity yet.

**Nonlinear regression** runs NIST's model in *Nonlinear Regression (Custom Model)*
with the default Levenberg–Marquardt algorithm from both of NIST's starting points:
start 1 far from the solution, start 2 near it. Failing to converge is acceptable
when the app says so (*no convergence, reported*), as long as it never reports a
wrong answer as converged; every converged fit must meet the bar.

### Summary

| Result | Count |
|---|---|
| ✅ pass | 913 |
| ⚠️ no convergence (reported) | 34 |

**0 failures** across 58 NIST StRD datasets (831 certified values) and 29 published examples (116 published values).

| Suite | Dataset | Difficulty | Analysis | Min LRE | Result |
|---|---|---|---|---|---|
| Linear regression | Filip | higher | `multiple_linear_regression` | 7.2 | ✅ pass |
| Linear regression | Longley | higher | `multiple_linear_regression` | 11.1 | ✅ pass |
| Linear regression | NoInt1 | average | `multiple_linear_regression` | 14.2 | ✅ pass |
| Linear regression | NoInt2 | average | `multiple_linear_regression` | 14.6 | ✅ pass |
| Linear regression | Norris | lower | `multiple_linear_regression` | 13.3 | ✅ pass |
| Linear regression | Pontius | lower | `multiple_linear_regression` | 12.9 | ✅ pass |
| Linear regression | Wampler1 | higher | `multiple_linear_regression` | 9.3 | ✅ pass |
| Linear regression | Wampler2 | higher | `multiple_linear_regression` | 12.6 | ✅ pass |
| Linear regression | Wampler3 | higher | `multiple_linear_regression` | 9.6 | ✅ pass |
| Linear regression | Wampler4 | higher | `multiple_linear_regression` | 8.1 | ✅ pass |
| Linear regression | Wampler5 | higher | `multiple_linear_regression` | 6.1 | ✅ pass |
| One-way ANOVA | AtmWtAg | average | `one_way_anova` | 10.2 | ✅ pass |
| One-way ANOVA | SiRstv | lower | `one_way_anova` | 13.1 | ✅ pass |
| One-way ANOVA | SmLs01 | lower | `one_way_anova` | 15.0 | ✅ pass |
| One-way ANOVA | SmLs02 | lower | `one_way_anova` | 14.2 | ✅ pass |
| One-way ANOVA | SmLs03 | lower | `one_way_anova` | 12.8 | ✅ pass |
| One-way ANOVA | SmLs04 | average | `one_way_anova` | 10.1 | ✅ pass |
| One-way ANOVA | SmLs05 | average | `one_way_anova` | 9.9 | ✅ pass |
| One-way ANOVA | SmLs06 | average | `one_way_anova` | 9.9 | ✅ pass |
| One-way ANOVA | SmLs07 | higher | `one_way_anova` | 4.0 | ✅ pass |
| One-way ANOVA | SmLs08 | higher | `one_way_anova` | 3.9 | ✅ pass |
| One-way ANOVA | SmLs09 | higher | `one_way_anova` | 3.9 | ✅ pass |
| Univariate | Lew | lower | `explore_summary` | 14.7 | ✅ pass |
| Univariate | Lottery | lower | `explore_summary` | 14.9 | ✅ pass |
| Univariate | Mavro | lower | `explore_summary` | 13.1 | ✅ pass |
| Univariate | Michelso | average | `explore_summary` | 13.4 | ✅ pass |
| Univariate | NumAcc1 | lower | `explore_summary` | 15.0 | ✅ pass |
| Univariate | NumAcc2 | average | `explore_summary` | 15.0 | ✅ pass |
| Univariate | NumAcc3 | average | `explore_summary` | 9.5 | ✅ pass |
| Univariate | NumAcc4 | higher | `explore_summary` | 8.3 | ✅ pass |
| Univariate | PiDigits | lower | `explore_summary` | 15.0 | ✅ pass |
| Nonlinear regression | Bennett5 | higher | `r_nonlinear_regression` | 10.4 | ✅ pass |
| Nonlinear regression | BoxBOD | higher | `r_nonlinear_regression` | 10.4 | ✅ pass (start 1: no convergence, reported) |
| Nonlinear regression | Chwirut1 | lower | `r_nonlinear_regression` | 10.7 | ✅ pass |
| Nonlinear regression | Chwirut2 | lower | `r_nonlinear_regression` | 10.9 | ✅ pass |
| Nonlinear regression | DanWood | lower | `r_nonlinear_regression` | 11.1 | ✅ pass |
| Curve fit (built-in models) | DanWood | lower | `nonlinear_curve_fit` | 10.8 | ✅ pass |
| Nonlinear regression | Eckerle4 | higher | `r_nonlinear_regression` | 10.5 | ✅ pass (start 1: no convergence, reported) |
| Nonlinear regression | ENSO | average | `r_nonlinear_regression` | 10.5 | ✅ pass |
| Nonlinear regression | Gauss1 | lower | `r_nonlinear_regression` | 10.6 | ✅ pass |
| Nonlinear regression | Gauss2 | lower | `r_nonlinear_regression` | 10.3 | ✅ pass |
| Nonlinear regression | Gauss3 | average | `r_nonlinear_regression` | 10.5 | ✅ pass |
| Nonlinear regression | Hahn1 | average | `r_nonlinear_regression` | 10.5 | ✅ pass |
| Nonlinear regression | Kirby2 | average | `r_nonlinear_regression` | 10.5 | ✅ pass |
| Nonlinear regression | Lanczos1 | average | `r_nonlinear_regression` | 2.6 | ✅ pass |
| Nonlinear regression | Lanczos2 | average | `r_nonlinear_regression` | 10.1 | ✅ pass |
| Nonlinear regression | Lanczos3 | lower | `r_nonlinear_regression` | 10.5 | ✅ pass |
| Nonlinear regression | MGH09 | higher | `r_nonlinear_regression` | 10.4 | ✅ pass |
| Nonlinear regression | MGH10 | higher | `r_nonlinear_regression` | 10.9 | ✅ pass (start 1: no convergence, reported) |
| Nonlinear regression | MGH17 | average | `r_nonlinear_regression` | 10.6 | ✅ pass (start 1: no convergence, reported) |
| Nonlinear regression | Misra1a | lower | `r_nonlinear_regression` | 10.5 | ✅ pass |
| Nonlinear regression | Misra1b | lower | `r_nonlinear_regression` | 10.8 | ✅ pass |
| Nonlinear regression | Misra1c | average | `r_nonlinear_regression` | 10.6 | ✅ pass |
| Nonlinear regression | Misra1d | average | `r_nonlinear_regression` | 11.1 | ✅ pass |
| Curve fit (built-in models) | Misra1d | average | `nonlinear_curve_fit` | 11.1 | ✅ pass |
| Nonlinear regression | Nelson | average | `r_nonlinear_regression` | 10.6 | ✅ pass |
| Nonlinear regression | Rat42 | higher | `r_nonlinear_regression` | 10.4 | ✅ pass |
| Curve fit (built-in models) | Rat42 | higher | `nonlinear_curve_fit` | 9.7 | ✅ pass |
| Nonlinear regression | Rat43 | higher | `r_nonlinear_regression` | 10.7 | ✅ pass |
| Nonlinear regression | Roszman1 | average | `r_nonlinear_regression` | 10.9 | ✅ pass |
| Nonlinear regression | Thurber | higher | `r_nonlinear_regression` | 10.3 | ✅ pass |

### Published worked examples

Worked examples from the [NIST/SEMATECH e-Handbook of Statistical Methods](https://www.itl.nist.gov/div898/handbook/), computed with NIST's Dataplot. The Handbook prints
rounded (and sometimes truncated) values, so a value passes when the app's
result, rounded or truncated to the printed decimals, gives the printed number.
Examples on the Handbook's data files expose Dataplot's single precision (about six
significant digits), so they pass within a relative 1e-05; SciPy and R
reproduce the app's values on those data.

| Example | Handbook § | Analysis | Values | Result |
|---|---|---|---|---|
| Grubbs' test | [1.3.5.17.1](https://www.itl.nist.gov/div898/handbook/eda/section3/eda35h1.htm) | `grubbs` | 1 | ✅ pass |
| Generalized ESD (Rosner) test | [1.3.5.17.3](https://www.itl.nist.gov/div898/handbook/eda/section3/eda35h3.htm) | `rosner` | 20 | ✅ pass |
| Runs test | [1.3.5.13](https://www.itl.nist.gov/div898/handbook/eda/section3/eda35d.htm) | `runs_test` | 1 | ✅ pass |
| One-way ANOVA (3 groups) | [7.4.3.3](https://www.itl.nist.gov/div898/handbook/prc/section4/prc433.htm) | `one_way_anova` | 6 | ✅ pass |
| One-way ANOVA (4 groups) | [7.4.3.6](https://www.itl.nist.gov/div898/handbook/prc/section4/prc436.htm) | `one_way_anova` | 6 | ✅ pass |
| Tukey's method | [7.4.7.1](https://www.itl.nist.gov/div898/handbook/prc/section4/prc471.htm) | `one_way_anova` | 12 | ✅ pass |
| Kruskal–Wallis test | [7.4.1](https://www.itl.nist.gov/div898/handbook/prc/section4/prc41.htm) | `kruskal_wallis` | 1 | ✅ pass |
| Chi-square test of independence | [7.4.5](https://www.itl.nist.gov/div898/handbook/prc/section4/prc45.htm) | `chi_square_independence` | 3 | ✅ pass |
| Two-way ANOVA | [7.4.3.8](https://www.itl.nist.gov/div898/handbook/prc/section4/prc438.htm) | `two_way_anova` | 3 | ✅ pass |
| Fisher's exact test | [7.3.3](https://www.itl.nist.gov/div898/handbook/prc/section3/prc33.htm) | `fisher_exact_test` | 1 | ✅ pass |
| Two-sample t-test | [1.3.5.3](https://www.itl.nist.gov/div898/handbook/eda/section3/eda353.htm) | `independent_ttest` | 8 | ✅ pass |
| One-sample t-test and CI of the mean | [1.3.5.2](https://www.itl.nist.gov/div898/handbook/eda/section3/eda352.htm) | `one_sample_ttest` | 6 | ✅ pass |
| F-test for two variances | [1.3.5.9](https://www.itl.nist.gov/div898/handbook/eda/section3/eda359.htm) | `f_test_variances` | 5 | ✅ pass |
| Bartlett's test | [1.3.5.7](https://www.itl.nist.gov/div898/handbook/eda/section3/eda357.htm) | `bartlett_test` | 1 | ✅ pass |
| Levene's test (median) | [1.3.5.10](https://www.itl.nist.gov/div898/handbook/eda/section3/eda35a.htm) | `brown_forsythe` | 1 | ✅ pass |
| Chi-square test for a variance | [1.3.5.8](https://www.itl.nist.gov/div898/handbook/eda/section3/eda358.htm) | `chi2_variance` | 2 | ✅ pass |

### Known gaps found by this dossier

None: every certified and published value is computed and verified at full precision.

### Detail

#### Linear regression: Filip (higher difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| B0 estimate | -1467.4896142298 | -1467.48952955393 | 7.2 | ✅ pass |  |
| B1 estimate | -2772.17959193342 | -2772.17943273026 | 7.2 | ✅ pass |  |
| B2 estimate | -2316.37108160893 | -2316.37094918201 | 7.2 | ✅ pass |  |
| B3 estimate | -1127.97394098372 | -1127.97387680173 | 7.2 | ✅ pass |  |
| B4 estimate | -354.478233703349 | -354.478213627839 | 7.2 | ✅ pass |  |
| B5 estimate | -75.1242017393757 | -75.1241975034398 | 7.2 | ✅ pass |  |
| B6 estimate | -10.8753180355343 | -10.875317424686 | 7.3 | ✅ pass |  |
| B7 estimate | -1.06221498588947 | -1.06221492641491 | 7.3 | ✅ pass |  |
| B8 estimate | -0.0670191154593408 | -0.0670191117156704 | 7.3 | ✅ pass |  |
| B9 estimate | -0.00246781078275479 | -0.00246781064510901 | 7.3 | ✅ pass |  |
| B10 estimate | -4.02962525080404e-05 | -4.02962502619047e-05 | 7.3 | ✅ pass |  |
| B0 SE | 298.084530995537 | 298.084513347664 | 7.2 | ✅ pass |  |
| B1 SE | 559.77986547495 | 559.77983221303 | 7.2 | ✅ pass |  |
| B2 SE | 466.477572127796 | 466.477544411646 | 7.2 | ✅ pass |  |
| B3 SE | 227.204274477751 | 227.204261031023 | 7.2 | ✅ pass |  |
| B4 SE | 71.6478660875927 | 71.6478618803504 | 7.2 | ✅ pass |  |
| B5 SE | 15.28971787474 | 15.2897169873878 | 7.2 | ✅ pass |  |
| B6 SE | 2.23691159816033 | 2.23691147034184 | 7.2 | ✅ pass |  |
| B7 SE | 0.221624321934227 | 0.221624309511492 | 7.3 | ✅ pass |  |
| B8 SE | 0.0142363763154724 | 0.0142363755353935 | 7.3 | ✅ pass |  |
| B9 SE | 0.000535617408889821 | 0.000535617380293699 | 7.3 | ✅ pass |  |
| B10 SE | 8.96632837373868e-06 | 8.96632790873895e-06 | 7.3 | ✅ pass |  |
| Residual SD | 0.00334801051324544 | 0.00334801051120586 | 9.2 | ✅ pass |  |
| R² | 0.99672741618562 | 0.996727416189607 | 11.4 | ✅ pass |  |

#### Linear regression: Longley (higher difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| B0 estimate | -3482258.63459582 | -3482258.63459481 | 12.5 | ✅ pass |  |
| B1 estimate | 15.0618722713733 | 15.0618722712452 | 11.1 | ✅ pass |  |
| B2 estimate | -0.035819179292591 | -0.0358191792925504 | 11.9 | ✅ pass |  |
| B3 estimate | -2.02022980381683 | -2.02022980381642 | 12.7 | ✅ pass |  |
| B4 estimate | -1.03322686717359 | -1.03322686717356 | 13.5 | ✅ pass |  |
| B5 estimate | -0.0511041056535807 | -0.0511041056536663 | 11.8 | ✅ pass |  |
| B6 estimate | 1829.15146461355 | 1829.15146461304 | 12.6 | ✅ pass |  |
| B0 SE | 890420.383607373 | 890420.383607767 | 12.4 | ✅ pass |  |
| B1 SE | 84.9149257747669 | 84.9149257748018 | 12.4 | ✅ pass |  |
| B2 SE | 0.0334910077722432 | 0.0334910077722561 | 12.4 | ✅ pass |  |
| B3 SE | 0.488399681651699 | 0.488399681651928 | 12.3 | ✅ pass |  |
| B4 SE | 0.214274163161675 | 0.214274163161789 | 12.3 | ✅ pass |  |
| B5 SE | 0.22607320006937 | 0.226073200069474 | 12.3 | ✅ pass |  |
| B6 SE | 455.478499142212 | 455.478499142415 | 12.4 | ✅ pass |  |
| Residual SD | 304.854073561965 | 304.854073562107 | 12.3 | ✅ pass |  |
| R² | 0.995479004577296 | 0.995479004577291 | 14.3 | ✅ pass |  |

#### Linear regression: NoInt1 (average difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| B1 estimate | 2.07438016528926 | 2.07438016528926 | 15.0 | ✅ pass | regression through the origin (intercept off) |
| B1 SE | 0.0165289256198347 | 0.0165289256198348 | 14.2 | ✅ pass | regression through the origin (intercept off) |
| Residual SD | 3.56753034006338 | 3.56753034006339 | 14.6 | ✅ pass | regression through the origin (intercept off) |
| R² | 0.999365492298663 | 0.999365492298663 | 15.0 | ✅ pass | regression through the origin (intercept off) |

#### Linear regression: NoInt2 (average difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| B1 estimate | 0.727272727272727 | 0.727272727272727 | 15.0 | ✅ pass | regression through the origin (intercept off) |
| B1 SE | 0.0420827318078432 | 0.0420827318078433 | 14.6 | ✅ pass | regression through the origin (intercept off) |
| Residual SD | 0.369274472937998 | 0.369274472937999 | 14.6 | ✅ pass | regression through the origin (intercept off) |
| R² | 0.993348115299335 | 0.993348115299335 | 15.0 | ✅ pass | regression through the origin (intercept off) |

#### Linear regression: Norris (lower difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| B0 estimate | -0.262323073774029 | -0.262323073774041 | 13.3 | ✅ pass |  |
| B1 estimate | 1.00211681802045 | 1.00211681802045 | 15.0 | ✅ pass |  |
| B0 SE | 0.232818234301152 | 0.232818234301158 | 13.6 | ✅ pass |  |
| B1 SE | 0.000429796848199937 | 0.000429796848199946 | 13.7 | ✅ pass |  |
| Residual SD | 0.884796396144373 | 0.884796396144392 | 13.7 | ✅ pass |  |
| R² | 0.999993745883712 | 0.999993745883712 | 15.0 | ✅ pass |  |

#### Linear regression: Pontius (lower difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| B0 estimate | 0.000673565789473684 | 0.000673565789473675 | 13.9 | ✅ pass |  |
| B1 estimate | 7.32059160401003e-07 | 7.32059160401003e-07 | 15.0 | ✅ pass |  |
| B2 estimate | -3.16081871345029e-15 | -3.16081871345032e-15 | 14.0 | ✅ pass |  |
| B0 SE | 0.000107938612033077 | 0.000107938612033091 | 12.9 | ✅ pass |  |
| B1 SE | 1.57817399981659e-10 | 1.5781739998168e-10 | 12.9 | ✅ pass |  |
| B2 SE | 4.86652849992036e-17 | 4.86652849992101e-17 | 12.9 | ✅ pass |  |
| Residual SD | 0.000205177424076185 | 0.000205177424076212 | 12.9 | ✅ pass |  |
| R² | 0.999999900178537 | 0.999999900178537 | 15.0 | ✅ pass |  |

#### Linear regression: Wampler1 (higher difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| B0 estimate | 1 | 1.00000000008575 | 10.1 | ✅ pass |  |
| B1 estimate | 1 | 0.999999999521171 | 9.3 | ✅ pass |  |
| B2 estimate | 1 | 1.00000000014369 | 9.8 | ✅ pass |  |
| B3 estimate | 1 | 0.999999999984828 | 10.8 | ✅ pass |  |
| B4 estimate | 1 | 1.00000000000069 | 12.2 | ✅ pass |  |
| B5 estimate | 1 | 0.999999999999988 | 13.9 | ✅ pass |  |
| B0 SE | 0 | 7.94004935343737e-11 | 10.1 | ✅ pass |  |
| B1 SE | 0 | 8.71927174189133e-11 | 10.1 | ✅ pass |  |
| B2 SE | 0 | 2.87504092640564e-11 | 10.5 | ✅ pass |  |
| B3 SE | 0 | 3.74348702627973e-12 | 11.4 | ✅ pass |  |
| B4 SE | 0 | 2.0827167705809e-13 | 12.7 | ✅ pass |  |
| B5 SE | 0 | 4.14372538134021e-15 | 14.4 | ✅ pass |  |
| Residual SD | 0 | 8.70670419886641e-11 | 10.1 | ✅ pass |  |
| R² | 1 | 1 | 15.0 | ✅ pass |  |

#### Linear regression: Wampler2 (higher difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| B0 estimate | 1 | 1 | 15.0 | ✅ pass |  |
| B1 estimate | 0.1 | 0.0999999999999916 | 13.1 | ✅ pass |  |
| B2 estimate | 0.01 | 0.0100000000000024 | 12.6 | ✅ pass |  |
| B3 estimate | 0.001 | 0.000999999999999755 | 12.6 | ✅ pass |  |
| B4 estimate | 0.0001 | 0.000100000000000011 | 13.0 | ✅ pass |  |
| B5 estimate | 1e-05 | 9.99999999999981e-06 | 13.7 | ✅ pass |  |
| B0 SE | 0 | 1.90642989125325e-15 | 14.7 | ✅ pass |  |
| B1 SE | 0 | 2.09352354611061e-15 | 14.7 | ✅ pass |  |
| B2 SE | 0 | 6.90306031700333e-16 | 15.0 | ✅ pass |  |
| B3 SE | 0 | 8.98822569828088e-17 | 15.0 | ✅ pass |  |
| B4 SE | 0 | 5.00066602826713e-18 | 15.0 | ✅ pass |  |
| B5 SE | 0 | 9.94921010750624e-20 | 15.0 | ✅ pass |  |
| Residual SD | 0 | 2.09050604097735e-15 | 14.7 | ✅ pass |  |
| R² | 1 | 1 | 15.0 | ✅ pass |  |

#### Linear regression: Wampler3 (higher difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| B0 estimate | 1 | 1.00000000025351 | 9.6 | ✅ pass |  |
| B1 estimate | 1 | 0.999999999766224 | 9.6 | ✅ pass |  |
| B2 estimate | 1 | 1.00000000005066 | 10.3 | ✅ pass |  |
| B3 estimate | 1 | 0.9999999999953 | 11.3 | ✅ pass |  |
| B4 estimate | 1 | 1.00000000000021 | 12.7 | ✅ pass |  |
| B5 estimate | 1 | 0.999999999999996 | 14.4 | ✅ pass |  |
| B0 SE | 2152.3262467817 | 2152.32624678162 | 13.4 | ✅ pass |  |
| B1 SE | 2363.55173469681 | 2363.55173469666 | 13.2 | ✅ pass |  |
| B2 SE | 779.343524331583 | 779.343524331533 | 13.2 | ✅ pass |  |
| B3 SE | 101.47550755035 | 101.475507550343 | 13.2 | ✅ pass |  |
| B4 SE | 5.64566512170752 | 5.6456651217072 | 13.2 | ✅ pass |  |
| B5 SE | 0.112324854679312 | 0.112324854679306 | 13.3 | ✅ pass |  |
| Residual SD | 2360.14502379268 | 2360.14502379273 | 13.7 | ✅ pass |  |
| R² | 0.99999555902582 | 0.99999555902582 | 15.0 | ✅ pass |  |

#### Linear regression: Wampler4 (higher difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| B0 estimate | 1 | 0.99999999595263 | 8.4 | ✅ pass |  |
| B1 estimate | 1 | 1.00000000770832 | 8.1 | ✅ pass |  |
| B2 estimate | 1 | 0.999999997263545 | 8.6 | ✅ pass |  |
| B3 estimate | 1 | 1.00000000035738 | 9.4 | ✅ pass |  |
| B4 estimate | 1 | 0.999999999980503 | 10.7 | ✅ pass |  |
| B5 estimate | 1 | 1.00000000000038 | 12.4 | ✅ pass |  |
| B0 SE | 215232.62467817 | 215232.624678157 | 13.2 | ✅ pass |  |
| B1 SE | 236355.173469681 | 236355.173469661 | 13.1 | ✅ pass |  |
| B2 SE | 77934.3524331583 | 77934.3524331515 | 13.1 | ✅ pass |  |
| B3 SE | 10147.550755035 | 10147.5507550341 | 13.1 | ✅ pass |  |
| B4 SE | 564.566512170752 | 564.566512170707 | 13.1 | ✅ pass |  |
| B5 SE | 11.2324854679312 | 11.2324854679303 | 13.1 | ✅ pass |  |
| Residual SD | 236014.502379268 | 236014.502379268 | 15.0 | ✅ pass |  |
| R² | 0.957478440825662 | 0.957478440825662 | 15.0 | ✅ pass |  |

#### Linear regression: Wampler5 (higher difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| B0 estimate | 1 | 0.999999613016554 | 6.4 | ✅ pass |  |
| B1 estimate | 1 | 1.00000075459261 | 6.1 | ✅ pass |  |
| B2 estimate | 1 | 0.999999730637126 | 6.6 | ✅ pass |  |
| B3 estimate | 1 | 1.00000003521961 | 7.5 | ✅ pass |  |
| B4 estimate | 1 | 0.999999998077283 | 8.7 | ✅ pass |  |
| B5 estimate | 1 | 1.00000000003722 | 10.4 | ✅ pass |  |
| B0 SE | 21523262.467817 | 21523262.4678157 | 13.2 | ✅ pass |  |
| B1 SE | 23635517.3469681 | 23635517.3469661 | 13.1 | ✅ pass |  |
| B2 SE | 7793435.24331583 | 7793435.24331515 | 13.1 | ✅ pass |  |
| B3 SE | 1014755.0755035 | 1014755.07550341 | 13.1 | ✅ pass |  |
| B4 SE | 56456.6512170752 | 56456.6512170707 | 13.1 | ✅ pass |  |
| B5 SE | 1123.24854679312 | 1123.24854679303 | 13.1 | ✅ pass |  |
| Residual SD | 23601450.2379268 | 23601450.2379268 | 15.0 | ✅ pass |  |
| R² | 0.0022466892157494 | 0.0022466892157494 | 15.0 | ✅ pass |  |

#### One-way ANOVA: AtmWtAg (average difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| SS between | 3.638341875e-09 | 3.63834187479071e-09 | 10.2 | ✅ pass |  |
| MS between | 3.638341875e-09 | 3.63834187479071e-09 | 10.2 | ✅ pass |  |
| F | 15.946733567793 | 15.9467335666769 | 10.2 | ✅ pass |  |
| SS within | 1.04951729166667e-08 | 1.04951729167975e-08 | 10.9 | ✅ pass |  |
| MS within | 2.28155932971014e-10 | 2.28155932973859e-10 | 10.9 | ✅ pass |  |
| R² (= η²) | 0.257426544538321 | 0.257426544524942 | 10.3 | ✅ pass | derived from the reported table |
| Residual SD (√MS within) | 1.5104831444641e-05 | 1.51048314447351e-05 | 11.2 | ✅ pass | derived from the reported table |

#### One-way ANOVA: SiRstv (lower difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| SS between | 0.0511462616 | 0.0511462615999995 | 14.0 | ✅ pass |  |
| MS between | 0.0127865654 | 0.0127865653999999 | 14.0 | ✅ pass |  |
| F | 1.18046237440255 | 1.18046237440245 | 13.1 | ✅ pass |  |
| SS within | 0.21663656 | 0.216636560000016 | 13.1 | ✅ pass |  |
| MS within | 0.010831828 | 0.0108318280000008 | 13.1 | ✅ pass |  |
| R² (= η²) | 0.190999039051129 | 0.190999039051116 | 13.2 | ✅ pass | derived from the reported table |
| Residual SD (√MS within) | 0.104076068334656 | 0.10407606833466 | 13.4 | ✅ pass | derived from the reported table |

#### One-way ANOVA: SmLs01 (lower difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| SS between | 1.68 | 1.68 | 15.0 | ✅ pass |  |
| MS between | 0.21 | 0.21 | 15.0 | ✅ pass |  |
| F | 21 | 21 | 15.0 | ✅ pass |  |
| SS within | 1.8 | 1.8 | 15.0 | ✅ pass |  |
| MS within | 0.01 | 0.01 | 15.0 | ✅ pass |  |
| R² (= η²) | 0.482758620689655 | 0.482758620689655 | 15.0 | ✅ pass | derived from the reported table |
| Residual SD (√MS within) | 0.1 | 0.1 | 15.0 | ✅ pass | derived from the reported table |

#### One-way ANOVA: SmLs02 (lower difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| SS between | 16.08 | 16.0800000000001 | 14.2 | ✅ pass |  |
| MS between | 2.01 | 2.01000000000001 | 14.2 | ✅ pass |  |
| F | 201 | 201.000000000001 | 14.3 | ✅ pass |  |
| SS within | 18 | 18 | 15.0 | ✅ pass |  |
| MS within | 0.01 | 0.01 | 15.0 | ✅ pass |  |
| R² (= η²) | 0.471830985915493 | 0.471830985915495 | 14.5 | ✅ pass | derived from the reported table |
| Residual SD (√MS within) | 0.1 | 0.1 | 15.0 | ✅ pass | derived from the reported table |

#### One-way ANOVA: SmLs03 (lower difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| SS between | 160.08 | 160.079999999976 | 12.8 | ✅ pass |  |
| MS between | 20.01 | 20.009999999997 | 12.8 | ✅ pass |  |
| F | 2001 | 2000.99999999969 | 12.8 | ✅ pass |  |
| SS within | 180 | 180.000000000001 | 14.3 | ✅ pass |  |
| MS within | 0.01 | 0.0100000000000001 | 14.3 | ✅ pass |  |
| R² (= η²) | 0.470712773465067 | 0.470712773465028 | 13.1 | ✅ pass | derived from the reported table |
| Residual SD (√MS within) | 0.1 | 0.1 | 14.6 | ✅ pass | derived from the reported table |

#### One-way ANOVA: SmLs04 (average difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| SS between | 1.68 | 1.68000000014901 | 10.1 | ✅ pass |  |
| MS between | 0.21 | 0.210000000018626 | 10.1 | ✅ pass |  |
| F | 21 | 21.0000000007761 | 10.4 | ✅ pass |  |
| SS within | 1.8 | 1.80000000009313 | 10.3 | ✅ pass |  |
| MS within | 0.01 | 0.0100000000005174 | 10.3 | ✅ pass |  |
| R² (= η²) | 0.482758620689655 | 0.482758620698884 | 10.7 | ✅ pass | derived from the reported table |
| Residual SD (√MS within) | 0.1 | 0.100000000002587 | 10.6 | ✅ pass | derived from the reported table |

#### One-way ANOVA: SmLs05 (average difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| SS between | 16.08 | 16.0800000018255 | 9.9 | ✅ pass |  |
| MS between | 2.01 | 2.01000000022819 | 9.9 | ✅ pass |  |
| F | 201 | 201.00000001242 | 10.2 | ✅ pass |  |
| SS within | 18 | 18.0000000009313 | 10.3 | ✅ pass |  |
| MS within | 0.01 | 0.0100000000005174 | 10.3 | ✅ pass |  |
| R² (= η²) | 0.471830985915493 | 0.471830985930891 | 10.5 | ✅ pass | derived from the reported table |
| Residual SD (√MS within) | 0.1 | 0.100000000002587 | 10.6 | ✅ pass | derived from the reported table |

#### One-way ANOVA: SmLs06 (average difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| SS between | 160.08 | 160.080000018586 | 9.9 | ✅ pass |  |
| MS between | 20.01 | 20.0100000023232 | 9.9 | ✅ pass |  |
| F | 2001 | 2001.00000012879 | 10.2 | ✅ pass |  |
| SS within | 180 | 180.000000009313 | 10.3 | ✅ pass |  |
| MS within | 0.01 | 0.0100000000005174 | 10.3 | ✅ pass |  |
| R² (= η²) | 0.470712773465067 | 0.470712773481103 | 10.5 | ✅ pass | derived from the reported table |
| Residual SD (√MS within) | 0.1 | 0.100000000002587 | 10.6 | ✅ pass | derived from the reported table |

#### One-way ANOVA: SmLs07 (higher difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| SS between | 1.68 | 1.68015626940147 | 4.0 | ✅ pass | limited by binary storage of the data: exact arithmetic on the stored values reaches 4.0 digits |
| MS between | 0.21 | 0.210019533675184 | 4.0 | ✅ pass | limited by binary storage of the data: exact arithmetic on the stored values reaches 4.0 digits |
| F | 21 | 21.0008118878188 | 4.4 | ✅ pass | limited by binary storage of the data: exact arithmetic on the stored values reaches 4.4 digits |
| SS within | 1.8 | 1.80009783733459 | 4.3 | ✅ pass | limited by binary storage of the data: exact arithmetic on the stored values reaches 4.3 digits |
| MS within | 0.01 | 0.0100005435407477 | 4.3 | ✅ pass | limited by binary storage of the data: exact arithmetic on the stored values reaches 4.3 digits |
| R² (= η²) | 0.482758620689655 | 0.482768274347989 | 4.7 | ✅ pass | derived from the reported table |
| Residual SD (√MS within) | 0.1 | 0.10000271766681 | 4.6 | ✅ pass | derived from the reported table |

#### One-way ANOVA: SmLs08 (higher difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| SS between | 16.08 | 16.0819142842043 | 3.9 | ✅ pass | limited by binary storage of the data: exact arithmetic on the stored values reaches 3.9 digits |
| MS between | 2.01 | 2.01023928552554 | 3.9 | ✅ pass | limited by binary storage of the data: exact arithmetic on the stored values reaches 3.9 digits |
| F | 201 | 201.013004095949 | 4.2 | ✅ pass | limited by binary storage of the data: exact arithmetic on the stored values reaches 4.2 digits |
| SS within | 18 | 18.0009782462571 | 4.3 | ✅ pass | limited by binary storage of the data: exact arithmetic on the stored values reaches 4.3 digits |
| MS within | 0.01 | 0.0100005434701428 | 4.3 | ✅ pass | limited by binary storage of the data: exact arithmetic on the stored values reaches 4.3 digits |
| R² (= η²) | 0.471830985915493 | 0.471847108335397 | 4.5 | ✅ pass | derived from the reported table |
| Residual SD (√MS within) | 0.1 | 0.100002717313795 | 4.6 | ✅ pass | derived from the reported table |

#### One-way ANOVA: SmLs09 (higher difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| SS between | 160.08 | 160.099494435702 | 3.9 | ✅ pass | limited by binary storage of the data: exact arithmetic on the stored values reaches 3.9 digits |
| MS between | 20.01 | 20.0124368044628 | 3.9 | ✅ pass | limited by binary storage of the data: exact arithmetic on the stored values reaches 3.9 digits |
| F | 2001 | 2001.13492622066 | 4.2 | ✅ pass | limited by binary storage of the data: exact arithmetic on the stored values reaches 4.2 digits |
| SS within | 180 | 180.009782329195 | 4.3 | ✅ pass | limited by binary storage of the data: exact arithmetic on the stored values reaches 4.3 digits |
| MS within | 0.01 | 0.0100005434627331 | 4.3 | ✅ pass | limited by binary storage of the data: exact arithmetic on the stored values reaches 4.3 digits |
| R² (= η²) | 0.470712773465067 | 0.470729572443777 | 4.4 | ✅ pass | derived from the reported table |
| Residual SD (√MS within) | 0.1 | 0.100002717276747 | 4.6 | ✅ pass | derived from the reported table |

#### Univariate: Lew (lower difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| Mean | -177.435 | -177.435 | 15.0 | ✅ pass |  |
| SD (n − 1) | 277.332168044316 | 277.332168044316 | 15.0 | ✅ pass |  |
| Lag-1 autocorrelation | -0.307304800605679 | -0.30730480060568 | 14.7 | ✅ pass | option 'Lag-1 autocorrelation' on |

#### Univariate: Lottery (lower difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| Mean | 518.95871559633 | 518.95871559633 | 15.0 | ✅ pass |  |
| SD (n − 1) | 291.699727470969 | 291.699727470969 | 15.0 | ✅ pass |  |
| Lag-1 autocorrelation | -0.120948622967393 | -0.120948622967393 | 14.9 | ✅ pass | option 'Lag-1 autocorrelation' on |

#### Univariate: Mavro (lower difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| Mean | 2.001856 | 2.001856 | 15.0 | ✅ pass |  |
| SD (n − 1) | 0.000429123454003053 | 0.000429123454003085 | 13.1 | ✅ pass |  |
| Lag-1 autocorrelation | 0.937989183438248 | 0.937989183438241 | 14.1 | ✅ pass | option 'Lag-1 autocorrelation' on |

#### Univariate: Michelso (average difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| Mean | 299.8524 | 299.8524 | 15.0 | ✅ pass |  |
| SD (n − 1) | 0.0790105478190518 | 0.0790105478190507 | 13.8 | ✅ pass |  |
| Lag-1 autocorrelation | 0.535199668621283 | 0.535199668621263 | 13.4 | ✅ pass | option 'Lag-1 autocorrelation' on |

#### Univariate: NumAcc1 (lower difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| Mean | 10000002 | 10000002 | 15.0 | ✅ pass |  |
| SD (n − 1) | 1 | 1 | 15.0 | ✅ pass |  |
| Lag-1 autocorrelation | -0.5 | -0.5 | 15.0 | ✅ pass | option 'Lag-1 autocorrelation' on |

#### Univariate: NumAcc2 (average difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| Mean | 1.2 | 1.2 | 15.0 | ✅ pass |  |
| SD (n − 1) | 0.1 | 0.1 | 15.0 | ✅ pass |  |
| Lag-1 autocorrelation | -0.999 | -0.999 | 15.0 | ✅ pass | option 'Lag-1 autocorrelation' on |

#### Univariate: NumAcc3 (average difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| Mean | 1000000.2 | 1000000.2 | 15.0 | ✅ pass |  |
| SD (n − 1) | 0.1 | 0.100000000034925 | 9.5 | ✅ pass |  |
| Lag-1 autocorrelation | -0.999 | -0.998999999998836 | 11.9 | ✅ pass | option 'Lag-1 autocorrelation' on |

#### Univariate: NumAcc4 (higher difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| Mean | 10000000.2 | 10000000.2 | 15.0 | ✅ pass |  |
| SD (n − 1) | 0.1 | 0.100000000558794 | 8.3 | ✅ pass |  |
| Lag-1 autocorrelation | -0.999 | -0.998999999981374 | 10.7 | ✅ pass | option 'Lag-1 autocorrelation' on |

#### Univariate: PiDigits (lower difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| Mean | 4.5348 | 4.5348 | 15.0 | ✅ pass |  |
| SD (n − 1) | 2.86733906028871 | 2.86733906028871 | 15.0 | ✅ pass |  |
| Lag-1 autocorrelation | -0.00355099287237972 | -0.00355099287237972 | 15.0 | ✅ pass | option 'Lag-1 autocorrelation' on |

#### Nonlinear regression: Bennett5 (higher difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| b1 estimate · start 1 | -2523.5058043 | -2523.50580430367 | 11.8 | ✅ pass | NIST start 1 |
| b2 estimate · start 1 | 46.736564644 | 46.736564643572 | 11.0 | ✅ pass | NIST start 1 |
| b3 estimate · start 1 | 0.93218483193 | 0.932184831933005 | 11.5 | ✅ pass | NIST start 1 |
| b1 SE · start 1 | 297.15175411 | 297.151754111251 | 11.4 | ✅ pass | NIST start 1 |
| b2 SE · start 1 | 1.2448871856 | 1.24488718556128 | 10.5 | ✅ pass | NIST start 1 |
| b3 SE · start 1 | 0.020272299378 | 0.0202722993783667 | 10.7 | ✅ pass | NIST start 1 |
| Residual SS · start 1 | 0.00052404744073 | 0.000524047440726336 | 11.2 | ✅ pass | NIST start 1 |
| Residual SD · start 1 | 0.0018629312528 | 0.00186293125275526 | 10.6 | ✅ pass | NIST start 1 |
| b1 estimate · start 2 | -2523.5058043 | -2523.50580429983 | 13.2 | ✅ pass | NIST start 2 |
| b2 estimate · start 2 | 46.736564644 | 46.736564643556 | 11.0 | ✅ pass | NIST start 2 |
| b3 estimate · start 2 | 0.93218483193 | 0.932184831933267 | 11.5 | ✅ pass | NIST start 2 |
| b1 SE · start 2 | 297.15175411 | 297.151754107598 | 11.1 | ✅ pass | NIST start 2 |
| b2 SE · start 2 | 1.2448871856 | 1.24488718554785 | 10.4 | ✅ pass | NIST start 2 |
| b3 SE · start 2 | 0.020272299378 | 0.0202722993781611 | 11.1 | ✅ pass | NIST start 2 |
| Residual SS · start 2 | 0.00052404744073 | 0.00052404744072627 | 11.1 | ✅ pass | NIST start 2 |
| Residual SD · start 2 | 0.0018629312528 | 0.00186293125275514 | 10.6 | ✅ pass | NIST start 2 |

#### Nonlinear regression: BoxBOD (higher difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| b1 estimate · start 1 | 213.80940889 | — | — | ⚠️ no convergence (reported) | singular gradient at the estimates. The parameters cannot all be estimated from these data at these values: the starting values may be far from the solution, or |
| b2 estimate · start 1 | 0.54723748542 | — | — | ⚠️ no convergence (reported) | singular gradient at the estimates. The parameters cannot all be estimated from these data at these values: the starting values may be far from the solution, or |
| b1 SE · start 1 | 12.354515176 | — | — | ⚠️ no convergence (reported) | singular gradient at the estimates. The parameters cannot all be estimated from these data at these values: the starting values may be far from the solution, or |
| b2 SE · start 1 | 0.10455993237 | — | — | ⚠️ no convergence (reported) | singular gradient at the estimates. The parameters cannot all be estimated from these data at these values: the starting values may be far from the solution, or |
| Residual SS · start 1 | 1168.0088766 | — | — | ⚠️ no convergence (reported) | singular gradient at the estimates. The parameters cannot all be estimated from these data at these values: the starting values may be far from the solution, or |
| Residual SD · start 1 | 17.088072423 | — | — | ⚠️ no convergence (reported) | singular gradient at the estimates. The parameters cannot all be estimated from these data at these values: the starting values may be far from the solution, or |
| b1 estimate · start 2 | 213.80940889 | 213.809408890398 | 11.7 | ✅ pass | NIST start 2 |
| b2 estimate · start 2 | 0.54723748542 | 0.547237485419199 | 11.8 | ✅ pass | NIST start 2 |
| b1 SE · start 2 | 12.354515176 | 12.354515176476 | 10.4 | ✅ pass | NIST start 2 |
| b2 SE · start 2 | 0.10455993237 | 0.104559932370073 | 12.2 | ✅ pass | NIST start 2 |
| Residual SS · start 2 | 1168.0088766 | 1168.00887655555 | 10.4 | ✅ pass | NIST start 2 |
| Residual SD · start 2 | 17.088072423 | 17.088072423152 | 11.1 | ✅ pass | NIST start 2 |

#### Nonlinear regression: Chwirut1 (lower difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| b1 estimate · start 1 | 0.1902781837 | 0.190278183696359 | 10.7 | ✅ pass | NIST start 1 |
| b2 estimate · start 1 | 0.0061314004477 | 0.00613140044771104 | 11.7 | ✅ pass | NIST start 1 |
| b3 estimate · start 1 | 0.010530908399 | 0.0105309083989373 | 11.2 | ✅ pass | NIST start 1 |
| b1 SE · start 1 | 0.021938557035 | 0.0219385570347512 | 10.9 | ✅ pass | NIST start 1 |
| b2 SE · start 1 | 0.00034500025051 | 0.000345000250505298 | 10.9 | ✅ pass | NIST start 1 |
| b3 SE · start 1 | 0.00079281847748 | 0.000792818477478628 | 11.8 | ✅ pass | NIST start 1 |
| Residual SS · start 1 | 2384.4771393 | 2384.47713930935 | 11.4 | ✅ pass | NIST start 1 |
| Residual SD · start 1 | 3.361672132 | 3.3616721319595 | 10.9 | ✅ pass | NIST start 1 |
| b1 estimate · start 2 | 0.1902781837 | 0.190278183696359 | 10.7 | ✅ pass | NIST start 2 |
| b2 estimate · start 2 | 0.0061314004477 | 0.00613140044771104 | 11.7 | ✅ pass | NIST start 2 |
| b3 estimate · start 2 | 0.010530908399 | 0.0105309083989373 | 11.2 | ✅ pass | NIST start 2 |
| b1 SE · start 2 | 0.021938557035 | 0.0219385570347513 | 10.9 | ✅ pass | NIST start 2 |
| b2 SE · start 2 | 0.00034500025051 | 0.000345000250505298 | 10.9 | ✅ pass | NIST start 2 |
| b3 SE · start 2 | 0.00079281847748 | 0.000792818477478628 | 11.8 | ✅ pass | NIST start 2 |
| Residual SS · start 2 | 2384.4771393 | 2384.47713930935 | 11.4 | ✅ pass | NIST start 2 |
| Residual SD · start 2 | 3.361672132 | 3.3616721319595 | 10.9 | ✅ pass | NIST start 2 |

#### Nonlinear regression: Chwirut2 (lower difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| b1 estimate · start 1 | 0.16657666537 | 0.166576665368041 | 10.9 | ✅ pass | NIST start 1 |
| b2 estimate · start 1 | 0.0051653291286 | 0.0051653291285726 | 11.3 | ✅ pass | NIST start 1 |
| b3 estimate · start 1 | 0.012150007096 | 0.0121500070958296 | 10.9 | ✅ pass | NIST start 1 |
| b1 SE · start 1 | 0.03830328681 | 0.0383032868103316 | 11.1 | ✅ pass | NIST start 1 |
| b2 SE · start 1 | 0.00066621605126 | 0.000666216051264369 | 11.2 | ✅ pass | NIST start 1 |
| b3 SE · start 1 | 0.0015304234767 | 0.00153042347668564 | 11.0 | ✅ pass | NIST start 1 |
| Residual SS · start 1 | 513.04802941 | 513.048029406866 | 11.2 | ✅ pass | NIST start 1 |
| Residual SD · start 1 | 3.171713304 | 3.17171330395538 | 10.9 | ✅ pass | NIST start 1 |
| b1 estimate · start 2 | 0.16657666537 | 0.166576665368041 | 10.9 | ✅ pass | NIST start 2 |
| b2 estimate · start 2 | 0.0051653291286 | 0.0051653291285726 | 11.3 | ✅ pass | NIST start 2 |
| b3 estimate · start 2 | 0.012150007096 | 0.0121500070958296 | 10.9 | ✅ pass | NIST start 2 |
| b1 SE · start 2 | 0.03830328681 | 0.0383032868103316 | 11.1 | ✅ pass | NIST start 2 |
| b2 SE · start 2 | 0.00066621605126 | 0.00066621605126437 | 11.2 | ✅ pass | NIST start 2 |
| b3 SE · start 2 | 0.0015304234767 | 0.00153042347668564 | 11.0 | ✅ pass | NIST start 2 |
| Residual SS · start 2 | 513.04802941 | 513.048029406866 | 11.2 | ✅ pass | NIST start 2 |
| Residual SD · start 2 | 3.171713304 | 3.17171330395538 | 10.9 | ✅ pass | NIST start 2 |

#### Nonlinear regression: DanWood (lower difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| b1 estimate · start 1 | 0.76886226176 | 0.768862261764983 | 11.2 | ✅ pass | NIST start 1 |
| b2 estimate · start 1 | 3.8604055871 | 3.86040558707606 | 11.2 | ✅ pass | NIST start 1 |
| b1 SE · start 1 | 0.01828197386 | 0.0182819738601416 | 11.1 | ✅ pass | NIST start 1 |
| b2 SE · start 1 | 0.051726610913 | 0.0517266109128676 | 11.6 | ✅ pass | NIST start 1 |
| Residual SS · start 1 | 0.0043173084083 | 0.00431730840829108 | 11.7 | ✅ pass | NIST start 1 |
| Residual SD · start 1 | 0.032853114039 | 0.0328531140392014 | 11.2 | ✅ pass | NIST start 1 |
| b1 estimate · start 2 | 0.76886226176 | 0.768862261764983 | 11.2 | ✅ pass | NIST start 2 |
| b2 estimate · start 2 | 3.8604055871 | 3.86040558707606 | 11.2 | ✅ pass | NIST start 2 |
| b1 SE · start 2 | 0.01828197386 | 0.0182819738601416 | 11.1 | ✅ pass | NIST start 2 |
| b2 SE · start 2 | 0.051726610913 | 0.0517266109128676 | 11.6 | ✅ pass | NIST start 2 |
| Residual SS · start 2 | 0.0043173084083 | 0.00431730840829108 | 11.7 | ✅ pass | NIST start 2 |
| Residual SD · start 2 | 0.032853114039 | 0.0328531140392014 | 11.2 | ✅ pass | NIST start 2 |

#### Curve fit (built-in models): DanWood (lower difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| b1 estimate | 0.76886226176 | 0.768862261748654 | 10.8 | ✅ pass | app model 'power', reparameterised to NIST's form; app's own starting values |
| b2 estimate | 3.8604055871 | 3.86040558712269 | 11.2 | ✅ pass | app model 'power', reparameterised to NIST's form; app's own starting values |

#### Nonlinear regression: Eckerle4 (higher difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| b1 estimate · start 1 | 1.5543827178 | — | — | ⚠️ no convergence (reported) | the fit did not converge (relative offset 0.531 after 1000 iterations). Try other starting values, more iterations. |
| b2 estimate · start 1 | 4.0888321754 | — | — | ⚠️ no convergence (reported) | the fit did not converge (relative offset 0.531 after 1000 iterations). Try other starting values, more iterations. |
| b3 estimate · start 1 | 451.54121844 | — | — | ⚠️ no convergence (reported) | the fit did not converge (relative offset 0.531 after 1000 iterations). Try other starting values, more iterations. |
| b1 SE · start 1 | 0.015408051163 | — | — | ⚠️ no convergence (reported) | the fit did not converge (relative offset 0.531 after 1000 iterations). Try other starting values, more iterations. |
| b2 SE · start 1 | 0.046803020753 | — | — | ⚠️ no convergence (reported) | the fit did not converge (relative offset 0.531 after 1000 iterations). Try other starting values, more iterations. |
| b3 SE · start 1 | 0.046800518816 | — | — | ⚠️ no convergence (reported) | the fit did not converge (relative offset 0.531 after 1000 iterations). Try other starting values, more iterations. |
| Residual SS · start 1 | 0.0014635887487 | — | — | ⚠️ no convergence (reported) | the fit did not converge (relative offset 0.531 after 1000 iterations). Try other starting values, more iterations. |
| Residual SD · start 1 | 0.0067629245447 | — | — | ⚠️ no convergence (reported) | the fit did not converge (relative offset 0.531 after 1000 iterations). Try other starting values, more iterations. |
| b1 estimate · start 2 | 1.5543827178 | 1.55438271775261 | 10.5 | ✅ pass | NIST start 2 |
| b2 estimate · start 2 | 4.0888321754 | 4.08883217542301 | 11.2 | ✅ pass | NIST start 2 |
| b3 estimate · start 2 | 451.54121844 | 451.541218436145 | 11.1 | ✅ pass | NIST start 2 |
| b1 SE · start 2 | 0.015408051163 | 0.0154080511634941 | 10.5 | ✅ pass | NIST start 2 |
| b2 SE · start 2 | 0.046803020753 | 0.0468030207533165 | 11.2 | ✅ pass | NIST start 2 |
| b3 SE · start 2 | 0.046800518816 | 0.0468005188164465 | 11.0 | ✅ pass | NIST start 2 |
| Residual SS · start 2 | 0.0014635887487 | 0.00146358874872747 | 10.7 | ✅ pass | NIST start 2 |
| Residual SD · start 2 | 0.0067629245447 | 0.00676292454473163 | 11.3 | ✅ pass | NIST start 2 |

#### Nonlinear regression: ENSO (average difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| b1 estimate · start 1 | 10.510749193 | 10.5107491927714 | 10.7 | ✅ pass | NIST start 1 |
| b2 estimate · start 1 | 3.0762128085 | 3.07621280853842 | 10.9 | ✅ pass | NIST start 1 |
| b3 estimate · start 1 | 0.53280138227 | 0.532801382265887 | 11.1 | ✅ pass | NIST start 1 |
| b4 estimate · start 1 | 44.3110887 | 44.3110887002256 | 11.3 | ✅ pass | NIST start 1 |
| b5 estimate · start 1 | -1.6231428586 | -1.62314285862602 | 10.8 | ✅ pass | NIST start 1 |
| b6 estimate · start 1 | 0.52554493756 | 0.525544937559529 | 12.0 | ✅ pass | NIST start 1 |
| b7 estimate · start 1 | 26.88761444 | 26.8876144400303 | 11.9 | ✅ pass | NIST start 1 |
| b8 estimate · start 1 | 0.21232288488 | 0.212322884886619 | 10.5 | ✅ pass | NIST start 1 |
| b9 estimate · start 1 | 1.4966870418 | 1.49668704183085 | 10.7 | ✅ pass | NIST start 1 |
| b1 SE · start 1 | 0.17488832467 | 0.17488832467069 | 11.4 | ✅ pass | NIST start 1 |
| b2 SE · start 1 | 0.24310052139 | 0.243100521390736 | 11.5 | ✅ pass | NIST start 1 |
| b3 SE · start 1 | 0.24354686618 | 0.243546866180584 | 11.6 | ✅ pass | NIST start 1 |
| b4 SE · start 1 | 0.94408025976 | 0.944080259764815 | 11.3 | ✅ pass | NIST start 1 |
| b5 SE · start 1 | 0.28078369611 | 0.280783696106131 | 10.9 | ✅ pass | NIST start 1 |
| b6 SE · start 1 | 0.48073701119 | 0.480737011187075 | 11.2 | ✅ pass | NIST start 1 |
| b7 SE · start 1 | 0.4161293913 | 0.416129391295276 | 10.9 | ✅ pass | NIST start 1 |
| b8 SE · start 1 | 0.51460022911 | 0.514600229111099 | 11.7 | ✅ pass | NIST start 1 |
| b9 SE · start 1 | 0.25434468893 | 0.254344688932392 | 11.0 | ✅ pass | NIST start 1 |
| Residual SS · start 1 | 788.53978668 | 788.539786682912 | 11.4 | ✅ pass | NIST start 1 |
| Residual SD · start 1 | 2.2269642403 | 2.22696424029787 | 12.0 | ✅ pass | NIST start 1 |
| b1 estimate · start 2 | 10.510749193 | 10.5107491927714 | 10.7 | ✅ pass | NIST start 2 |
| b2 estimate · start 2 | 3.0762128085 | 3.07621280853847 | 10.9 | ✅ pass | NIST start 2 |
| b3 estimate · start 2 | 0.53280138227 | 0.532801382265933 | 11.1 | ✅ pass | NIST start 2 |
| b4 estimate · start 2 | 44.3110887 | 44.3110887002222 | 11.3 | ✅ pass | NIST start 2 |
| b5 estimate · start 2 | -1.6231428586 | -1.62314285862645 | 10.8 | ✅ pass | NIST start 2 |
| b6 estimate · start 2 | 0.52554493756 | 0.52554493755863 | 11.6 | ✅ pass | NIST start 2 |
| b7 estimate · start 2 | 26.88761444 | 26.8876144400265 | 12.0 | ✅ pass | NIST start 2 |
| b8 estimate · start 2 | 0.21232288488 | 0.212322884883218 | 10.8 | ✅ pass | NIST start 2 |
| b9 estimate · start 2 | 1.4966870418 | 1.49668704183135 | 10.7 | ✅ pass | NIST start 2 |
| b1 SE · start 2 | 0.17488832467 | 0.174888324670691 | 11.4 | ✅ pass | NIST start 2 |
| b2 SE · start 2 | 0.24310052139 | 0.243100521390736 | 11.5 | ✅ pass | NIST start 2 |
| b3 SE · start 2 | 0.24354686618 | 0.243546866180583 | 11.6 | ✅ pass | NIST start 2 |
| b4 SE · start 2 | 0.94408025976 | 0.944080259764512 | 11.3 | ✅ pass | NIST start 2 |
| b5 SE · start 2 | 0.28078369611 | 0.280783696105994 | 10.8 | ✅ pass | NIST start 2 |
| b6 SE · start 2 | 0.48073701119 | 0.480737011187128 | 11.2 | ✅ pass | NIST start 2 |
| b7 SE · start 2 | 0.4161293913 | 0.416129391295094 | 10.9 | ✅ pass | NIST start 2 |
| b8 SE · start 2 | 0.51460022911 | 0.514600229111135 | 11.7 | ✅ pass | NIST start 2 |
| b9 SE · start 2 | 0.25434468893 | 0.254344688932112 | 11.1 | ✅ pass | NIST start 2 |
| Residual SS · start 2 | 788.53978668 | 788.539786682912 | 11.4 | ✅ pass | NIST start 2 |
| Residual SD · start 2 | 2.2269642403 | 2.22696424029787 | 12.0 | ✅ pass | NIST start 2 |

#### Nonlinear regression: Gauss1 (lower difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| b1 estimate · start 1 | 98.778210871 | 98.7782108710307 | 12.5 | ✅ pass | NIST start 1 |
| b2 estimate · start 1 | 0.010497276517 | 0.0104972765171685 | 10.8 | ✅ pass | NIST start 1 |
| b3 estimate · start 1 | 100.48990633 | 100.489906329565 | 11.4 | ✅ pass | NIST start 1 |
| b4 estimate · start 1 | 67.481111276 | 67.4811112763195 | 11.3 | ✅ pass | NIST start 1 |
| b5 estimate · start 1 | 23.12977336 | 23.1297733596586 | 10.8 | ✅ pass | NIST start 1 |
| b6 estimate · start 1 | 71.994503004 | 71.9945030037336 | 11.4 | ✅ pass | NIST start 1 |
| b7 estimate · start 1 | 178.99805021 | 178.998050207264 | 10.8 | ✅ pass | NIST start 1 |
| b8 estimate · start 1 | 18.389389025 | 18.389389025487 | 10.6 | ✅ pass | NIST start 1 |
| b1 SE · start 1 | 0.5752731273 | 0.575273127301782 | 11.5 | ✅ pass | NIST start 1 |
| b2 SE · start 1 | 0.00011406289017 | 0.000114062890172619 | 10.6 | ✅ pass | NIST start 1 |
| b3 SE · start 1 | 0.58831775752 | 0.588317757521482 | 11.6 | ✅ pass | NIST start 1 |
| b4 SE · start 1 | 0.10460593412 | 0.104605934120456 | 11.4 | ✅ pass | NIST start 1 |
| b5 SE · start 1 | 0.17439951146 | 0.174399511462175 | 10.9 | ✅ pass | NIST start 1 |
| b6 SE · start 1 | 0.62622793913 | 0.626227939129886 | 12.7 | ✅ pass | NIST start 1 |
| b7 SE · start 1 | 0.12436988217 | 0.124369882170473 | 11.4 | ✅ pass | NIST start 1 |
| b8 SE · start 1 | 0.20134312832 | 0.201343128321758 | 11.1 | ✅ pass | NIST start 1 |
| Residual SS · start 1 | 1315.8222432 | 1315.82224320338 | 11.6 | ✅ pass | NIST start 1 |
| Residual SD · start 1 | 2.331798018 | 2.3317980179913 | 11.4 | ✅ pass | NIST start 1 |
| b1 estimate · start 2 | 98.778210871 | 98.7782108710307 | 12.5 | ✅ pass | NIST start 2 |
| b2 estimate · start 2 | 0.010497276517 | 0.0104972765171685 | 10.8 | ✅ pass | NIST start 2 |
| b3 estimate · start 2 | 100.48990633 | 100.489906329565 | 11.4 | ✅ pass | NIST start 2 |
| b4 estimate · start 2 | 67.481111276 | 67.4811112763195 | 11.3 | ✅ pass | NIST start 2 |
| b5 estimate · start 2 | 23.12977336 | 23.1297733596586 | 10.8 | ✅ pass | NIST start 2 |
| b6 estimate · start 2 | 71.994503004 | 71.9945030037336 | 11.4 | ✅ pass | NIST start 2 |
| b7 estimate · start 2 | 178.99805021 | 178.998050207264 | 10.8 | ✅ pass | NIST start 2 |
| b8 estimate · start 2 | 18.389389025 | 18.389389025487 | 10.6 | ✅ pass | NIST start 2 |
| b1 SE · start 2 | 0.5752731273 | 0.575273127301782 | 11.5 | ✅ pass | NIST start 2 |
| b2 SE · start 2 | 0.00011406289017 | 0.000114062890172619 | 10.6 | ✅ pass | NIST start 2 |
| b3 SE · start 2 | 0.58831775752 | 0.588317757521481 | 11.6 | ✅ pass | NIST start 2 |
| b4 SE · start 2 | 0.10460593412 | 0.104605934120456 | 11.4 | ✅ pass | NIST start 2 |
| b5 SE · start 2 | 0.17439951146 | 0.174399511462175 | 10.9 | ✅ pass | NIST start 2 |
| b6 SE · start 2 | 0.62622793913 | 0.626227939129886 | 12.7 | ✅ pass | NIST start 2 |
| b7 SE · start 2 | 0.12436988217 | 0.124369882170473 | 11.4 | ✅ pass | NIST start 2 |
| b8 SE · start 2 | 0.20134312832 | 0.201343128321758 | 11.1 | ✅ pass | NIST start 2 |
| Residual SS · start 2 | 1315.8222432 | 1315.82224320338 | 11.6 | ✅ pass | NIST start 2 |
| Residual SD · start 2 | 2.331798018 | 2.3317980179913 | 11.4 | ✅ pass | NIST start 2 |

#### Nonlinear regression: Gauss2 (lower difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| b1 estimate · start 1 | 99.018328406 | 99.0183284059364 | 12.2 | ✅ pass | NIST start 1 |
| b2 estimate · start 1 | 0.010994945399 | 0.0109949453986393 | 10.5 | ✅ pass | NIST start 1 |
| b3 estimate · start 1 | 101.88022528 | 101.88022527525 | 10.3 | ✅ pass | NIST start 1 |
| b4 estimate · start 1 | 107.03095519 | 107.030955185964 | 10.4 | ✅ pass | NIST start 1 |
| b5 estimate · start 1 | 23.578584029 | 23.578584028569 | 10.7 | ✅ pass | NIST start 1 |
| b6 estimate · start 1 | 72.045589471 | 72.0455894706378 | 11.3 | ✅ pass | NIST start 1 |
| b7 estimate · start 1 | 153.27010194 | 153.270101941273 | 11.1 | ✅ pass | NIST start 1 |
| b8 estimate · start 1 | 19.525972636 | 19.5259726363356 | 10.8 | ✅ pass | NIST start 1 |
| b1 SE · start 1 | 0.53748766879 | 0.537487668787184 | 11.3 | ✅ pass | NIST start 1 |
| b2 SE · start 1 | 0.00013335306766 | 0.000133353067655243 | 10.4 | ✅ pass | NIST start 1 |
| b3 SE · start 1 | 0.59217315772 | 0.59217315772407 | 11.2 | ✅ pass | NIST start 1 |
| b4 SE · start 1 | 0.15006798316 | 0.15006798316118 | 11.1 | ✅ pass | NIST start 1 |
| b5 SE · start 1 | 0.22695595067 | 0.226955950669035 | 11.4 | ✅ pass | NIST start 1 |
| b6 SE · start 1 | 0.61721965884 | 0.617219658839143 | 11.9 | ✅ pass | NIST start 1 |
| b7 SE · start 1 | 0.19466674341 | 0.19466674340765 | 10.9 | ✅ pass | NIST start 1 |
| b8 SE · start 1 | 0.26416549393 | 0.264165493931362 | 11.3 | ✅ pass | NIST start 1 |
| Residual SS · start 1 | 1247.5282092 | 1247.528209231 | 10.6 | ✅ pass | NIST start 1 |
| Residual SD · start 1 | 2.2704790782 | 2.27047907824675 | 10.7 | ✅ pass | NIST start 1 |
| b1 estimate · start 2 | 99.018328406 | 99.0183284059364 | 12.2 | ✅ pass | NIST start 2 |
| b2 estimate · start 2 | 0.010994945399 | 0.0109949453986393 | 10.5 | ✅ pass | NIST start 2 |
| b3 estimate · start 2 | 101.88022528 | 101.88022527525 | 10.3 | ✅ pass | NIST start 2 |
| b4 estimate · start 2 | 107.03095519 | 107.030955185964 | 10.4 | ✅ pass | NIST start 2 |
| b5 estimate · start 2 | 23.578584029 | 23.578584028569 | 10.7 | ✅ pass | NIST start 2 |
| b6 estimate · start 2 | 72.045589471 | 72.0455894706378 | 11.3 | ✅ pass | NIST start 2 |
| b7 estimate · start 2 | 153.27010194 | 153.270101941273 | 11.1 | ✅ pass | NIST start 2 |
| b8 estimate · start 2 | 19.525972636 | 19.5259726363356 | 10.8 | ✅ pass | NIST start 2 |
| b1 SE · start 2 | 0.53748766879 | 0.537487668787184 | 11.3 | ✅ pass | NIST start 2 |
| b2 SE · start 2 | 0.00013335306766 | 0.000133353067655243 | 10.4 | ✅ pass | NIST start 2 |
| b3 SE · start 2 | 0.59217315772 | 0.59217315772407 | 11.2 | ✅ pass | NIST start 2 |
| b4 SE · start 2 | 0.15006798316 | 0.15006798316118 | 11.1 | ✅ pass | NIST start 2 |
| b5 SE · start 2 | 0.22695595067 | 0.226955950669035 | 11.4 | ✅ pass | NIST start 2 |
| b6 SE · start 2 | 0.61721965884 | 0.617219658839143 | 11.9 | ✅ pass | NIST start 2 |
| b7 SE · start 2 | 0.19466674341 | 0.19466674340765 | 10.9 | ✅ pass | NIST start 2 |
| b8 SE · start 2 | 0.26416549393 | 0.264165493931362 | 11.3 | ✅ pass | NIST start 2 |
| Residual SS · start 2 | 1247.5282092 | 1247.528209231 | 10.6 | ✅ pass | NIST start 2 |
| Residual SD · start 2 | 2.2704790782 | 2.27047907824675 | 10.7 | ✅ pass | NIST start 2 |

#### Nonlinear regression: Gauss3 (average difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| b1 estimate · start 1 | 98.94036897 | 98.9403689698697 | 11.9 | ✅ pass | NIST start 1 |
| b2 estimate · start 1 | 0.010945879335 | 0.0109458793348869 | 11.0 | ✅ pass | NIST start 1 |
| b3 estimate · start 1 | 100.69553078 | 100.695530778158 | 10.7 | ✅ pass | NIST start 1 |
| b4 estimate · start 1 | 111.63619459 | 111.636194587253 | 10.6 | ✅ pass | NIST start 1 |
| b5 estimate · start 1 | 23.300500029 | 23.3005000291698 | 11.1 | ✅ pass | NIST start 1 |
| b6 estimate · start 1 | 73.705031418 | 73.7050314176036 | 11.3 | ✅ pass | NIST start 1 |
| b7 estimate · start 1 | 147.76164251 | 147.761642505106 | 10.5 | ✅ pass | NIST start 1 |
| b8 estimate · start 1 | 19.66822123 | 19.6682212295977 | 10.7 | ✅ pass | NIST start 1 |
| b1 SE · start 1 | 0.53005192833 | 0.530051928327078 | 11.3 | ✅ pass | NIST start 1 |
| b2 SE · start 1 | 0.00012554058911 | 0.000125540589105847 | 10.5 | ✅ pass | NIST start 1 |
| b3 SE · start 1 | 0.81256587317 | 0.812565873173513 | 11.4 | ✅ pass | NIST start 1 |
| b4 SE · start 1 | 0.35317859757 | 0.353178597569573 | 11.9 | ✅ pass | NIST start 1 |
| b5 SE · start 1 | 0.36584783023 | 0.365847830232859 | 11.1 | ✅ pass | NIST start 1 |
| b6 SE · start 1 | 1.2091239082 | 1.20912390822474 | 10.7 | ✅ pass | NIST start 1 |
| b7 SE · start 1 | 0.40488183351 | 0.404881833505715 | 11.0 | ✅ pass | NIST start 1 |
| b8 SE · start 1 | 0.37806634336 | 0.378066343357571 | 11.2 | ✅ pass | NIST start 1 |
| Residual SS · start 1 | 1244.484636 | 1244.48463601316 | 11.0 | ✅ pass | NIST start 1 |
| Residual SD · start 1 | 2.2677077625 | 2.26770776246018 | 10.8 | ✅ pass | NIST start 1 |
| b1 estimate · start 2 | 98.94036897 | 98.9403689698697 | 11.9 | ✅ pass | NIST start 2 |
| b2 estimate · start 2 | 0.010945879335 | 0.0109458793348869 | 11.0 | ✅ pass | NIST start 2 |
| b3 estimate · start 2 | 100.69553078 | 100.695530778158 | 10.7 | ✅ pass | NIST start 2 |
| b4 estimate · start 2 | 111.63619459 | 111.636194587253 | 10.6 | ✅ pass | NIST start 2 |
| b5 estimate · start 2 | 23.300500029 | 23.3005000291698 | 11.1 | ✅ pass | NIST start 2 |
| b6 estimate · start 2 | 73.705031418 | 73.7050314176036 | 11.3 | ✅ pass | NIST start 2 |
| b7 estimate · start 2 | 147.76164251 | 147.761642505106 | 10.5 | ✅ pass | NIST start 2 |
| b8 estimate · start 2 | 19.66822123 | 19.6682212295977 | 10.7 | ✅ pass | NIST start 2 |
| b1 SE · start 2 | 0.53005192833 | 0.530051928327078 | 11.3 | ✅ pass | NIST start 2 |
| b2 SE · start 2 | 0.00012554058911 | 0.000125540589105847 | 10.5 | ✅ pass | NIST start 2 |
| b3 SE · start 2 | 0.81256587317 | 0.812565873173513 | 11.4 | ✅ pass | NIST start 2 |
| b4 SE · start 2 | 0.35317859757 | 0.353178597569573 | 11.9 | ✅ pass | NIST start 2 |
| b5 SE · start 2 | 0.36584783023 | 0.365847830232859 | 11.1 | ✅ pass | NIST start 2 |
| b6 SE · start 2 | 1.2091239082 | 1.20912390822474 | 10.7 | ✅ pass | NIST start 2 |
| b7 SE · start 2 | 0.40488183351 | 0.404881833505715 | 11.0 | ✅ pass | NIST start 2 |
| b8 SE · start 2 | 0.37806634336 | 0.378066343357571 | 11.2 | ✅ pass | NIST start 2 |
| Residual SS · start 2 | 1244.484636 | 1244.48463601316 | 11.0 | ✅ pass | NIST start 2 |
| Residual SD · start 2 | 2.2677077625 | 2.26770776246018 | 10.8 | ✅ pass | NIST start 2 |

#### Nonlinear regression: Hahn1 (average difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| b1 estimate · start 1 | 1.0776351733 | 1.07763517331001 | 11.0 | ✅ pass | NIST start 1 |
| b2 estimate · start 1 | -0.12269296921 | -0.122692969210214 | 11.8 | ✅ pass | NIST start 1 |
| b3 estimate · start 1 | 0.004086375061 | 0.00408637506104687 | 10.9 | ✅ pass | NIST start 1 |
| b4 estimate · start 1 | -1.4262662514e-06 | -1.42626625140809e-06 | 11.2 | ✅ pass | NIST start 1 |
| b5 estimate · start 1 | -0.0057609940901 | -0.00576099409009231 | 11.9 | ✅ pass | NIST start 1 |
| b6 estimate · start 1 | 0.00024053735503 | 0.000240537355031773 | 11.1 | ✅ pass | NIST start 1 |
| b7 estimate · start 1 | -1.2314450199e-07 | -1.23144501991969e-07 | 10.8 | ✅ pass | NIST start 1 |
| b1 SE · start 1 | 0.17070154742 | 0.170701547421293 | 11.1 | ✅ pass | NIST start 1 |
| b2 SE · start 1 | 0.012000289189 | 0.0120002891894171 | 10.5 | ✅ pass | NIST start 1 |
| b3 SE · start 1 | 0.00022508314937 | 0.000225083149367211 | 10.9 | ✅ pass | NIST start 1 |
| b4 SE · start 1 | 2.7578037666e-07 | 2.75780376661653e-07 | 11.2 | ✅ pass | NIST start 1 |
| b5 SE · start 1 | 0.00024712888219 | 0.000247128882189861 | 12.2 | ✅ pass | NIST start 1 |
| b6 SE · start 1 | 1.0449373768e-05 | 1.04493737676693e-05 | 10.5 | ✅ pass | NIST start 1 |
| b7 SE · start 1 | 1.3027335327e-08 | 1.30273353271863e-08 | 10.8 | ✅ pass | NIST start 1 |
| Residual SS · start 1 | 1.5324382854 | 1.53243828536062 | 10.6 | ✅ pass | NIST start 1 |
| Residual SD · start 1 | 0.081803852243 | 0.081803852242724 | 11.5 | ✅ pass | NIST start 1 |
| b1 estimate · start 2 | 1.0776351733 | 1.07763517331002 | 11.0 | ✅ pass | NIST start 2 |
| b2 estimate · start 2 | -0.12269296921 | -0.122692969210215 | 11.8 | ✅ pass | NIST start 2 |
| b3 estimate · start 2 | 0.004086375061 | 0.00408637506104687 | 10.9 | ✅ pass | NIST start 2 |
| b4 estimate · start 2 | -1.4262662514e-06 | -1.42626625140809e-06 | 11.2 | ✅ pass | NIST start 2 |
| b5 estimate · start 2 | -0.0057609940901 | -0.00576099409009232 | 11.9 | ✅ pass | NIST start 2 |
| b6 estimate · start 2 | 0.00024053735503 | 0.000240537355031774 | 11.1 | ✅ pass | NIST start 2 |
| b7 estimate · start 2 | -1.2314450199e-07 | -1.23144501991969e-07 | 10.8 | ✅ pass | NIST start 2 |
| b1 SE · start 2 | 0.17070154742 | 0.170701547421297 | 11.1 | ✅ pass | NIST start 2 |
| b2 SE · start 2 | 0.012000289189 | 0.0120002891894172 | 10.5 | ✅ pass | NIST start 2 |
| b3 SE · start 2 | 0.00022508314937 | 0.00022508314936721 | 10.9 | ✅ pass | NIST start 2 |
| b4 SE · start 2 | 2.7578037666e-07 | 2.75780376661652e-07 | 11.2 | ✅ pass | NIST start 2 |
| b5 SE · start 2 | 0.00024712888219 | 0.000247128882189861 | 12.2 | ✅ pass | NIST start 2 |
| b6 SE · start 2 | 1.0449373768e-05 | 1.04493737676693e-05 | 10.5 | ✅ pass | NIST start 2 |
| b7 SE · start 2 | 1.3027335327e-08 | 1.30273353271863e-08 | 10.8 | ✅ pass | NIST start 2 |
| Residual SS · start 2 | 1.5324382854 | 1.53243828536062 | 10.6 | ✅ pass | NIST start 2 |
| Residual SD · start 2 | 0.081803852243 | 0.081803852242724 | 11.5 | ✅ pass | NIST start 2 |

#### Nonlinear regression: Kirby2 (average difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| b1 estimate · start 1 | 1.6745063063 | 1.67450630632182 | 10.9 | ✅ pass | NIST start 1 |
| b2 estimate · start 1 | -0.13927397867 | -0.139273978674738 | 10.5 | ✅ pass | NIST start 1 |
| b3 estimate · start 1 | 0.0025961181191 | 0.00259611811909347 | 11.6 | ✅ pass | NIST start 1 |
| b4 estimate · start 1 | -0.001724181187 | -0.00172418118698272 | 11.0 | ✅ pass | NIST start 1 |
| b5 estimate · start 1 | 2.1664802578e-05 | 2.16648025776736e-05 | 10.8 | ✅ pass | NIST start 1 |
| b1 SE · start 1 | 0.087989634338 | 0.0879896343380765 | 12.1 | ✅ pass | NIST start 1 |
| b2 SE · start 1 | 0.0041182041386 | 0.00411820413861036 | 11.6 | ✅ pass | NIST start 1 |
| b3 SE · start 1 | 4.1856520458e-05 | 4.18565204581299e-05 | 11.5 | ✅ pass | NIST start 1 |
| b4 SE · start 1 | 5.8931897355e-05 | 5.89318973554655e-05 | 11.1 | ✅ pass | NIST start 1 |
| b5 SE · start 1 | 2.0129761919e-07 | 2.01297619193854e-07 | 10.7 | ✅ pass | NIST start 1 |
| Residual SS · start 1 | 3.9050739624 | 3.90507396239086 | 11.6 | ✅ pass | NIST start 1 |
| Residual SD · start 1 | 0.16354535131 | 0.163545351307165 | 10.8 | ✅ pass | NIST start 1 |
| b1 estimate · start 2 | 1.6745063063 | 1.6745063063218 | 10.9 | ✅ pass | NIST start 2 |
| b2 estimate · start 2 | -0.13927397867 | -0.139273978674737 | 10.5 | ✅ pass | NIST start 2 |
| b3 estimate · start 2 | 0.0025961181191 | 0.00259611811909347 | 11.6 | ✅ pass | NIST start 2 |
| b4 estimate · start 2 | -0.001724181187 | -0.00172418118698273 | 11.0 | ✅ pass | NIST start 2 |
| b5 estimate · start 2 | 2.1664802578e-05 | 2.16648025776736e-05 | 10.8 | ✅ pass | NIST start 2 |
| b1 SE · start 2 | 0.087989634338 | 0.0879896343380762 | 12.1 | ✅ pass | NIST start 2 |
| b2 SE · start 2 | 0.0041182041386 | 0.00411820413861036 | 11.6 | ✅ pass | NIST start 2 |
| b3 SE · start 2 | 4.1856520458e-05 | 4.18565204581299e-05 | 11.5 | ✅ pass | NIST start 2 |
| b4 SE · start 2 | 5.8931897355e-05 | 5.89318973554656e-05 | 11.1 | ✅ pass | NIST start 2 |
| b5 SE · start 2 | 2.0129761919e-07 | 2.01297619193854e-07 | 10.7 | ✅ pass | NIST start 2 |
| Residual SS · start 2 | 3.9050739624 | 3.90507396239089 | 11.6 | ✅ pass | NIST start 2 |
| Residual SD · start 2 | 0.16354535131 | 0.163545351307165 | 10.8 | ✅ pass | NIST start 2 |

#### Nonlinear regression: Lanczos1 (average difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| b1 estimate · start 1 | 0.095100000027 | 0.0951000000275054 | 11.3 | ✅ pass | NIST start 1 |
| b2 estimate · start 1 | 1.0000000001 | 1.00000000012809 | 10.6 | ✅ pass | NIST start 1 |
| b3 estimate · start 1 | 0.86070000013 | 0.860700000134668 | 11.3 | ✅ pass | NIST start 1 |
| b4 estimate · start 1 | 3.0000000002 | 3.00000000023511 | 10.9 | ✅ pass | NIST start 1 |
| b5 estimate · start 1 | 1.5575999998 | 1.55759999983789 | 10.6 | ✅ pass | NIST start 1 |
| b6 estimate · start 1 | 5.0000000001 | 5.00000000011172 | 11.6 | ✅ pass | NIST start 1 |
| b1 SE · start 1 | 5.3347304234e-11 | 5.32752410676029e-11 | 2.9 | ✅ pass | NIST start 1; limited by rounding: the residuals are only ~388 rounding units of the data, so double precision supports 2.3 digits |
| b2 SE · start 1 | 2.7473038179e-10 | 2.74359267608575e-10 | 2.9 | ✅ pass | NIST start 1; limited by rounding: the residuals are only ~388 rounding units of the data, so double precision supports 2.3 digits |
| b3 SE · start 1 | 1.3576062225e-10 | 1.35577232657015e-10 | 2.9 | ✅ pass | NIST start 1; limited by rounding: the residuals are only ~388 rounding units of the data, so double precision supports 2.3 digits |
| b4 SE · start 1 | 3.3308253069e-10 | 3.32632592643048e-10 | 2.9 | ✅ pass | NIST start 1; limited by rounding: the residuals are only ~388 rounding units of the data, so double precision supports 2.3 digits |
| b5 SE · start 1 | 1.8815731448e-10 | 1.87903145833532e-10 | 2.9 | ✅ pass | NIST start 1; limited by rounding: the residuals are only ~388 rounding units of the data, so double precision supports 2.3 digits |
| b6 SE · start 1 | 1.1057500538e-10 | 1.10425637291005e-10 | 2.9 | ✅ pass | NIST start 1; limited by rounding: the residuals are only ~388 rounding units of the data, so double precision supports 2.3 digits |
| Residual SS · start 1 | 1.4307867721e-25 | 1.4269238820237e-25 | 2.6 | ✅ pass | NIST start 1; limited by rounding: the residuals are only ~388 rounding units of the data, so double precision supports 2.3 digits |
| Residual SD · start 1 | 8.9156129349e-14 | 8.90356945282716e-14 | 2.9 | ✅ pass | NIST start 1; limited by rounding: the residuals are only ~388 rounding units of the data, so double precision supports 2.3 digits |
| b1 estimate · start 2 | 0.095100000027 | 0.095100000027451 | 11.3 | ✅ pass | NIST start 2 |
| b2 estimate · start 2 | 1.0000000001 | 1.00000000012782 | 10.6 | ✅ pass | NIST start 2 |
| b3 estimate · start 2 | 0.86070000013 | 0.860700000134508 | 11.3 | ✅ pass | NIST start 2 |
| b4 estimate · start 2 | 3.0000000002 | 3.00000000023475 | 10.9 | ✅ pass | NIST start 2 |
| b5 estimate · start 2 | 1.5575999998 | 1.5575999998381 | 10.6 | ✅ pass | NIST start 2 |
| b6 estimate · start 2 | 5.0000000001 | 5.00000000011159 | 11.6 | ✅ pass | NIST start 2 |
| b1 SE · start 2 | 5.3347304234e-11 | 5.32947415685012e-11 | 3.0 | ✅ pass | NIST start 2; limited by rounding: the residuals are only ~388 rounding units of the data, so double precision supports 2.3 digits |
| b2 SE · start 2 | 2.7473038179e-10 | 2.74459692178138e-10 | 3.0 | ✅ pass | NIST start 2; limited by rounding: the residuals are only ~388 rounding units of the data, so double precision supports 2.3 digits |
| b3 SE · start 2 | 1.3576062225e-10 | 1.35626858409814e-10 | 3.0 | ✅ pass | NIST start 2; limited by rounding: the residuals are only ~388 rounding units of the data, so double precision supports 2.3 digits |
| b4 SE · start 2 | 3.3308253069e-10 | 3.32754347177452e-10 | 3.0 | ✅ pass | NIST start 2; limited by rounding: the residuals are only ~388 rounding units of the data, so double precision supports 2.3 digits |
| b5 SE · start 2 | 1.8815731448e-10 | 1.87971924601812e-10 | 3.0 | ✅ pass | NIST start 2; limited by rounding: the residuals are only ~388 rounding units of the data, so double precision supports 2.3 digits |
| b6 SE · start 2 | 1.1057500538e-10 | 1.1046605672776e-10 | 3.0 | ✅ pass | NIST start 2; limited by rounding: the residuals are only ~388 rounding units of the data, so double precision supports 2.3 digits |
| Residual SS · start 2 | 1.4307867721e-25 | 1.42796867590737e-25 | 2.7 | ✅ pass | NIST start 2; limited by rounding: the residuals are only ~388 rounding units of the data, so double precision supports 2.3 digits |
| Residual SD · start 2 | 8.9156129349e-14 | 8.90682845383054e-14 | 3.0 | ✅ pass | NIST start 2; limited by rounding: the residuals are only ~388 rounding units of the data, so double precision supports 2.3 digits |

#### Nonlinear regression: Lanczos2 (average difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| b1 estimate · start 1 | 0.096251029939 | 0.0962510299388742 | 11.9 | ✅ pass | NIST start 1 |
| b2 estimate · start 1 | 1.0057332849 | 1.00573328485967 | 10.4 | ✅ pass | NIST start 1 |
| b3 estimate · start 1 | 0.86424689056 | 0.864246890555004 | 11.2 | ✅ pass | NIST start 1 |
| b4 estimate · start 1 | 3.0078283915 | 3.00782839148967 | 11.5 | ✅ pass | NIST start 1 |
| b5 estimate · start 1 | 1.5529016879 | 1.55290168787255 | 10.8 | ✅ pass | NIST start 1 |
| b6 estimate · start 1 | 5.00287981 | 5.00287980998396 | 11.5 | ✅ pass | NIST start 1 |
| b1 SE · start 1 | 0.00066770575477 | 0.000667705754752782 | 10.6 | ✅ pass | NIST start 1 |
| b2 SE · start 1 | 0.0033989646176 | 0.0033989646175416 | 10.8 | ✅ pass | NIST start 1 |
| b3 SE · start 1 | 0.0017185846685 | 0.00171858466845727 | 10.6 | ✅ pass | NIST start 1 |
| b4 SE · start 1 | 0.0041707005856 | 0.00417070058554153 | 10.9 | ✅ pass | NIST start 1 |
| b5 SE · start 1 | 0.0023744381417 | 0.00237443814161949 | 10.5 | ✅ pass | NIST start 1 |
| b6 SE · start 1 | 0.0013958787284 | 0.001395878728397 | 11.7 | ✅ pass | NIST start 1 |
| Residual SS · start 1 | 2.2299428125e-11 | 2.22994281240734e-11 | 10.4 | ✅ pass | NIST start 1 |
| Residual SD · start 1 | 1.1130395851e-06 | 1.11303958510202e-06 | 11.7 | ✅ pass | NIST start 1 |
| b1 estimate · start 2 | 0.096251029939 | 0.0962510299388465 | 11.8 | ✅ pass | NIST start 2 |
| b2 estimate · start 2 | 1.0057332849 | 1.00573328485953 | 10.4 | ✅ pass | NIST start 2 |
| b3 estimate · start 2 | 0.86424689056 | 0.864246890554918 | 11.2 | ✅ pass | NIST start 2 |
| b4 estimate · start 2 | 3.0078283915 | 3.00782839148948 | 11.5 | ✅ pass | NIST start 2 |
| b5 estimate · start 2 | 1.5529016879 | 1.55290168787267 | 10.8 | ✅ pass | NIST start 2 |
| b6 estimate · start 2 | 5.00287981 | 5.00287980998389 | 11.5 | ✅ pass | NIST start 2 |
| b1 SE · start 2 | 0.00066770575477 | 0.000667705754740237 | 10.4 | ✅ pass | NIST start 2 |
| b2 SE · start 2 | 0.0033989646176 | 0.00339896461747877 | 10.4 | ✅ pass | NIST start 2 |
| b3 SE · start 2 | 0.0017185846685 | 0.00171858466842417 | 10.4 | ✅ pass | NIST start 2 |
| b4 SE · start 2 | 0.0041707005856 | 0.00417070058546279 | 10.5 | ✅ pass | NIST start 2 |
| b5 SE · start 2 | 0.0023744381417 | 0.00237443814157406 | 10.3 | ✅ pass | NIST start 2 |
| b6 SE · start 2 | 0.0013958787284 | 0.00139587872837019 | 10.7 | ✅ pass | NIST start 2 |
| Residual SS · start 2 | 2.2299428125e-11 | 2.22994281232691e-11 | 10.1 | ✅ pass | NIST start 2 |
| Residual SD · start 2 | 1.1130395851e-06 | 1.11303958508195e-06 | 10.8 | ✅ pass | NIST start 2 |

#### Nonlinear regression: Lanczos3 (lower difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| b1 estimate · start 1 | 0.086816414977 | 0.0868164149773093 | 11.4 | ✅ pass | NIST start 1 |
| b2 estimate · start 1 | 0.95498101505 | 0.954981015046458 | 11.4 | ✅ pass | NIST start 1 |
| b3 estimate · start 1 | 0.84400777463 | 0.844007774625363 | 11.3 | ✅ pass | NIST start 1 |
| b4 estimate · start 1 | 2.9515951832 | 2.95159518319048 | 11.5 | ✅ pass | NIST start 1 |
| b5 estimate · start 1 | 1.5825685901 | 1.58256859014945 | 10.5 | ✅ pass | NIST start 1 |
| b6 estimate · start 1 | 4.9863565084 | 4.98635650839923 | 12.8 | ✅ pass | NIST start 1 |
| b1 SE · start 1 | 0.017197908859 | 0.017197908859128 | 11.1 | ✅ pass | NIST start 1 |
| b2 SE · start 1 | 0.097041624475 | 0.0970416244748134 | 11.7 | ✅ pass | NIST start 1 |
| b3 SE · start 1 | 0.041488663282 | 0.0414886632822044 | 11.3 | ✅ pass | NIST start 1 |
| b4 SE · start 1 | 0.10766312506 | 0.107663125060453 | 11.4 | ✅ pass | NIST start 1 |
| b5 SE · start 1 | 0.058371576281 | 0.0583715762806565 | 11.2 | ✅ pass | NIST start 1 |
| b6 SE · start 1 | 0.034436403035 | 0.0344364030350546 | 11.8 | ✅ pass | NIST start 1 |
| Residual SS · start 1 | 1.6117193594e-08 | 1.61171935935772e-08 | 10.6 | ✅ pass | NIST start 1 |
| Residual SD · start 1 | 2.9923229172e-05 | 2.99232291721269e-05 | 11.4 | ✅ pass | NIST start 1 |
| b1 estimate · start 2 | 0.086816414977 | 0.0868164149772947 | 11.5 | ✅ pass | NIST start 2 |
| b2 estimate · start 2 | 0.95498101505 | 0.954981015046378 | 11.4 | ✅ pass | NIST start 2 |
| b3 estimate · start 2 | 0.84400777463 | 0.844007774625329 | 11.3 | ✅ pass | NIST start 2 |
| b4 estimate · start 2 | 2.9515951832 | 2.95159518319039 | 11.5 | ✅ pass | NIST start 2 |
| b5 estimate · start 2 | 1.5825685901 | 1.5825685901495 | 10.5 | ✅ pass | NIST start 2 |
| b6 estimate · start 2 | 4.9863565084 | 4.98635650839921 | 12.8 | ✅ pass | NIST start 2 |
| b1 SE · start 2 | 0.017197908859 | 0.0171979088591263 | 11.1 | ✅ pass | NIST start 2 |
| b2 SE · start 2 | 0.097041624475 | 0.0970416244748204 | 11.7 | ✅ pass | NIST start 2 |
| b3 SE · start 2 | 0.041488663282 | 0.0414886632821921 | 11.3 | ✅ pass | NIST start 2 |
| b4 SE · start 2 | 0.10766312506 | 0.107663125060439 | 11.4 | ✅ pass | NIST start 2 |
| b5 SE · start 2 | 0.058371576281 | 0.0583715762806424 | 11.2 | ✅ pass | NIST start 2 |
| b6 SE · start 2 | 0.034436403035 | 0.0344364030350457 | 11.9 | ✅ pass | NIST start 2 |
| Residual SS · start 2 | 1.6117193594e-08 | 1.61171935935856e-08 | 10.6 | ✅ pass | NIST start 2 |
| Residual SD · start 2 | 2.9923229172e-05 | 2.99232291721346e-05 | 11.3 | ✅ pass | NIST start 2 |

#### Nonlinear regression: MGH09 (higher difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| b1 estimate · start 1 | 0.19280693458 | 0.192806934579081 | 11.3 | ✅ pass | NIST start 1 |
| b2 estimate · start 1 | 0.19128232873 | 0.191282328733396 | 10.8 | ✅ pass | NIST start 1 |
| b3 estimate · start 1 | 0.12305650693 | 0.123056506926138 | 10.5 | ✅ pass | NIST start 1 |
| b4 estimate · start 1 | 0.13606233068 | 0.136062330683345 | 10.6 | ✅ pass | NIST start 1 |
| b1 SE · start 1 | 0.011435312227 | 0.0114353122265402 | 10.4 | ✅ pass | NIST start 1 |
| b2 SE · start 1 | 0.19633220911 | 0.196332209109392 | 11.5 | ✅ pass | NIST start 1 |
| b3 SE · start 1 | 0.080842031232 | 0.0808420312315223 | 11.2 | ✅ pass | NIST start 1 |
| b4 SE · start 1 | 0.090025542308 | 0.0900255423079452 | 12.2 | ✅ pass | NIST start 1 |
| Residual SS · start 1 | 0.00030750560385 | 0.000307505603849238 | 11.6 | ✅ pass | NIST start 1 |
| Residual SD · start 1 | 0.0066279236551 | 0.00662792365514741 | 11.1 | ✅ pass | NIST start 1 |
| b1 estimate · start 2 | 0.19280693458 | 0.192806934579047 | 11.3 | ✅ pass | NIST start 2 |
| b2 estimate · start 2 | 0.19128232873 | 0.191282328734158 | 10.7 | ✅ pass | NIST start 2 |
| b3 estimate · start 2 | 0.12305650693 | 0.123056506926282 | 10.5 | ✅ pass | NIST start 2 |
| b4 estimate · start 2 | 0.13606233068 | 0.136062330683698 | 10.6 | ✅ pass | NIST start 2 |
| b1 SE · start 2 | 0.011435312227 | 0.0114353122265512 | 10.4 | ✅ pass | NIST start 2 |
| b2 SE · start 2 | 0.19633220911 | 0.196332209109997 | 13.8 | ✅ pass | NIST start 2 |
| b3 SE · start 2 | 0.080842031232 | 0.0808420312317026 | 11.4 | ✅ pass | NIST start 2 |
| b4 SE · start 2 | 0.090025542308 | 0.0900255423081746 | 11.7 | ✅ pass | NIST start 2 |
| Residual SS · start 2 | 0.00030750560385 | 0.000307505603849237 | 11.6 | ✅ pass | NIST start 2 |
| Residual SD · start 2 | 0.0066279236551 | 0.0066279236551474 | 11.1 | ✅ pass | NIST start 2 |

#### Nonlinear regression: MGH10 (higher difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| b1 estimate · start 1 | 0.005609636471 | — | — | ⚠️ no convergence (reported) | the fit did not converge (relative offset 29.7 after 1000 iterations). Try other starting values, more iterations. |
| b2 estimate · start 1 | 6181.3463463 | — | — | ⚠️ no convergence (reported) | the fit did not converge (relative offset 29.7 after 1000 iterations). Try other starting values, more iterations. |
| b3 estimate · start 1 | 345.22363462 | — | — | ⚠️ no convergence (reported) | the fit did not converge (relative offset 29.7 after 1000 iterations). Try other starting values, more iterations. |
| b1 SE · start 1 | 0.00015687892471 | — | — | ⚠️ no convergence (reported) | the fit did not converge (relative offset 29.7 after 1000 iterations). Try other starting values, more iterations. |
| b2 SE · start 1 | 23.309021107 | — | — | ⚠️ no convergence (reported) | the fit did not converge (relative offset 29.7 after 1000 iterations). Try other starting values, more iterations. |
| b3 SE · start 1 | 0.78486103508 | — | — | ⚠️ no convergence (reported) | the fit did not converge (relative offset 29.7 after 1000 iterations). Try other starting values, more iterations. |
| Residual SS · start 1 | 87.945855171 | — | — | ⚠️ no convergence (reported) | the fit did not converge (relative offset 29.7 after 1000 iterations). Try other starting values, more iterations. |
| Residual SD · start 1 | 2.6009740065 | — | — | ⚠️ no convergence (reported) | the fit did not converge (relative offset 29.7 after 1000 iterations). Try other starting values, more iterations. |
| b1 estimate · start 2 | 0.005609636471 | 0.00560963647102756 | 11.3 | ✅ pass | NIST start 2 |
| b2 estimate · start 2 | 6181.3463463 | 6181.34634628645 | 11.7 | ✅ pass | NIST start 2 |
| b3 estimate · start 2 | 345.22363462 | 345.223634624139 | 10.9 | ✅ pass | NIST start 2 |
| b1 SE · start 2 | 0.00015687892471 | 0.000156878924708794 | 11.1 | ✅ pass | NIST start 2 |
| b2 SE · start 2 | 23.309021107 | 23.3090211068695 | 11.3 | ✅ pass | NIST start 2 |
| b3 SE · start 2 | 0.78486103508 | 0.784861035076126 | 11.3 | ✅ pass | NIST start 2 |
| Residual SS · start 2 | 87.945855171 | 87.9458551707626 | 11.6 | ✅ pass | NIST start 2 |
| Residual SD · start 2 | 2.6009740065 | 2.60097400647649 | 11.0 | ✅ pass | NIST start 2 |

#### Nonlinear regression: MGH17 (average difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| b1 estimate · start 1 | 0.37541005211 | — | — | ⚠️ no convergence (reported) | singular gradient at the estimates. The parameters cannot all be estimated from these data at these values: the starting values may be far from the solution, or |
| b2 estimate · start 1 | 1.9358469127 | — | — | ⚠️ no convergence (reported) | singular gradient at the estimates. The parameters cannot all be estimated from these data at these values: the starting values may be far from the solution, or |
| b3 estimate · start 1 | -1.4646871366 | — | — | ⚠️ no convergence (reported) | singular gradient at the estimates. The parameters cannot all be estimated from these data at these values: the starting values may be far from the solution, or |
| b4 estimate · start 1 | 0.01286753464 | — | — | ⚠️ no convergence (reported) | singular gradient at the estimates. The parameters cannot all be estimated from these data at these values: the starting values may be far from the solution, or |
| b5 estimate · start 1 | 0.022122699662 | — | — | ⚠️ no convergence (reported) | singular gradient at the estimates. The parameters cannot all be estimated from these data at these values: the starting values may be far from the solution, or |
| b1 SE · start 1 | 0.0020723153551 | — | — | ⚠️ no convergence (reported) | singular gradient at the estimates. The parameters cannot all be estimated from these data at these values: the starting values may be far from the solution, or |
| b2 SE · start 1 | 0.22031669222 | — | — | ⚠️ no convergence (reported) | singular gradient at the estimates. The parameters cannot all be estimated from these data at these values: the starting values may be far from the solution, or |
| b3 SE · start 1 | 0.22175707739 | — | — | ⚠️ no convergence (reported) | singular gradient at the estimates. The parameters cannot all be estimated from these data at these values: the starting values may be far from the solution, or |
| b4 SE · start 1 | 0.00044861358114 | — | — | ⚠️ no convergence (reported) | singular gradient at the estimates. The parameters cannot all be estimated from these data at these values: the starting values may be far from the solution, or |
| b5 SE · start 1 | 0.00089471996575 | — | — | ⚠️ no convergence (reported) | singular gradient at the estimates. The parameters cannot all be estimated from these data at these values: the starting values may be far from the solution, or |
| Residual SS · start 1 | 5.4648946975e-05 | — | — | ⚠️ no convergence (reported) | singular gradient at the estimates. The parameters cannot all be estimated from these data at these values: the starting values may be far from the solution, or |
| Residual SD · start 1 | 0.0013970497866 | — | — | ⚠️ no convergence (reported) | singular gradient at the estimates. The parameters cannot all be estimated from these data at these values: the starting values may be far from the solution, or |
| b1 estimate · start 2 | 0.37541005211 | 0.375410052106951 | 11.1 | ✅ pass | NIST start 2 |
| b2 estimate · start 2 | 1.9358469127 | 1.93584691271229 | 11.2 | ✅ pass | NIST start 2 |
| b3 estimate · start 2 | -1.4646871366 | -1.46468713661335 | 11.0 | ✅ pass | NIST start 2 |
| b4 estimate · start 2 | 0.01286753464 | 0.0128675346400571 | 11.4 | ✅ pass | NIST start 2 |
| b5 estimate · start 2 | 0.022122699662 | 0.0221226996616729 | 10.8 | ✅ pass | NIST start 2 |
| b1 SE · start 2 | 0.0020723153551 | 0.00207231535514779 | 10.6 | ✅ pass | NIST start 2 |
| b2 SE · start 2 | 0.22031669222 | 0.220316692224202 | 10.7 | ✅ pass | NIST start 2 |
| b3 SE · start 2 | 0.22175707739 | 0.221757077387402 | 10.9 | ✅ pass | NIST start 2 |
| b4 SE · start 2 | 0.00044861358114 | 0.000448613581142151 | 11.3 | ✅ pass | NIST start 2 |
| b5 SE · start 2 | 0.00089471996575 | 0.000894719965745045 | 11.3 | ✅ pass | NIST start 2 |
| Residual SS · start 2 | 5.4648946975e-05 | 5.46489469748313e-05 | 11.5 | ✅ pass | NIST start 2 |
| Residual SD · start 2 | 0.0013970497866 | 0.00139704978660174 | 11.9 | ✅ pass | NIST start 2 |

#### Nonlinear regression: Misra1a (lower difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| b1 estimate · start 1 | 238.94212918 | 238.942129178862 | 11.3 | ✅ pass | NIST start 1 |
| b2 estimate · start 1 | 0.00055015643181 | 0.000550156431805912 | 11.1 | ✅ pass | NIST start 1 |
| b1 SE · start 1 | 2.7070075241 | 2.70700752413947 | 10.8 | ✅ pass | NIST start 1 |
| b2 SE · start 1 | 7.2668688436e-06 | 7.26686884361905e-06 | 11.6 | ✅ pass | NIST start 1 |
| Residual SS · start 1 | 0.12455138894 | 0.124551388944406 | 10.5 | ✅ pass | NIST start 1 |
| Residual SD · start 1 | 0.1018787633 | 0.101878763302436 | 10.6 | ✅ pass | NIST start 1 |
| b1 estimate · start 2 | 238.94212918 | 238.942129178862 | 11.3 | ✅ pass | NIST start 2 |
| b2 estimate · start 2 | 0.00055015643181 | 0.000550156431805914 | 11.1 | ✅ pass | NIST start 2 |
| b1 SE · start 2 | 2.7070075241 | 2.70700752413954 | 10.8 | ✅ pass | NIST start 2 |
| b2 SE · start 2 | 7.2668688436e-06 | 7.26686884361927e-06 | 11.6 | ✅ pass | NIST start 2 |
| Residual SS · start 2 | 0.12455138894 | 0.124551388944414 | 10.5 | ✅ pass | NIST start 2 |
| Residual SD · start 2 | 0.1018787633 | 0.101878763302439 | 10.6 | ✅ pass | NIST start 2 |

#### Nonlinear regression: Misra1b (lower difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| b1 estimate · start 1 | 337.99746163 | 337.997461633687 | 11.0 | ✅ pass | NIST start 1 |
| b2 estimate · start 1 | 0.00039039091287 | 0.0003903909128657 | 11.0 | ✅ pass | NIST start 1 |
| b1 SE · start 1 | 3.1643950207 | 3.1643950206542 | 10.8 | ✅ pass | NIST start 1 |
| b2 SE · start 1 | 4.2547321834e-06 | 4.25473218340846e-06 | 11.7 | ✅ pass | NIST start 1 |
| Residual SS · start 1 | 0.075464681533 | 0.075464681533437 | 11.2 | ✅ pass | NIST start 1 |
| Residual SD · start 1 | 0.079301471998 | 0.0793014719984424 | 11.3 | ✅ pass | NIST start 1 |
| b1 estimate · start 2 | 337.99746163 | 337.997461633689 | 11.0 | ✅ pass | NIST start 2 |
| b2 estimate · start 2 | 0.00039039091287 | 0.000390390912865699 | 11.0 | ✅ pass | NIST start 2 |
| b1 SE · start 2 | 3.1643950207 | 3.16439502065327 | 10.8 | ✅ pass | NIST start 2 |
| b2 SE · start 2 | 4.2547321834e-06 | 4.25473218340718e-06 | 11.8 | ✅ pass | NIST start 2 |
| Residual SS · start 2 | 0.075464681533 | 0.0754646815333926 | 11.3 | ✅ pass | NIST start 2 |
| Residual SD · start 2 | 0.079301471998 | 0.0793014719984191 | 11.3 | ✅ pass | NIST start 2 |

#### Nonlinear regression: Misra1c (average difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| b1 estimate · start 1 | 636.42725809 | 636.427258093004 | 11.3 | ✅ pass | NIST start 1 |
| b2 estimate · start 1 | 0.00020813627256 | 0.000208136272563287 | 10.8 | ✅ pass | NIST start 1 |
| b1 SE · start 1 | 4.6638326572 | 4.66383265723778 | 11.1 | ✅ pass | NIST start 1 |
| b2 SE · start 1 | 1.7728423155e-06 | 1.77284231554383e-06 | 10.6 | ✅ pass | NIST start 1 |
| Residual SS · start 1 | 0.040966836971 | 0.0409668369706828 | 11.1 | ✅ pass | NIST start 1 |
| Residual SD · start 1 | 0.058428615257 | 0.0584286152573398 | 11.2 | ✅ pass | NIST start 1 |
| b1 estimate · start 2 | 636.42725809 | 636.427258093003 | 11.3 | ✅ pass | NIST start 2 |
| b2 estimate · start 2 | 0.00020813627256 | 0.000208136272563287 | 10.8 | ✅ pass | NIST start 2 |
| b1 SE · start 2 | 4.6638326572 | 4.66383265723832 | 11.1 | ✅ pass | NIST start 2 |
| b2 SE · start 2 | 1.7728423155e-06 | 1.77284231554404e-06 | 10.6 | ✅ pass | NIST start 2 |
| Residual SS · start 2 | 0.040966836971 | 0.040966836970692 | 11.1 | ✅ pass | NIST start 2 |
| Residual SD · start 2 | 0.058428615257 | 0.0584286152573463 | 11.2 | ✅ pass | NIST start 2 |

#### Nonlinear regression: Misra1d (average difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| b1 estimate · start 1 | 437.36970754 | 437.369707539894 | 12.6 | ✅ pass | NIST start 1 |
| b2 estimate · start 1 | 0.00030227324449 | 0.000302273244490042 | 12.9 | ✅ pass | NIST start 1 |
| b1 SE · start 1 | 3.6489174345 | 3.64891743452477 | 11.2 | ✅ pass | NIST start 1 |
| b2 SE · start 1 | 2.9334354479e-06 | 2.93343544792562e-06 | 11.1 | ✅ pass | NIST start 1 |
| Residual SS · start 1 | 0.056419295283 | 0.056419295282651 | 11.2 | ✅ pass | NIST start 1 |
| Residual SD · start 1 | 0.068568272111 | 0.0685682721105098 | 11.1 | ✅ pass | NIST start 1 |
| b1 estimate · start 2 | 437.36970754 | 437.369707539894 | 12.6 | ✅ pass | NIST start 2 |
| b2 estimate · start 2 | 0.00030227324449 | 0.000302273244490043 | 12.8 | ✅ pass | NIST start 2 |
| b1 SE · start 2 | 3.6489174345 | 3.64891743452465 | 11.2 | ✅ pass | NIST start 2 |
| b2 SE · start 2 | 2.9334354479e-06 | 2.93343544792553e-06 | 11.1 | ✅ pass | NIST start 2 |
| Residual SS · start 2 | 0.056419295283 | 0.0564192952826475 | 11.2 | ✅ pass | NIST start 2 |
| Residual SD · start 2 | 0.068568272111 | 0.0685682721105077 | 11.1 | ✅ pass | NIST start 2 |

#### Curve fit (built-in models): Misra1d (average difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| b1 estimate | 437.36970754 | 437.369707536935 | 11.2 | ✅ pass | app model 'michaelis_menten', reparameterised to NIST's form; app's own starting values |
| b2 estimate | 0.00030227324449 | 0.000302273244492424 | 11.1 | ✅ pass | app model 'michaelis_menten', reparameterised to NIST's form; app's own starting values |

#### Nonlinear regression: Nelson (average difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| b1 estimate · start 1 | 2.5906836021 | 2.59068360213624 | 10.9 | ✅ pass | NIST start 1 |
| b2 estimate · start 1 | 5.6177717026e-09 | 5.61777170264831e-09 | 11.1 | ✅ pass | NIST start 1 |
| b3 estimate · start 1 | -0.057701013174 | -0.0577010131744485 | 11.1 | ✅ pass | NIST start 1 |
| b1 SE · start 1 | 0.019149996413 | 0.0191499964125172 | 10.6 | ✅ pass | NIST start 1 |
| b2 SE · start 1 | 6.112409654e-09 | 6.11240965401685e-09 | 11.6 | ✅ pass | NIST start 1 |
| b3 SE · start 1 | 0.0039572366543 | 0.00395723665434375 | 11.0 | ✅ pass | NIST start 1 |
| Residual SS · start 1 | 3.7976833176 | 3.79768331764515 | 10.9 | ✅ pass | NIST start 1 |
| Residual SD · start 1 | 0.1743028013 | 0.174302801300384 | 11.7 | ✅ pass | NIST start 1 |
| b1 estimate · start 2 | 2.5906836021 | 2.59068360213624 | 10.9 | ✅ pass | NIST start 2 |
| b2 estimate · start 2 | 5.6177717026e-09 | 5.61777170264839e-09 | 11.1 | ✅ pass | NIST start 2 |
| b3 estimate · start 2 | -0.057701013174 | -0.0577010131744484 | 11.1 | ✅ pass | NIST start 2 |
| b1 SE · start 2 | 0.019149996413 | 0.019149996412517 | 10.6 | ✅ pass | NIST start 2 |
| b2 SE · start 2 | 6.112409654e-09 | 6.11240965401691e-09 | 11.6 | ✅ pass | NIST start 2 |
| b3 SE · start 2 | 0.0039572366543 | 0.00395723665434374 | 11.0 | ✅ pass | NIST start 2 |
| Residual SS · start 2 | 3.7976833176 | 3.79768331764515 | 10.9 | ✅ pass | NIST start 2 |
| Residual SD · start 2 | 0.1743028013 | 0.174302801300384 | 11.7 | ✅ pass | NIST start 2 |

#### Nonlinear regression: Rat42 (higher difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| b1 estimate · start 1 | 72.462237576 | 72.4622375755692 | 11.2 | ✅ pass | NIST start 1 |
| b2 estimate · start 1 | 2.6180768402 | 2.6180768402085 | 11.5 | ✅ pass | NIST start 1 |
| b3 estimate · start 1 | 0.067359200066 | 0.067359200066105 | 11.8 | ✅ pass | NIST start 1 |
| b1 SE · start 1 | 1.7340283401 | 1.73402834005423 | 10.6 | ✅ pass | NIST start 1 |
| b2 SE · start 1 | 0.088295217536 | 0.0882952175364591 | 11.3 | ✅ pass | NIST start 1 |
| b3 SE · start 1 | 0.0034465663377 | 0.00344656633768229 | 11.3 | ✅ pass | NIST start 1 |
| Residual SS · start 1 | 8.0565229338 | 8.05652293381129 | 11.9 | ✅ pass | NIST start 1 |
| Residual SD · start 1 | 1.1587725499 | 1.15877254985691 | 10.4 | ✅ pass | NIST start 1 |
| b1 estimate · start 2 | 72.462237576 | 72.4622375755692 | 11.2 | ✅ pass | NIST start 2 |
| b2 estimate · start 2 | 2.6180768402 | 2.6180768402085 | 11.5 | ✅ pass | NIST start 2 |
| b3 estimate · start 2 | 0.067359200066 | 0.067359200066105 | 11.8 | ✅ pass | NIST start 2 |
| b1 SE · start 2 | 1.7340283401 | 1.73402834005423 | 10.6 | ✅ pass | NIST start 2 |
| b2 SE · start 2 | 0.088295217536 | 0.088295217536459 | 11.3 | ✅ pass | NIST start 2 |
| b3 SE · start 2 | 0.0034465663377 | 0.00344656633768229 | 11.3 | ✅ pass | NIST start 2 |
| Residual SS · start 2 | 8.0565229338 | 8.05652293381129 | 11.9 | ✅ pass | NIST start 2 |
| Residual SD · start 2 | 1.1587725499 | 1.15877254985691 | 10.4 | ✅ pass | NIST start 2 |

#### Curve fit (built-in models): Rat42 (higher difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| b1 estimate | 72.462237576 | 72.4622375683298 | 10.0 | ✅ pass | app model 'logistic', reparameterised to NIST's form; app's own starting values |
| b2 estimate | 2.6180768402 | 2.61807684040418 | 10.1 | ✅ pass | app model 'logistic', reparameterised to NIST's form; app's own starting values |
| b3 estimate | 0.067359200066 | 0.0673592000800173 | 9.7 | ✅ pass | app model 'logistic', reparameterised to NIST's form; app's own starting values |

#### Nonlinear regression: Rat43 (higher difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| b1 estimate · start 1 | 699.6415127 | 699.641512696446 | 11.3 | ✅ pass | NIST start 1 |
| b2 estimate · start 1 | 5.2771253025 | 5.27712530245004 | 11.0 | ✅ pass | NIST start 1 |
| b3 estimate · start 1 | 0.75962938329 | 0.759629383294134 | 11.3 | ✅ pass | NIST start 1 |
| b4 estimate · start 1 | 1.2792483859 | 1.27924838590971 | 11.1 | ✅ pass | NIST start 1 |
| b1 SE · start 1 | 16.302297817 | 16.3022978166971 | 10.7 | ✅ pass | NIST start 1 |
| b2 SE · start 1 | 2.0828735829 | 2.08287358294614 | 10.7 | ✅ pass | NIST start 1 |
| b3 SE · start 1 | 0.19566123451 | 0.195661234508877 | 11.2 | ✅ pass | NIST start 1 |
| b4 SE · start 1 | 0.68761936385 | 0.68761936384973 | 12.4 | ✅ pass | NIST start 1 |
| Residual SS · start 1 | 8786.404908 | 8786.40490796315 | 11.4 | ✅ pass | NIST start 1 |
| Residual SD · start 1 | 28.262414662 | 28.2624146622702 | 11.0 | ✅ pass | NIST start 1 |
| b1 estimate · start 2 | 699.6415127 | 699.641512696446 | 11.3 | ✅ pass | NIST start 2 |
| b2 estimate · start 2 | 5.2771253025 | 5.27712530245003 | 11.0 | ✅ pass | NIST start 2 |
| b3 estimate · start 2 | 0.75962938329 | 0.759629383294134 | 11.3 | ✅ pass | NIST start 2 |
| b4 estimate · start 2 | 1.2792483859 | 1.27924838590971 | 11.1 | ✅ pass | NIST start 2 |
| b1 SE · start 2 | 16.302297817 | 16.3022978166971 | 10.7 | ✅ pass | NIST start 2 |
| b2 SE · start 2 | 2.0828735829 | 2.08287358294613 | 10.7 | ✅ pass | NIST start 2 |
| b3 SE · start 2 | 0.19566123451 | 0.195661234508876 | 11.2 | ✅ pass | NIST start 2 |
| b4 SE · start 2 | 0.68761936385 | 0.687619363849727 | 12.4 | ✅ pass | NIST start 2 |
| Residual SS · start 2 | 8786.404908 | 8786.40490796315 | 11.4 | ✅ pass | NIST start 2 |
| Residual SD · start 2 | 28.262414662 | 28.2624146622702 | 11.0 | ✅ pass | NIST start 2 |

#### Nonlinear regression: Roszman1 (average difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| b1 estimate · start 1 | 0.20196866396 | 0.201968663960909 | 11.3 | ✅ pass | NIST start 1 |
| b2 estimate · start 1 | -6.1953516256e-06 | -6.19535162557594e-06 | 11.4 | ✅ pass | NIST start 1 |
| b3 estimate · start 1 | 1204.4556708 | 1204.45567078361 | 10.9 | ✅ pass | NIST start 1 |
| b4 estimate · start 1 | -181.34269537 | -181.34269536905 | 11.3 | ✅ pass | NIST start 1 |
| b1 SE · start 1 | 0.019172666023 | 0.019172666022852 | 11.1 | ✅ pass | NIST start 1 |
| b2 SE · start 1 | 3.2058931691e-06 | 3.20589316912883e-06 | 11.0 | ✅ pass | NIST start 1 |
| b3 SE · start 1 | 74.050983057 | 74.0509830570249 | 12.5 | ✅ pass | NIST start 1 |
| b4 SE · start 1 | 49.573513849 | 49.5735138494344 | 11.1 | ✅ pass | NIST start 1 |
| Residual SS · start 1 | 0.00049484847331 | 0.00049484847330969 | 12.2 | ✅ pass | NIST start 1 |
| Residual SD · start 1 | 0.004854298406 | 0.00485429840602606 | 11.3 | ✅ pass | NIST start 1 |
| b1 estimate · start 2 | 0.20196866396 | 0.201968663960909 | 11.3 | ✅ pass | NIST start 2 |
| b2 estimate · start 2 | -6.1953516256e-06 | -6.19535162557593e-06 | 11.4 | ✅ pass | NIST start 2 |
| b3 estimate · start 2 | 1204.4556708 | 1204.45567078361 | 10.9 | ✅ pass | NIST start 2 |
| b4 estimate · start 2 | -181.34269537 | -181.34269536905 | 11.3 | ✅ pass | NIST start 2 |
| b1 SE · start 2 | 0.019172666023 | 0.019172666022852 | 11.1 | ✅ pass | NIST start 2 |
| b2 SE · start 2 | 3.2058931691e-06 | 3.20589316912882e-06 | 11.0 | ✅ pass | NIST start 2 |
| b3 SE · start 2 | 74.050983057 | 74.0509830570248 | 12.5 | ✅ pass | NIST start 2 |
| b4 SE · start 2 | 49.573513849 | 49.5735138494343 | 11.1 | ✅ pass | NIST start 2 |
| Residual SS · start 2 | 0.00049484847331 | 0.000494848473309689 | 12.2 | ✅ pass | NIST start 2 |
| Residual SD · start 2 | 0.004854298406 | 0.00485429840602605 | 11.3 | ✅ pass | NIST start 2 |

#### Nonlinear regression: Thurber (higher difficulty)

| Quantity | Certified | Computed | LRE | Result | Note |
|---|---|---|---|---|---|
| b1 estimate · start 1 | 1288.13968 | 1288.13967995376 | 10.4 | ✅ pass | NIST start 1 |
| b2 estimate · start 1 | 1491.0792535 | 1491.07925354138 | 10.6 | ✅ pass | NIST start 1 |
| b3 estimate · start 1 | 583.23836877 | 583.238368766088 | 11.2 | ✅ pass | NIST start 1 |
| b4 estimate · start 1 | 75.416644291 | 75.4166442908976 | 11.9 | ✅ pass | NIST start 1 |
| b5 estimate · start 1 | 0.96629502864 | 0.966295028644055 | 11.4 | ✅ pass | NIST start 1 |
| b6 estimate · start 1 | 0.39797285797 | 0.397972857973651 | 11.0 | ✅ pass | NIST start 1 |
| b7 estimate · start 1 | 0.049727297349 | 0.0497272973486836 | 11.2 | ✅ pass | NIST start 1 |
| b1 SE · start 1 | 4.6647963344 | 4.66479633435637 | 11.0 | ✅ pass | NIST start 1 |
| b2 SE · start 1 | 39.571156086 | 39.5711560863528 | 11.0 | ✅ pass | NIST start 1 |
| b3 SE · start 1 | 28.698696102 | 28.6986961019276 | 11.6 | ✅ pass | NIST start 1 |
| b4 SE · start 1 | 5.567537027 | 5.56753702710027 | 10.7 | ✅ pass | NIST start 1 |
| b5 SE · start 1 | 0.031333340687 | 0.0313333406874069 | 10.9 | ✅ pass | NIST start 1 |
| b6 SE · start 1 | 0.014984928198 | 0.0149849281978925 | 11.1 | ✅ pass | NIST start 1 |
| b7 SE · start 1 | 0.0065842344623 | 0.00658423446240435 | 10.8 | ✅ pass | NIST start 1 |
| Residual SS · start 1 | 5642.7082397 | 5642.70823966697 | 11.2 | ✅ pass | NIST start 1 |
| Residual SD · start 1 | 13.714600784 | 13.7146007836745 | 10.6 | ✅ pass | NIST start 1 |
| b1 estimate · start 2 | 1288.13968 | 1288.13967995375 | 10.4 | ✅ pass | NIST start 2 |
| b2 estimate · start 2 | 1491.0792535 | 1491.07925354389 | 10.5 | ✅ pass | NIST start 2 |
| b3 estimate · start 2 | 583.23836877 | 583.23836876784 | 11.4 | ✅ pass | NIST start 2 |
| b4 estimate · start 2 | 75.416644291 | 75.41664429124 | 11.5 | ✅ pass | NIST start 2 |
| b5 estimate · start 2 | 0.96629502864 | 0.966295028645747 | 11.2 | ✅ pass | NIST start 2 |
| b6 estimate · start 2 | 0.39797285797 | 0.397972857974423 | 11.0 | ✅ pass | NIST start 2 |
| b7 estimate · start 2 | 0.049727297349 | 0.0497272973491876 | 11.4 | ✅ pass | NIST start 2 |
| b1 SE · start 2 | 4.6647963344 | 4.66479633435455 | 11.0 | ✅ pass | NIST start 2 |
| b2 SE · start 2 | 39.571156086 | 39.5711560846183 | 10.5 | ✅ pass | NIST start 2 |
| b3 SE · start 2 | 28.698696102 | 28.6986961006721 | 10.3 | ✅ pass | NIST start 2 |
| b4 SE · start 2 | 5.567537027 | 5.56753702685036 | 10.6 | ✅ pass | NIST start 2 |
| b5 SE · start 2 | 0.031333340687 | 0.0313333406862282 | 10.6 | ✅ pass | NIST start 2 |
| b6 SE · start 2 | 0.014984928198 | 0.014984928197326 | 10.3 | ✅ pass | NIST start 2 |
| b7 SE · start 2 | 0.0065842344623 | 0.00658423446210872 | 10.5 | ✅ pass | NIST start 2 |
| Residual SS · start 2 | 5642.7082397 | 5642.70823966704 | 11.2 | ✅ pass | NIST start 2 |
| Residual SD · start 2 | 13.714600784 | 13.7146007836746 | 10.6 | ✅ pass | NIST start 2 |

#### Published example: Grubbs' test (e-Handbook §1.3.5.17.1)

Tietjen & Moore mass-spectrometer data. The Handbook's critical value (2.032) is for a one-sided test of the maximum; the app's test is two-sided, so only G is compared.

| Quantity | Published | App | Result | Note |
|---|---|---|---|---|
| G | 2.4687 | 2.46876461121245 | ✅ pass |  |

#### Published example: Generalized ESD (Rosner) test (e-Handbook §1.3.5.17.3)

Rosner (1983) data, up to 10 outliers, α = 0.05.

| Quantity | Published | App | Result | Note |
|---|---|---|---|---|
| R1 | 3.118 | 3.11890604898244 | ✅ pass |  |
| R2 | 2.942 | 2.94297311364351 | ✅ pass |  |
| R3 | 3.179 | 3.17942393671784 | ✅ pass |  |
| R4 | 2.810 | 2.81018114442759 | ✅ pass |  |
| R5 | 2.815 | 2.81557956344428 | ✅ pass |  |
| R6 | 2.848 | 2.84817162793034 | ✅ pass |  |
| R7 | 2.279 | 2.27932705499034 | ✅ pass |  |
| R8 | 2.310 | 2.3103660590543 | ✅ pass |  |
| R9 | 2.101 | 2.10158065102414 | ✅ pass |  |
| R10 | 2.067 | 2.06717807802536 | ✅ pass |  |
| λ1 | 3.158 | 3.15879394088749 | ✅ pass |  |
| λ2 | 3.151 | 3.15143002331601 | ✅ pass |  |
| λ3 | 3.143 | 3.14388968503199 | ✅ pass |  |
| λ4 | 3.136 | 3.13616495605779 | ✅ pass |  |
| λ5 | 3.128 | 3.128247334331 | ✅ pass |  |
| λ6 | 3.120 | 3.12012773831482 | ✅ pass |  |
| λ7 | 3.111 | 3.11179645428999 | ✅ pass |  |
| λ8 | 3.103 | 3.10324307760228 | ✅ pass |  |
| λ9 | 3.094 | 3.09445644702339 | ✅ pass |  |
| λ10 | 3.085 | 3.0854245712431 | ✅ pass |  |

#### Published example: Runs test (e-Handbook §1.3.5.13)

LEW.DAT (identical to the NIST StRD Lew dataset); runs above/below the median.

| Quantity | Published | App | Result | Note |
|---|---|---|---|---|
| Z | 2.6938 | 2.69378259079397 | ✅ pass |  |

#### Published example: One-way ANOVA (3 groups) (e-Handbook §7.4.3.3)

| Quantity | Published | App | Result | Note |
|---|---|---|---|---|
| SS treatments | 27.897 | 27.8973333333333 | ✅ pass |  |
| SS error | 17.452 | 17.452 | ✅ pass |  |
| SS total | 45.349 | 45.3493333333333 | ✅ pass |  |
| MS treatments | 13.949 | 13.9486666666667 | ✅ pass |  |
| MS error | 1.454 | 1.45433333333333 | ✅ pass |  |
| F | 9.59 | 9.59110703644281 | ✅ pass |  |

#### Published example: One-way ANOVA (4 groups) (e-Handbook §7.4.3.6)

| Quantity | Published | App | Result | Note |
|---|---|---|---|---|
| SS treatments | 38.820 | 38.82 | ✅ pass |  |
| SS error | 21.292 | 21.292 | ✅ pass |  |
| SS total | 60.112 | 60.112 | ✅ pass |  |
| MS treatments | 12.940 | 12.94 | ✅ pass |  |
| MS error | 1.331 | 1.33075 | ✅ pass |  |
| F | 9.724 | 9.72383993988352 | ✅ pass |  |

#### Published example: Tukey's method (e-Handbook §7.4.7.1)

95% simultaneous intervals for all pairs (data of §7.4.3.6).

| Quantity | Published | App | Result | Note |
|---|---|---|---|---|
| μ2 − μ1 lower | 0.29 | 0.292631621463798 | ✅ pass |  |
| μ2 − μ1 upper | 4.47 | 4.4673683785362 | ✅ pass |  |
| μ3 − μ1 lower | 1.13 | 1.1326316214638 | ✅ pass |  |
| μ3 − μ1 upper | 5.31 | 5.3073683785362 | ✅ pass |  |
| μ1 − μ4 lower | -2.25 | -2.2473683785362 | ✅ pass |  |
| μ1 − μ4 upper | 1.93 | 1.9273683785362 | ✅ pass |  |
| μ2 − μ3 lower | -2.93 | -2.9273683785362 | ✅ pass |  |
| μ2 − μ3 upper | 1.25 | 1.2473683785362 | ✅ pass |  |
| μ2 − μ4 lower | 0.13 | 0.132631621463799 | ✅ pass |  |
| μ2 − μ4 upper | 4.31 | 4.3073683785362 | ✅ pass |  |
| μ3 − μ4 lower | 0.97 | 0.972631621463798 | ✅ pass |  |
| μ3 − μ4 upper | 5.15 | 5.1473683785362 | ✅ pass |  |

#### Published example: Kruskal–Wallis test (e-Handbook §7.4.1)

The Handbook's H has no tie correction; the app (like R's kruskal.test) divides by C = 1 − Σ(t³ − t)/(N³ − N), so the app's H is multiplied back by C before comparing.

| Quantity | Published | App | Result | Note |
|---|---|---|---|---|
| H (no tie correction) | 13.678 | 13.6784210526316 | ✅ pass |  |

#### Published example: Chi-square test of independence (e-Handbook §7.4.5)

Defect type by production shift (309 items).

| Quantity | Published | App | Result | Note |
|---|---|---|---|---|
| χ² | 19.18 | 19.1779721673568 | ✅ pass |  |
| df | 6 | `6` | ✅ pass | pre-formatted text cell |
| p | 0.00387 | 0.00387338883806964 | ✅ pass |  |

#### Published example: Two-way ANOVA (e-Handbook §7.4.3.8)

The Handbook's p-values were computed from the rounded F values (its AB p = .298 is the p of F = 1.34; F = 1.3444 gives 0.2973), so only F is compared.

| Quantity | Published | App | Result | Note |
|---|---|---|---|---|
| F (A: lab) | 100.28 | 100.277777777778 | ✅ pass |  |
| F (B: material) | 21.81 | 21.8111111111111 | ✅ pass |  |
| F (AB) | 1.34 | 1.34444444444445 | ✅ pass |  |

#### Published example: Fisher's exact test (e-Handbook §7.3.3)

2×2 table (2, 5 / 3, 2); one-sided p summing the observed and more extreme tables.

| Quantity | Published | App | Result | Note |
|---|---|---|---|---|
| one-sided p | 0.31060 | 0.310606060606061 | ✅ pass |  |

#### Published example: Two-sample t-test (e-Handbook §1.3.5.3)

AUTO83B.DAT: miles per gallon, U.S. vs Japanese cars; the pooled-variance test.

| Quantity | Published | App | Result | Note |
|---|---|---|---|---|
| Mean (U.S.) | 20.14458 | 20.144578313253 | ✅ pass | within 1e-05 (Dataplot is single precision) |
| SD (U.S.) | 6.41470 | 6.41469934324324 | ✅ pass | within 1e-05 (Dataplot is single precision) |
| SE mean (U.S.) | 0.40652 | 0.406515053363668 | ✅ pass | within 1e-05 (Dataplot is single precision) |
| Mean (Japan) | 30.48101 | 30.4810126582278 | ✅ pass | within 1e-05 (Dataplot is single precision) |
| SD (Japan) | 6.10771 | 6.10771004864337 | ✅ pass | within 1e-05 (Dataplot is single precision) |
| SE mean (Japan) | 0.68717 | 0.687171067809296 | ✅ pass | within 1e-05 (Dataplot is single precision) |
| T (pooled) | -12.62059 | -12.6205912887244 | ✅ pass | within 1e-05 (Dataplot is single precision) |
| df | 326 | 326 | ✅ pass | within 1e-05 (Dataplot is single precision) |

#### Published example: One-sample t-test and CI of the mean (e-Handbook §1.3.5.2)

ZARR13.DAT: heat-flow-meter calibration factor.

| Quantity | Published | App | Result | Note |
|---|---|---|---|---|
| Mean | 9.261460 | 9.26146075897436 | ✅ pass | within 1e-05 (Dataplot is single precision) |
| SD | 0.022789 | 0.0227887974248417 | ✅ pass | within 1e-05 (Dataplot is single precision) |
| 95% CI lower | 9.258242 | 9.25824213732887 | ✅ pass | within 1e-05 (Dataplot is single precision) |
| 95% CI upper | 9.264679 | 9.26467938061984 | ✅ pass | within 1e-05 (Dataplot is single precision) |
| T (μ = 5) | 2611.284 | 2611.28570613169 | ✅ pass | within 1e-05 (Dataplot is single precision) |
| df | 194 | `194` | ✅ pass | within 1e-05 (Dataplot is single precision) |

#### Published example: F-test for two variances (e-Handbook §1.3.5.9)

JAHANMI2.DAT: ceramic strength by bar batch.

| Quantity | Published | App | Result | Note |
|---|---|---|---|---|
| SD (batch 1) | 65.54909 | 65.549090265484 | ✅ pass | within 1e-05 (Dataplot is single precision) |
| SD (batch 2) | 61.85425 | 61.854248527579 | ✅ pass | within 1e-05 (Dataplot is single precision) |
| F | 1.123037 | 1.12303752330838 | ✅ pass | within 1e-05 (Dataplot is single precision) |
| df1 | 239 | `239` | ✅ pass | within 1e-05 (Dataplot is single precision) |
| df2 | 239 | `239` | ✅ pass | within 1e-05 (Dataplot is single precision) |

#### Published example: Bartlett's test (e-Handbook §1.3.5.7)

GEAR.DAT: gear diameter in 10 batches.

| Quantity | Published | App | Result | Note |
|---|---|---|---|---|
| T | 20.78580 | 20.7858734280649 | ✅ pass | within 1e-05 (Dataplot is single precision) |

#### Published example: Levene's test (median) (e-Handbook §1.3.5.10)

GEAR.DAT. The Handbook's test is based on the median, which the app calls Brown-Forsythe; its *Levene's Test* uses group means.

| Quantity | Published | App | Result | Note |
|---|---|---|---|---|
| W | 1.705910 | 1.70591769300089 | ✅ pass | within 1e-05 (Dataplot is single precision) |

#### Published example: Chi-square test for a variance (e-Handbook §1.3.5.8)

GEAR.DAT.

| Quantity | Published | App | Result | Note |
|---|---|---|---|---|
| T (σ² = 0.01) | 0.3903 | 0.390303999999999 | ✅ pass |  |
| df | 99 | `99` | ✅ pass | pre-formatted text cell |

<!-- END dossier -->
