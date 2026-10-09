# Step-by-Step Module — Progress Tracker

> **Status as of 2026-10-09:** Superseded in large part by the R-integration and
> the step-by-step unification. The engine now emits `steps` for **every** test
> automatically (`Result.steps`), the `SolvedExamplesPage` monolith was deleted,
> and summary-statistics input is supported for 48 tests. The old Tiers 4 and 6
> are now partly **done via R-backed analyses** (mixed models/GEE, causal
> inference, meta-analysis); the authoritative status is
> `docs/R_INTEGRATION_ROADMAP.md` + `docs/META_ANALYSIS_PLAN.md`. The list below
> is retained as the historical Python-only tracker.

Goal: Every test in the Test Finder has a worked example in the Step-by-Step module, plus comprehensive statistical coverage across all tiers.

## Current Status (as of 2026-10-09)

| Metric | Value |
|---|---|
| Registered analyses (`TEST_REGISTRY`) | **227** (182 Python + 45 R-backed) |
| Engine tests (`pytest engine/tests_auto`) | **347 pass** |
| Frontend unit tests (`vitest`) | **17 pass** |
| Step-by-step derivations | emitted for every analysis |

**Remaining work (current):** Phase R7 (power & adaptive trial design),
Meta-Analysis Phase 3–5 (NMA/DTA/dose-response, RoB/GRADE/RevMan), and Bayesian
analysis. See the roadmaps for detail.

<details>
<summary>Historical Python-only tracker (91 implemented, pre-R)</summary>

| Implemented | Remaining (Tiers 4–6) | Total |
|-------------|----------------------|-------|
| 91          | ~30+                 | 120+  |

---

## Implemented (91)

### One-sample (10)
- [x] One-sample t-test
- [x] One-sample z-test
- [x] One-sample Proportion Test (Binomial Test)
- [x] Binomial Test (Exact)
- [x] Sign Test (One-sample)
- [x] One-sample Wilcoxon Signed-Rank Test
- [x] Chi-Square Goodness-of-Fit Test
- [x] Multinomial Test
- [x] Runs Test for Randomness
- [x] Poisson Goodness-of-Fit Test

### Two-sample Independent (12)
- [x] Student's t-test (Independent)
- [x] Welch's t-test (Independent, Unequal Variances)
- [x] Yuen's Trimmed t-test
- [x] F-Test for Two Variances
- [x] Equivalence Test (TOST)
- [x] Mann-Whitney U Test
- [x] Mood's Median Test
- [x] Brunner-Munzel Test
- [x] Two-Sample Kolmogorov-Smirnov Test
- [x] Permutation Test (Independent)
- [x] Barnard's Exact Test
- [x] Boschloo's Exact Test

### Two-sample Paired (4)
- [x] Paired t-test
- [x] Sign Test (Paired)
- [x] Wilcoxon Signed-Rank Test
- [x] McNemar's Test

### Paired — Additional (1)
- [x] Cochran's Q Test

### Multi-sample (13)
- [x] One-way ANOVA
- [x] One-way Welch ANOVA
- [x] Repeated Measures ANOVA
- [x] Two-way ANOVA
- [x] ANCOVA
- [x] MANOVA
- [x] Hotelling's T-Squared
- [x] Kruskal-Wallis Test
- [x] Friedman Test
- [x] Jonckheere-Terpstra Test
- [x] Page Test
- [x] Permutation MANOVA
- [x] **Mixed ANOVA (Between × Within)** ← NEW (Tier 3)

### Categorical (8)
- [x] Chi-Square Test
- [x] Chi-Square Test of Independence
- [x] Fisher's Exact Test
- [x] Cochran-Mantel-Haenszel Test
- [x] Two-sample Proportion Test
- [x] Goodness-of-Fit G-Test
- [x] Stuart-Maxwell Test

### Correlation & Association (6)
- [x] Pearson Correlation
- [x] Spearman Rank Correlation
- [x] Point-Biserial Correlation
- [x] Kendall's Tau-b
- [x] Gwet's AC1
- [x] Krippendorff's Alpha

### Regression & Prediction (9)
- [x] Simple Linear Regression
- [x] Multiple Linear Regression
- [x] Logistic Regression
- [x] Multinomial Logistic Regression
- [x] Ordinal Logistic Regression
- [x] Poisson Regression
- [x] Negative Binomial Regression
- [x] **Polynomial Regression** ← NEW (Tier 2)
- [x] **Calibration Assessment** ← NEW (Tier 2)

