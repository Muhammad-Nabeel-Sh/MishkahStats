# Missing Tests & Features — Implementation Roadmap

> **Status as of 2026-10-09: largely superseded.** The app now ships **245
> analyses** (182 Python + 45 R-backed), with full data-preparation, explore, and
> diagnostics coverage, mixed models, psychometrics/SEM/IRT, causal inference,
> meta-analysis, reporting, and a **Trial Design** page (R7: group-sequential,
> prediction-model sample size, cluster-randomised power). Most Part A/B items
> below are implemented. Remaining open areas: Bayesian models, control
> charts/DOE, nonlinear curve fitting, ARIMA forecasting, and some exact tests.
> The historical roadmap below is retained for background.

Status (historical): the desktop app originally shipped **73 runnable analyses** (71 legacy tests +
2 post-hoc runners), all verified against scipy/statsmodels/sklearn golden scripts.
This document lists everything that is *not yet implemented*, in detail, for future phases.

- **Part A** — features that already exist in the legacy Streamlit webapp but have
  not been ported to the desktop app.
- **Part B** — statistical tests that exist in *neither* app and are candidates for
  new development.
- **Part C** — cross-cutting infrastructure that unlocks whole families of tests.

## Current status (2026-10-09)

| Part | Area | Status |
|---|---|---|
| A1 | Diagnostics suite | ✅ Done (normality/homogeneity/residuals/outliers/collinearity/influence/sphericity/time-series) |
| A2 | Factor Analysis | ✅ Done (`factor_analysis` + R5 CFA/SEM/growth/reliability/IRT) |
| A3 | Control Charts (X̄-R, Cp/Cpk, Shewhart) | ✅ Done — **Quality & SPC** group (X̄-R/S, I-MR, p/np/c/u, EWMA, CUSUM + WE/Nelson rules), process capability (Cp/Cpk/Pp/Ppk, Box-Cox/percentile), Gage R&R, Pareto, and a **Design of Experiments** page |
| A4 | Power Calculator | ✅ Done (34 calculators) |
| A5 | Graph Explorer / Builder / Tabulation / Distributions | ✅ Done |
| A6 | Study Designs, step-by-step, summary input, Glossary | ✅ Done |
| B1 | One-sample extensions | ◐ χ² variance, bootstrap CI, von Neumann done; Cox-Stuart, one-sample Hotelling ⏳ |
| B2 | Two-sample rank extensions | ⏳ Mostly open (permutation t done) |
| B3 | Scale/dispersion tests | ⏳ Open |
| B4 | ANOVA-family extensions | ◐ MANOVA statistics done; Brown-Forsythe/van der Waerden/Alexander-Govern/Quade ⏳ |
| B5 | MANOVA statistics | ✅ Done (Pillai, Hotelling-Lawley, Roy — 2026-10-09) |
| B6 | Categorical & exact | ◐ Risk/NNT/attributable (epi) done; Cochran-Armitage/FFH/Breslow-Day/Bowker ⏳ |
| B7 | Correlation extensions | ⏳ Open |
| B8 | Regression extensions | ◐ Mixed/GEE/mediation/RESET/Chow/Breusch-Godfrey done; ridge/lasso/quantile/Tobit/beta/ZIP ⏳ |
| B9 | Survival extensions | ◐ RMST/AFT/Fine-Gray/time-varying/Schoenfeld done (R2); weighted log-rank/Nelson-Aalen/actuarial ⏳ |
| B10 | Diagnostic accuracy | ◐ DeLong/decision curves/method comparison done; partial AUC, NRI/IDI ⏳ |
| B11 | Time series | ◐ Ljung-Box/KPSS/ADF/Pettitt/Mann-Kendall done; Phillips-Perron/seasonal MK/Theil-Sen ⏳ |
| B12 | Agreement extensions | ◐ AC1/basic ICC done; AC2/Brennan-Prediger/Bangdiwala/average-measures ICC ⏳ |
| B13 | Equivalence & multiple testing | ◐ TOST/non-inferiority done; paired/one-sample TOST, q-values ⏳ |
| B14 | Effect sizes & exact frameworks | ◐ Permutation/bootstrap done; Cliff's delta/Vargha-Delaney/common-language ⏳ |
| C | Cross-cutting infrastructure | ◐ Multiple-testing correction + split-file done; survey weights, report PDF/LaTeX export ⏳ |

