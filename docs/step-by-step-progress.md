# Step-by-Step Module — Progress Tracker

Goal: Every test in the Test Finder has a worked example in the Step-by-Step module, plus comprehensive statistical coverage across all tiers.

## Current Status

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

## Remaining: Tiers 4–6 (Not Yet Implemented)

### Tier 4 — Hard (new dependency or significant infrastructure)
| # | Test | Category | Difficulty | Risk |
|---|------|----------|-----------|------|
| 18 | Linear Mixed-Effects Models | Repeated-Measures | Hard | High |
| 19 | GEE (Generalized Estimating Equations) | Repeated-Measures | Hard | High |
| 20 | Canonical Correlation | Multivariate | Hard | High |
| 21 | Discriminant Analysis (full classification output) | Multivariate | Medium-High | Medium |
| 22 | MDS (Multidimensional Scaling) | Multivariate | Medium-High | Medium |

### Tier 5 — Very Hard (entire new module with design decisions)
| # | Test | Category | Difficulty | Risk |
|---|------|----------|-----------|------|
| 23 | Cross-Validation Framework | Prediction | Very Hard | Very High |
| 24 | Competing Risks | Survival | Very Hard | High |
| 25 | Longitudinal Regression | Repeated-Measures | Very Hard | High |
| 26 | Jackknife | Resampling | Easy | Low (low value) |

### Tier 6 — Major New Domain (entire category from scratch)
| # | Category | Items | Difficulty | Risk |
|---|----------|-------|-----------|------|
| 27 | **Meta-Analysis** | Fixed/random effects, forest plots, funnel plots, Egger's test, meta-regression, heterogeneity (Q, I², τ²) | Very Hard | Very High |
| 28 | **Causal Inference** | Propensity scores, IPW, DiD, IV, mediation, DAGs | Very Hard | Very High |

---

## Notes

- Each test has: `computeXxx()` function + template UI inputs + `TEST_GROUPS` entry + `<div class="card">` block
- Display formulas use `$$...$$` delimiters (KaTeX display mode)
- Steps array: `{ num, title, formula?, table?, subresult? }`
- Summary table: `{ columns, data }` + `summaryCsv` + `summaryCsvFilename`
- All 74 original tests from the Test Finder are implemented
- 17 new tests added in Tiers 1–3 (September 2026): Tolerance, DFBETAs, SEM/MDC, Prediction Intervals, Non-Inferiority, Polynomial Regression, Mauchly's Sphericity, Hierarchical Clustering, Discriminant Analysis, MCD Robust Outliers, Calibration, Mixed ANOVA, Bootstrap CI, Permutation Tests, Parametric Survival, Intra-Rater Reliability
