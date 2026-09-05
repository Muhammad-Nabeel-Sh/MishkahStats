# Step-by-Step Module — Progress Tracker

Goal: Every test in the Test Finder (74 total) has a worked example in the Step-by-Step module.

## Current Status

| Implemented | Remaining | Total |
|-------------|-----------|-------|
| 74          | 0         | 74    |

---

## Implemented (74)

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

### Multi-sample (12)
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

### Regression & Prediction (7)
- [x] Simple Linear Regression
- [x] Multiple Linear Regression
- [x] Logistic Regression
- [x] Multinomial Logistic Regression
- [x] Ordinal Logistic Regression
- [x] Poisson Regression
- [x] Negative Binomial Regression

### Diagnostic Accuracy (3)
- [x] Sensitivity & Specificity Analysis
- [x] ROC Curve Analysis
- [x] Likelihood Ratio Analysis

### Agreement & Reliability (6)
- [x] Cohen's Kappa (Agreement Analysis)
- [x] Bland-Altman Analysis
- [x] Weighted Kappa
- [x] Fleiss' Kappa
- [x] Intraclass Correlation Coefficient (ICC)

### Survival Analysis (3)
- [x] Kaplan-Meier Survival Analysis
- [x] Cox Proportional Hazards Regression
- [x] Log-Rank Test

### Trend / Time Series (2)
- [x] Runs Test for Randomness
- [x] Mann-Kendall Trend Test

### Structure Discovery (3)
- [x] PCA
- [x] Factor Analysis
- [x] Cluster Analysis

### Model Diagnostics (1)
- [x] Hosmer-Lemeshow Test

---

## Notes

- Each test has: `computeXxx()` JS function + template UI inputs + `TEST_GROUPS` entry + `<div class="card">` block
- Display formulas use `$$...$$` delimiters (KaTeX display mode)
- Steps array: `{ num, title, formula?, table?, subresult? }`
- Summary table: `{ columns, data }` + `summaryCsv` + `summaryCsvFilename`
- All 74 tests from the Test Finder are now implemented