**Roadmap position:** the ⏳ items here are sequenced **after Phase R7 and Meta
Phase 3–5** (see "Suggested priority order" at the end). The MIGRATION_PLAN.md
remaining items (packaging, syntax replay) also sit in that post-R7 slot.

---

## Part A — Legacy webapp features not yet ported

### A1. Data Screening & Diagnostics (`features/diagnostics.py`) — ✅ Done

The finder's "Recommended Assumption Checks" section cross-links to these. Highest
priority, because every parametric test's assumptions can be verified with them.

| Group | Tests |
|---|---|
| Normality | Shapiro-Wilk, Kolmogorov-Smirnov, Anderson-Darling, Jarque-Bera, D'Agostino-Pearson omnibus |
| Homogeneity of variance | Levene's, Bartlett's, Fligner-Killeen, Brown-Forsythe, Cochran's C (outlier variance) |
| Linearity / residuals | Rainbow test (linearity), Durbin-Watson (autocorrelation), Breusch-Pagan, White's test (heteroscedasticity) |
| Outlier detection | Grubbs' (single), Rosner's (multiple), Mahalanobis distance (multivariate), IQR method |
| Multicollinearity | Variance Inflation Factor (VIF), Condition Index |
| Influential points | Cook's Distance, DFFITS, Leverage / hat values |
| Data prep | Data Transformation Explorer (log, sqrt, Box-Cox, Yeo-Johnson) |

Implementation note: these fit the existing dialog/result-block architecture — each
becomes a registry entry with a numeric-variable role.

### A2. Factor Analysis app (`features/factor_analysis.py`) — ✅ Done

- Principal Component Analysis: scree plot, variance explained, loadings, score plot
- Factor Analysis: varimax/quartimax/oblimin rotations, factor loadings
- KMO measure of sampling adequacy, Bartlett's test of sphericity
- Cronbach's alpha with item-total statistics and α-if-deleted

### A3. Control Charts (`features/control_charts.py`) — ✅ Done

- X̄-R (means and ranges) charts with control limits
- Process capability: Cp, Cpk, Pp, Ppk
- Shewhart rules (trends, shifts, out-of-control patterns)

### A4. Power Calculator (`features/power_calculator.py`) — ✅ Done

- A-priori power / sample-size calculation for t-tests, ANOVA, proportions, chi-square
- Post-hoc observed power and sensitivity curves

### A5. Exploratory tools — ✅ Done

- Graph Explorer (`graph_explorer.py`) — point-and-click chart builder
- Tabulation (`tabulation.py`) — cross-tabulation with custom margins
- Distributions (`distributions.py`) — interactive PDF/CDF explorer

### A6. Educational content — ✅ Done

- Study Designs wizard + bias matrix + bias checklist (`study_designs.py`)
- Step-by-step derivations — now engine-authored (`Result.steps`), rendered in Output; summary-statistics input supported for 48 tests
- Statistical glossary (`glossary.py`) — currently missing from the finder sidebar

---

## Part B — New statistical tests (neither app has them)

### B1. One-sample & single-variable tests

| Test | What it does / when to use |
|---|---|
| χ² test for a population variance | Tests H₀: σ² = σ₀² against a hypothesized variance; companion to the F-test |
| Test for coefficient of variation | Compares relative variability (SD/mean) to a reference |
| One-sample Hotelling's T² | Tests a mean vector against a hypothesized vector (multivariate one-sample) |
| Bootstrap CIs (percentile / BCa) | Distribution-free confidence intervals for mean, median, trimmed mean, SD |
| Cox-Stuart trend test | Simple sign-based monotonic trend detection in a time series |
| von Neumann ratio test | Detects serial dependence in a sequence (alternative to the runs test) |

### B2. Two-sample location tests (parametric & rank-based)