### Estimation & Uncertainty (3) ← NEW CATEGORY
- [x] **Prediction Interval** ← NEW (Tier 1)
- [x] **Bootstrap Confidence Intervals** ← NEW (Tier 3)
- [x] **Non-Inferiority Test** ← NEW (Tier 1)

### Diagnostic Accuracy (3)
- [x] Sensitivity & Specificity Analysis
- [x] ROC Curve Analysis
- [x] Likelihood Ratio Analysis

### Agreement & Reliability (8)
- [x] Cohen's Kappa (Agreement Analysis)
- [x] Bland-Altman Analysis
- [x] Weighted Kappa
- [x] Fleiss' Kappa
- [x] Intraclass Correlation Coefficient (ICC)
- [x] **SEM & MDC (Measurement Error)** ← NEW (Tier 1)
- [x] **Intra-Rater Reliability (Test-Retest)** ← NEW (Tier 3)

### Survival Analysis (4)
- [x] Kaplan-Meier Survival Analysis
- [x] Cox Proportional Hazards Regression
- [x] Log-Rank Test
- [x] **Parametric Survival Model** ← NEW (Tier 3)

### Trend / Time Series (2)
- [x] Runs Test for Randomness
- [x] Mann-Kendall Trend Test

### Structure Discovery (5)
- [x] PCA
- [x] Factor Analysis
- [x] Cluster Analysis (K-Means)
- [x] **Hierarchical Clustering** ← NEW (Tier 2)
- [x] **Linear Discriminant Analysis** ← NEW (Tier 2)

### Model Diagnostics (1)
- [x] Hosmer-Lemeshow Test

### Assumptions & Diagnostics (7 new) ← NEW CATEGORY
- [x] **Tolerance (Multicollinearity)** ← NEW (Tier 1)
- [x] **DFBETAs (Influential Points)** ← NEW (Tier 1)
- [x] **Mauchly's Test of Sphericity** ← NEW (Tier 2)
- [x] **Robust Outlier Detection (MCD)** ← NEW (Tier 2)

### Resampling & Nonparametric Inference (1 new)
- [x] **General Permutation Test** ← NEW (Tier 3)

---

## Remaining: Tiers 4–6 (historical — status now per the roadmaps)

### Tier 4 — Hard (new dependency or significant infrastructure)
| # | Test | Category | Difficulty | Risk | Status |
|---|------|----------|-----------|------|--------|
| 18 | Linear Mixed-Effects Models | Repeated-Measures | Hard | High | ✅ Done (R4) |
| 19 | GEE (Generalized Estimating Equations) | Repeated-Measures | Hard | High | ✅ Done (R4) |
| 20 | Canonical Correlation | Multivariate | Hard | High | ⏳ Open |
| 21 | Discriminant Analysis (full classification output) | Multivariate | Medium-High | Medium | ✅ Done |
| 22 | MDS (Multidimensional Scaling) | Multivariate | Medium-High | Medium | ⏳ Open |

### Tier 5 — Very Hard (entire new module with design decisions)
| # | Test | Category | Difficulty | Risk | Status |
|---|------|----------|-----------|------|--------|
| 23 | Cross-Validation Framework | Prediction | Very Hard | Very High | ◐ Partial (`r_prediction_validate`) |
| 24 | Competing Risks | Survival | Very Hard | High | ✅ Done (R2) |
| 25 | Longitudinal Regression | Repeated-Measures | Very Hard | High | ✅ Done (R4, mixed/MMRM) |
| 26 | Jackknife | Resampling | Easy | Low (low value) | ⏳ Open |

### Tier 6 — Major New Domain (entire category from scratch)
| # | Category | Items | Difficulty | Risk |
|---|----------|-------|-----------|------|
| 27 | **Meta-Analysis** | Fixed/random effects, forest plots, funnel plots, Egger's test, meta-regression, heterogeneity (Q, I², τ²) | Very Hard | Very High | ✅ Done (R1, Meta tab) |
| 28 | **Causal Inference** | Propensity scores, IPW, DiD, IV, mediation, DAGs | Very Hard | Very High | ✅ Done (R6) |

</details>

---

## Notes

- Each test emits `Result.steps`; the engine authors the derivation and the
  frontend renders it (the legacy `SolvedExamplesPage`/solver modules are gone).
- Display formulas use `$$...$$` delimiters (KaTeX display mode).
- Summary-statistics input is supported for 48 tests via
  `engine/summary_input.py` + `shared/summary_tests.json`.
- All original finder tests are implemented in the registry; R-backed analyses
  (45) cover mixed models/GEE, psychometrics/SEM/IRT, causal inference,
  reporting, survival/prediction and meta-analysis.
