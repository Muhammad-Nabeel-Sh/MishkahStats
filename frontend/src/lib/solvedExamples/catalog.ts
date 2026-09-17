// Solved-examples test catalog (audit S3).
//
// The single place that says which statistical tests the Solved Examples page
// offers and how they are grouped in the dropdown.  Adding a new example test
// = add its name to one of the groups here, register a computation in
// `registry.ts`, and give it default inputs in `defaults.ts`.

import type { TestGroup } from "./types";

export const TEST_GROUPS: TestGroup[] = [
  { label: "--- One-sample tests ---", disabled: true, tests: [] },
  {
    label: "One-sample tests",
    tests: [
      "One-sample t-test",
      "One-sample z-test",
      "One-sample Proportion Test (Binomial Test)",
      "Binomial Test (Exact)",
      "One-sample Wilcoxon Signed-Rank Test",
      "Chi-Square Goodness-of-Fit Test",
      "Multinomial Test",
      "Runs Test for Randomness",
      "Sign Test (One-sample)",
      "Poisson Goodness-of-Fit Test",
    ],
  },
  { label: "--- Two-sample (independent) ---", disabled: true, tests: [] },
  {
    label: "Two-sample (independent)",
    tests: [
      "Student's t-test (Independent)",
      "Welch's t-test (Independent, Unequal Variances)",
      "Yuen's Trimmed t-test",
      "F-Test for Two Variances",
      "Mann-Whitney U Test",
      "Brunner-Munzel Test",
      "Two-Sample Kolmogorov-Smirnov Test",
      "Equivalence Test (TOST)",
      "Permutation Test (Independent)",
      "Mood's Median Test",
      "Barnard's Exact Test",
      "Boschloo's Exact Test",
    ],
  },
  { label: "--- Two-sample (paired/dependent) ---", disabled: true, tests: [] },
  {
    label: "Two-sample (paired/dependent)",
    tests: ["Paired t-test", "Sign Test (Paired)", "Wilcoxon Signed-Rank Test"],
  },
  { label: "--- Multi-sample ---", disabled: true, tests: [] },
  {
    label: "Multi-sample",
    tests: [
      "One-way ANOVA",
      "Kruskal-Wallis Test",
      "Friedman Test",
      "One-way Welch ANOVA",
      "Two-way ANOVA",
      "Repeated Measures ANOVA",
      "Jonckheere-Terpstra Test",
      "ANCOVA",
      "MANOVA",
      "Hotelling's T-Squared",
      "Permutation MANOVA",
      "Page Test",
    ],
  },
  { label: "--- Categorical ---", disabled: true, tests: [] },
  {
    label: "Categorical",
    tests: [
      "Chi-Square Test of Independence",
      "Fisher's Exact Test",
      "Two-sample Proportion Test",
      "Goodness-of-Fit G-Test",
      "Chi-Square Test",
      "Cochran-Mantel-Haenszel Test",
      "Stuart-Maxwell Test",
    ],
  },
  { label: "--- Correlation & Regression ---", disabled: true, tests: [] },
  {
    label: "Correlation & Regression",
    tests: [
      "Pearson Correlation",
      "Spearman Rank Correlation",
      "Simple Linear Regression",
      "Kendall's Tau-b",
      "Point-Biserial Correlation",
      "Multiple Linear Regression",
      "Logistic Regression",
      "Poisson Regression",
      "Negative Binomial Regression",
      "Ordinal Logistic Regression",
      "Multinomial Logistic Regression",
    ],
  },
  { label: "--- Paired (additional) ---", disabled: true, tests: [] },
  {
    label: "Paired (additional)",
    tests: ["McNemar's Test", "Cochran's Q Test"],
  },
  { label: "--- Trend ---", disabled: true, tests: [] },
  {
    label: "Trend",
    tests: [
      "Mann-Kendall Trend Test",
      "Log-Rank Test",
      "Kaplan-Meier Survival Analysis",
      "Cox Proportional Hazards Regression",
    ],
  },
  { label: "--- Agreement ---", disabled: true, tests: [] },
  {
    label: "Agreement",
    tests: [
      "Cohen's Kappa",
      "Gwet's AC1",
      "Krippendorff's Alpha",
      "Weighted Kappa",
      "Fleiss' Kappa",
      "Bland-Altman Analysis",
      "Intraclass Correlation Coefficient (ICC)",
    ],
  },
  { label: "--- Diagnostic ---", disabled: true, tests: [] },
  {
    label: "Diagnostic",
    tests: ["Sensitivity & Specificity Analysis", "ROC Curve Analysis", "Likelihood Ratio Analysis"],
  },
  { label: "--- Model Diagnostics ---", disabled: true, tests: [] },
  {
    label: "Model Diagnostics",
    tests: ["Hosmer-Lemeshow Test"],
  },
  { label: "--- Structure Discovery ---", disabled: true, tests: [] },
  {
    label: "Structure Discovery",
    tests: ["PCA", "Factor Analysis", "Cluster Analysis"],
  },
  { label: "--- Assumptions & Diagnostics ---", disabled: true, tests: [] },
  {
    label: "Assumptions & Diagnostics: Normality",
    tests: [
      "Shapiro-Wilk Test",
      "Kolmogorov-Smirnov Normality Test",
      "Anderson-Darling Test",
      "Jarque-Bera Test",
      "D'Agostino-Pearson Test",
    ],
  },
  {
    label: "Assumptions & Diagnostics: Homogeneity",
    tests: [
      "Levene's Test",
      "Bartlett's Test",
      "Fligner-Killeen Test",
      "Brown-Forsythe Test",
      "Cochran's C Test",
    ],
  },
  {
    label: "Assumptions & Diagnostics: Linearity & Heteroscedasticity",
    tests: [
      "Rainbow Test (Linearity)",
      "Ramsey RESET Test",
      "Breusch-Pagan Test",
      "White's Test",
    ],
  },
  {
    label: "Assumptions & Diagnostics: Independence & Structural Break",
    tests: [
      "Durbin-Watson Test",
      "Ljung-Box Test",
      "Breusch-Godfrey Test",
      "von Neumann Ratio Test",
      "Chow Test (Structural Break)",
    ],
  },
  {
    label: "Assumptions & Diagnostics: Outliers",
    tests: [
      "Grubbs' Test (Outlier Detection)",
      "Rosner's Test (Multiple Outlier Detection)",
      "IQR Method (Outlier Detection)",
      "Mahalanobis Distance (Multivariate Outliers)",
    ],
  },
  {
    label: "Assumptions & Diagnostics: Multicollinearity",
    tests: [
      "Variance Inflation Factor (Multicollinearity)",
      "Condition Index (Multicollinearity)",
      "Tolerance (Multicollinearity)",
    ],
  },
  {
    label: "Assumptions & Diagnostics: Influence",
    tests: [
      "Cook's Distance (Influential Points)",
      "DFFITS (Influential Points)",
      "Leverage (Influential Points)",
      "DFBETAs (Influential Points)",
    ],
  },
  {
    label: "Assumptions & Diagnostics: Variance & Sphericity",
    tests: [
      "\u03C7\u00B2 Test for a Population Variance",
      "Mardia's Test (Multivariate Normality)",
      "Bartlett's Test of Sphericity",
      "Mauchly's Test of Sphericity",
    ],
  },
  {
    label: "Assumptions & Diagnostics: Time Series",
    tests: [
      "KPSS Test (Stationarity)",
      "Augmented Dickey-Fuller Test (Unit Root)",
      "Pettitt Test (Change Point)",
    ],
  },
  {
    label: "Assumptions & Diagnostics: Transformation",
    tests: ["Data Transformation Explorer"],
  },
];

export const ALL_TESTS: string[] = TEST_GROUPS.flatMap((g) => g.tests);

export function groupFor(testName: string): TestGroup | undefined {
  return TEST_GROUPS.find((g) => g.tests.includes(testName));
}