| Test | What it does / when to use |
|---|---|
| Fligner-Policello test | Robust rank test for stochastic inequality; does not require equal shapes (Brunner-Munzel alternative) |
| Baumgartner-Weiss-Schindler test | Powerful nonparametric two-sample test; good for shift with small samples |
| Epps-Singleton test | Characteristic-function based; sensitive to any distributional difference |
| Cucconi test | Joint location-scale nonparametric test (shift + spread simultaneously) |
| Lepage test | Combines Wilcoxon (location) and Ansari-Bradley (scale) |
| Zhang's Z tests (Z_K, Z_C, Z_A) | Modern omnibus two-sample tests with good power across alternatives |
| Two-sample Anderson-Darling test | CDF-based distance, more sensitive to tail differences than KS |
| Two-sample Cramér–von Mises test | CDF-based distance, sensitive to shift and scale |
| Permutation t-test | Exact/permutation version of the independent t-test (no normality assumption) |
| Exact Wilcoxon (permutation) | Exact rank-based p-value via enumeration/network algorithm |

### B3. Two-sample scale/dispersion tests (nonparametric)

| Test | What it does / when to use |
|---|---|
| Ansari-Bradley test | Nonparametric test of equal dispersion for two samples |
| Siegel-Tukey test | Rank-based spread test, robust to outliers |
| Klotz test | Normal-scores test of scale difference |
| Moses test | Robust to outliers; uses trimmed ranks |
| Conover squared-ranks test | Tests variance equality on squared ranks |
| Pitman-Morgan test | Tests equality of variances in *paired* (correlated) samples |

### B4. Multi-group tests (ANOVA family extensions)

| Test | What it does / when to use |
|---|---|
| Brown-Forsythe ANOVA (means) | Robust to unequal variances AND non-normality; complements Welch's ANOVA |
| Alexander-Govern test | Robust omnibus test using normalizing variance-stabilizing transforms |
| van der Waerden test | Parametric-style ANOVA on normal scores (powerful nonparametric option) |
| k-sample Anderson-Darling test | Tests whether k samples share the same distribution |
| Quade test | Weighted-rank alternative to Friedman; more powerful with few treatments |
| Durbin test | Friedman equivalent for balanced incomplete block designs |
| Skillings-Mack test | Friedman generalization allowing missing observations |
| MANCOVA | MANOVA with continuous covariates |
| Repeated-Measures MANOVA | Multivariate within-subjects design |

### B5. MANOVA test statistics — ✅ Done (2026-10-09)

| Statistic | Notes |
|---|---|
| Pillai's trace | Most robust to assumption violations |
| Roy's largest root | Most powerful when the effect is concentrated in one dimension |
| Lawley-Hotelling trace | Preferred when group differences are spread across dimensions |
| Bartlett's test of sphericity | Tests whether the correlation matrix is an identity (pre-PCA check) |

### B6. Categorical & exact tests

| Test | What it does / when to use |
|---|---|
| Cochran-Armitage trend test | Tests for a linear trend in binomial proportions across ordered groups |
| Fisher-Freeman-Halton test | Exact generalization of Fisher's exact test to r×c tables |
| Conditional exact r×c test | Network-algorithm exact p-value for sparse contingency tables |
| Breslow-Day test | Tests homogeneity of odds ratios across strata (validates CMH pooling) |
| Woolf's test | Heterogeneity of odds ratios in stratified 2×2 tables |
| Zelen's exact test | Exact homogeneity of odds ratios |
| Tarone's adjustment | Bias correction for Breslow-Day in sparse strata |
| Exact McNemar | Binomial-exact version of McNemar for small discordant counts |
| Bowker's symmetry test | Generalizes McNemar to k×k (tests full symmetry, not just marginals) |
| Bhapkar's test | Marginal homogeneity alternative to Stuart-Maxwell (uses different variance) |
| Lehmacher's test | Another marginal-homogeneity statistic for paired ordinal data |
| Goodman-Kruskal gamma | Ordinal association measure (rank concordance for categorical data) |
| Somers' D | Asymmetric ordinal association (direction matters) |
| Kendall's τ-c | Ordinal association corrected for table size |
| Yule's Q / Y | Odds-ratio-based association measures for 2×2 tables |
| Risk ratio & risk difference | Effect measures with exact/approximate CIs for cohort data |
| Number Needed to Treat (NNT) | Clinical translation of risk difference with CI |
| Attributable risk | Exposure-attributable fraction in epidemiology |

### B7. Correlation extensions

| Test | What it does / when to use |
|---|---|
| Partial correlation (Pearson & Spearman) | Correlation of two variables controlling for one or more others |
| Semi-partial correlation | Unique contribution of a predictor beyond others |
| Distance correlation (dCor) | Detects non-linear and non-monotonic dependence (dCor = 0 iff independent) |
| Tetrachoric correlation | Correlation between two latent normal variables observed as binary |
| Polychoric correlation | Correlation between two ordinal variables via latent thresholds |
| Polyserial correlation | Correlation between a continuous and an ordinal variable |
| Kendall's τ-c | (see B6 — also applicable to tied continuous data) |

### B8. Regression models & diagnostics

| Test / Model | What it does / when to use |
|---|---|
| Ridge / Lasso / Elastic Net | Regularized regression for collinear or high-dimensional predictors |
| Robust regression (Huber, bisquare) | Down-weights outliers instead of deleting them |
| Quantile regression | Models conditional medians/quantiles; robust to heteroscedasticity |
| Tobit regression | Censored continuous outcomes (detection limits, ceilings) |
| Beta regression | Outcomes strictly in (0, 1): proportions, rates, scores |
| Zero-inflated Poisson / hurdle models | Count data with excess zeros |
| Mixed-effects models (LMM/GLMM) | Repeated measures / clustered data with random intercepts and slopes |
| Generalized Estimating Equations (GEE) | Population-average repeated-measures analysis |
| Mediation analysis (Sobel + bootstrap) | Indirect effects X → M → Y |
| Canonical Correlation Analysis (CCA) | Relationships between two sets of variables |
| Ramsey RESET test | Functional-form misspecification in OLS |
| Breusch-Godfrey test | Higher-order serial correlation in residuals |
| Chow break-point test | Structural change between subsamples |
| Pearson / deviance GOF for logistic | Model fit beyond Hosmer-Lemeshow |
| Brier score & calibration slope | Probabilistic calibration of predictions |

### B9. Survival analysis

| Test / Model | What it does / when to use |
|---|---|
| Gehan-Breslow weighted log-rank | Weights early differences more heavily |
| Tarone-Ware weighted log-rank | Intermediate weighting between log-rank and Gehan |
| Fleming-Harrington G(ρ,γ) family | Configurable weights; includes all classic weighted log-rank tests |
| Nelson-Aalen estimator | Cumulative hazard estimation, complement to KM |
| Actuarial life tables | Survival estimates for interval-censored/grouped data |
| Restricted mean survival time (RMST) | Interpretable alternative when PH assumption fails |
| Parametric AFT models | Weibull, exponential, log-normal, log-logistic survival regression |
| Schoenfeld residuals test | Verifies the proportional-hazards assumption |
| Martingale residuals | Detects outliers / functional form in Cox models |
| Fine-Gray competing risks | Cumulative incidence with competing events |
| Time-varying covariates in Cox | Predictors whose values change over follow-up |

### B10. Diagnostic accuracy (beyond ROC basics)

| Test | What it does / when to use |
|---|---|
| DeLong test | Compares AUCs of two tests on the same subjects |
| Partial AUC | AUC restricted to a clinically relevant FPR range |
| Youden's J index | Optimal cutpoint maximizing sensitivity + specificity |
| Pre/post-test probability (Fagan) | Translates LR± and prevalence into post-test risk |
| NRI / IDI | Quantifies reclassification improvement of a new biomarker |
| Decision-curve analysis | Net benefit across risk thresholds |
| Passing-Bablok regression | Method comparison robust to outliers (no normality) |
| Deming regression | Method comparison accounting for error in BOTH methods |
| Lin's concordance correlation coefficient (CCC) | Reproducibility of continuous measurements |

### B11. Time series & trend

| Test | What it does / when to use |
|---|---|
| Seasonal Mann-Kendall | Trend detection accounting for seasonal cycles |
| Theil-Sen estimator with CI | Robust slope estimate with confidence interval |
| Ljung-Box / Box-Pierce | Joint test of autocorrelation up to lag k |
| KPSS test | Stationarity (null hypothesis: series is stationary) |
| Augmented Dickey-Fuller | Unit-root test (null: non-stationary) |
| Phillips-Perron test | Unit-root test robust to serial correlation |
| Pettitt test | Single change-point detection |
| Buishand / SNHT | Homogeneity tests for climatological/hydrological series |
| Rayleigh / Watson's U² | Circular (directional/angular) data analysis |

### B12. Agreement & reliability

| Test | What it does / when to use |
|---|---|
| Gwet's AC2 | AC1 variant for ordinal weights — more stable than weighted kappa |
| Brennan-Prediger coefficient | Chance-correction alternative robust to prevalence |
| Bangdiwala B-statistic | Graphical agreement assessment (agreement chart) |
| ICC(1,k), ICC(2,k), ICC(3,k) | Average-measures ICC forms with exact CIs |
| Limits of agreement with trend | Bland-Altman with regression-based LoA when bias is proportional |

### B13. Equivalence & multiple-testing

| Test | What it does / when to use |
|---|---|
| TOST for paired samples | Equivalence of two related measurements |
| TOST one-sample vs bounds | Equivalence of a mean to a target interval |
| Non-inferiority tests | One-sided margin designs for clinical trials |
| Equivalence for proportions | TOST on risk/proportion differences |
| Benjamini-Hochberg FDR | False-discovery-rate control for many comparisons |
| q-values | FDR-adjusted p-values |

### B14. Effect sizes & exact frameworks

| Measure | Notes |
|---|---|
| Cliff's delta | Nonparametric effect size for two groups (probability of superiority) |
| Vargha-Delaney A | Standardized version of Cliff's delta |
| Common-language effect size | P(random X > random Y) — intuitive reporting |
| Generalized η² | Effect size for repeated-measures designs |
| Rank ε² | ANOVA effect size on ranks (nonparametric) |
| General permutation framework | Any statistic, any design — exact p-values by shuffling |
| Bootstrap (percentile & BCa) | CIs for any estimator; powers many "exact" variants above |

---

## Part C — Cross-cutting infrastructure

These unlock entire families from Part B and improve everything else:

1. **Diagnostics integration** — port A1 first; then wire the finder's
   "Recommended Assumption Checks" to launch them directly.
2. **Multi-variable selection in dialogs** — already supports `variables` roles;
   extend with exclusion lists (e.g., "predictors = all numeric except DV").
3. **Power/sample-size engine** — port A4; add per-test post-hoc power to every
   result block.
4. **Multiple-testing correction module** — FDR/q-values as a global option for
   post-hoc and correlation matrices.
5. **Bootstrap/permutation core** — a reusable engine helper
   (`engine/tests/exact.py`) with seeded RNG, progress reporting, and early-exit
   p-value bounds; every Part B exact test then becomes a thin wrapper.
6. **Split-file analysis** — run any test within strata of a grouping variable.
7. **Survey weights** — optional case weights for all analyses.
8. **Report export** — PDF export (HTML exists), plus LaTeX table output.

## Suggested priority order (refreshed 2026-10-09)

The earlier ordering (A1 → A2/A3 → …) is done or superseded. The remaining
backlog is sequenced **after Phase R7 and Meta Phase 3–5**:

1. **A3 Control Charts / DOE** — the only Part A module still open; also the
   competitive-audit P1 #10 gap (Minitab's stronghold).
2. **B8 extended regression** (ridge/lasso/elastic-net, robust/quantile, Tobit,
   beta, zero-inflated) — high request volume; mostly Python.
3. **B6 categorical exact** (Cochran-Armitage, Fisher-Freeman-Halton, Breslow-Day,
   Bowker) and **B2/B3 nonparametric** long tail.
4. **B11 time-series** remainder (Phillips-Perron, seasonal Mann-Kendall,
   Theil-Sen) and **B9** weighted log-rank / Nelson-Aalen / actuarial.
5. **B7/B12/B13/B14** correlation, agreement, equivalence and effect-size
   extensions.
6. **Bayesian analyses** (competitive P1 #7) — the largest remaining strategic gap.
7. **Packaging & release** (`MIGRATION_PLAN.md` Phase 6) and **true syntax replay**.

