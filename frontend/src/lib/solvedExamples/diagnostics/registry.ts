import type { InputSpec } from "./types";

export interface TestInfo {
  id: string;
  name: string;
  category: string;
  inputs: InputSpec[];
  description: string;
  default: string;
}

export interface TestGroup {
  label: string;
  disabled?: boolean;
  tests: string[];
}

const xInput: InputSpec = {
  name: "x",
  label: "Sample data (comma-separated numbers)",
  kind: "text",
  help: "e.g. 12.1, 11.9, 12.4, 11.8, 12.2. At least 3 values.",
  default: "12.1, 11.9, 12.4, 11.8, 12.2",
};

const groupX: InputSpec = {
  name: "x",
  label: "Sample data (numbers)",
  kind: "text",
  help: "All observations in one list, grouped by the grouping variable.",
  default: "23, 25, 28, 22, 27, 31, 33, 35, 30, 29, 36, 38",
};

const groupG: InputSpec = {
  name: "g",
  label: "Grouping variable (one label per value)",
  kind: "text",
  help: "e.g. A, A, A, A, A, B, B, B, B, B, C, C, C. At least 2 groups with 2+ values each.",
  default: "A, A, A, A, B, B, B, B, C, C, C, C",
};

const yInput: InputSpec = {
  name: "y",
  label: "Outcome variable y (comma-separated)",
  kind: "text",
  help: "e.g. 4.2, 5.1, 6.0, 7.1, 8.0, 9.2, 10.1, 11.0, 12.3, 13.1, 14.0, 15.2",
  default: "4.2, 5.1, 6.0, 7.1, 8.0, 9.2, 10.1, 11.0, 12.3, 13.1, 14.0, 15.2",
};

const predXInput: InputSpec = {
  name: "x",
  label: "Predictor x (comma-separated)",
  kind: "text",
  help: "e.g. 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12. Must have the same number of values as y.",
  default: "1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12",
};

const seriesInput: InputSpec = {
  name: "x",
  label: "Series (comma-separated, in time order)",
  kind: "text",
  help: "e.g. 4.2, 4.5, 4.1, 4.8, 5.0, 4.6, 5.3, 5.1, 5.6, 5.4, 5.9, 5.7",
  default: "4.2, 4.5, 4.1, 4.8, 5.0, 4.6, 5.3, 5.1, 5.6, 5.4, 5.9, 5.7",
};

const lagsInput: InputSpec = {
  name: "lags",
  label: "Number of lags m",
  kind: "number",
  min: 1,
  max: 5,
  help: "Number of autocorrelation lags to test.",
  default: 2,
};

const breakFracInput: InputSpec = {
  name: "break_frac",
  label: "Break fraction (0.1 \u2013 0.9)",
  kind: "number",
  min: 0.1,
  max: 0.9,
  step: 0.05,
  help: "Fraction of observations in the first segment.",
  default: 0.5,
};

const x1Input: InputSpec = {
  name: "x1",
  label: "Variable 1 (comma-separated)",
  kind: "text",
  help: "e.g. 5.1, 4.9, 5.4, 6.2, 4.8, 5.6, 6.0, 5.3, 5.8, 4.7, 5.5, 6.1",
  default: "5.1, 4.9, 5.4, 6.2, 4.8, 5.6, 6.0, 5.3, 5.8, 4.7, 5.5, 6.1",
};

const x2Input: InputSpec = {
  name: "x2",
  label: "Variable 2 (comma-separated)",
  kind: "text",
  help: "e.g. 10.0, 9.8, 10.8, 12.3, 9.6, 11.1, 12.0, 10.5, 11.6, 9.4, 10.9, 12.1",
  default: "10.0, 9.8, 10.8, 12.3, 9.6, 11.1, 12.0, 10.5, 11.6, 9.4, 10.9, 12.1",
};

const maxOutliersInput: InputSpec = {
  name: "max_outliers",
  label: "Maximum outliers to test",
  kind: "number",
  min: 1,
  max: 10,
  help: "Maximum number of iterations in the generalized ESD procedure.",
  default: 3,
};

const sigma0Input: InputSpec = {
  name: "sigma0",
  label: "Hypothesized SD \u03C3\u2080",
  kind: "number",
  min: 0.0001,
  step: 0.1,
  help: "Population standard deviation under the null hypothesis.",
  default: 1,
};

const x3Input: InputSpec = {
  name: "x3",
  label: "Variable 3 (comma-separated)",
  kind: "text",
  help: "e.g. 9.8, 9.6, 10.4, 11.9, 9.2, 10.9, 11.6, 10.1, 11.2, 9.1, 10.6, 11.8",
  default: "9.8, 9.6, 10.4, 11.9, 9.2, 10.9, 11.6, 10.1, 11.2, 9.1, 10.6, 11.8",
};

const normality: Omit<TestInfo, "category">[] = [
  {
    id: "shapiro_wilk",
    name: "Shapiro-Wilk Test",
    inputs: [xInput],
    description:
      "Most powerful normality test for small-to-moderate samples. Compares observed order statistics with their expected values under normality. Valid for 3 \u2264 n \u2264 5000.",
    default: "12.1, 11.9, 12.4, 11.8, 12.2, 12.3",
  },
  {
    id: "ks_normality",
    name: "Kolmogorov-Smirnov Normality Test",
    inputs: [xInput],
    description:
      "Compares the empirical CDF with the normal CDF (mean and SD estimated from the data, Lilliefors style). Conservative for normality screening.",
    default: "12.1, 11.9, 12.4, 11.8, 12.2, 12.3",
  },
  {
    id: "anderson_darling",
    name: "Anderson-Darling Test",
    inputs: [xInput],
    description:
      "CDF-based test weighting tail deviations more heavily than KS. Powerful against heavy-tailed and skewed alternatives.",
    default: "12.1, 11.9, 12.4, 11.8, 12.2, 12.3",
  },
  {
    id: "jarque_bera",
    name: "Jarque-Bera Test",
    inputs: [xInput],
    description:
      "Moment-based omnibus test combining skewness and excess kurtosis. Asymptotically chi-square with 2 df. Best for n \u2265 30.",
    default: "12.1, 11.9, 12.4, 11.8, 12.2, 12.3, 12.5, 11.7, 12.0, 12.4, 12.1, 12.6",
  },
  {
    id: "dagostino",
    name: "D'Agostino-Pearson Test",
    inputs: [xInput],
    description:
      "Omnibus K\u00B2 test combining transformed skewness and kurtosis z-scores. Powerful for moderate-to-large samples.",
    default: "12.1, 11.9, 12.4, 11.8, 12.2, 12.3, 12.5, 11.7, 12.0, 12.4, 12.1, 12.6",
  },
];

const homogeneity: Omit<TestInfo, "category">[] = [
  {
    id: "levene",
    name: "Levene's Test",
    inputs: [groupX, groupG],
    description:
      "ANOVA on absolute deviations from group means. Robust to non-normality. Requires \u2265 2 groups with \u2265 2 observations each.",
    default: "23, 25, 28, 22, 27, 31, 33, 35, 30, 29, 36, 38",
  },
  {
    id: "bartlett",
    name: "Bartlett's Test",
    inputs: [groupX, groupG],
    description:
      "Compares pooled variance against individual group variances; chi-square distributed. Most powerful under normality, sensitive to non-normality.",
    default: "23, 25, 28, 22, 27, 31, 33, 35, 30, 29, 36, 38",
  },
  {
    id: "fligner_killeen",
    name: "Fligner-Killeen Test",
    inputs: [groupX, groupG],
    description:
      "Nonparametric rank-based homogeneity test using normal scores of absolute deviations from group medians. Robust to non-normality.",
    default: "23, 25, 28, 22, 27, 31, 33, 35, 30, 29, 36, 38",
  },
  {
    id: "brown_forsythe",
    name: "Brown-Forsythe Test",
    inputs: [groupX, groupG],
    description:
      "Robust Levene variant using absolute deviations from group medians instead of means. Better with skewed data and outliers.",
    default: "23, 25, 28, 22, 27, 31, 33, 35, 30, 29, 36, 38",
  },
  {
    id: "cochran_c",
    name: "Cochran's C Test",
    inputs: [groupX, groupG],
    description:
      "Compares the largest group variance against the sum of all variances. Detects a single group with disproportionate variance.",
    default: "23, 25, 28, 22, 27, 31, 33, 35, 30, 29, 36, 38",
  },
];

export const TEST_GROUPS: TestGroup[] = [
  { label: "--- Normality ---", disabled: true, tests: [] },
  {
    label: "Normality",
    tests: normality.map((t) => t.name),
  },
  { label: "--- Homogeneity of Variance ---", disabled: true, tests: [] },
  {
    label: "Homogeneity of Variance",
    tests: homogeneity.map((t) => t.name),
  },
  { label: "--- Linearity & Heteroscedasticity ---", disabled: true, tests: [] },
  {
    label: "Linearity",
    tests: ["Rainbow Test (Linearity)", "Ramsey RESET Test"],
  },
  {
    label: "Heteroscedasticity",
    tests: ["Breusch-Pagan Test", "White's Test"],
  },
  { label: "--- Independence & Structural Break ---", disabled: true, tests: [] },
  {
    label: "Independence",
    tests: [
      "Durbin-Watson Test",
      "Ljung-Box Test",
      "Breusch-Godfrey Test",
      "von Neumann Ratio Test",
    ],
  },
  {
    label: "Structural Break",
    tests: ["Chow Test (Structural Break)"],
  },
  { label: "--- Outliers & Multicollinearity ---", disabled: true, tests: [] },
  {
    label: "Outliers",
    tests: [
      "Grubbs' Test (Outlier Detection)",
      "Rosner's Test (Multiple Outlier Detection)",
      "IQR Method (Outlier Detection)",
      "Mahalanobis Distance (Multivariate Outliers)",
    ],
  },
  {
    label: "Multicollinearity",
    tests: [
      "Variance Inflation Factor (Multicollinearity)",
      "Condition Index (Multicollinearity)",
      "Tolerance (Multicollinearity)",
    ],
  },
  { label: "--- Influence ---", disabled: true, tests: [] },
  {
    label: "Influence",
    tests: [
      "Cook's Distance (Influential Points)",
      "DFFITS (Influential Points)",
      "Leverage (Influential Points)",
      "DFBETAs (Influential Points)",
    ],
  },
  { label: "--- Variance, Multivariate & Sphericity ---", disabled: true, tests: [] },
  {
    label: "Variance",
    tests: ["\u03C7\u00B2 Test for a Population Variance"],
  },
  {
    label: "Multivariate Normality",
    tests: ["Mardia's Test (Multivariate Normality)"],
  },
    {
      label: "Sphericity",
      tests: ["Bartlett's Test of Sphericity", "Mauchly's Test of Sphericity"],
    },
    { label: "--- Time Series ---", disabled: true, tests: [] },
    {
      label: "Time Series",
      tests: [
        "KPSS Test (Stationarity)",
        "Augmented Dickey-Fuller Test (Unit Root)",
        "Pettitt Test (Change Point)",
      ],
    },
    {
      label: "Transformation",
      tests: ["Data Transformation Explorer"],
    },
  ];

export const TEST_INFO: Record<string, TestInfo> = Object.fromEntries(
  [
    ...normality.map((t) => ({ ...t, category: "Normality" })),
    ...homogeneity.map((t) => ({ ...t, category: "Homogeneity of Variance" })),
    {
      id: "rainbow",
      name: "Rainbow Test (Linearity)",
      category: "Linearity",
      inputs: [yInput, predXInput],
      description:
        "Compares the linear fit on the full sample with the fit on the central observations (after trimming n/3 from each end of x). A large F means the linear model fails in the extremes \u2014 evidence of non-linearity.",
      default: "4.2, 5.1, 6.0, 7.1, 8.0, 9.2, 10.1, 11.0, 12.3, 13.1, 14.0, 15.2",
    },
    {
      id: "reset",
      name: "Ramsey RESET Test",
      category: "Linearity",
      inputs: [yInput, predXInput],
      description:
        "Augments the model with \u0177\u00B2 and \u0177\u00B3 and tests their joint significance. Significance suggests omitted non-linear terms (misspecification).",
      default: "4.2, 5.1, 6.0, 7.1, 8.0, 9.2, 10.1, 11.0, 12.3, 13.1, 14.0, 15.2",
    },
    {
      id: "breusch_pagan",
      name: "Breusch-Pagan Test",
      category: "Heteroscedasticity",
      inputs: [yInput, predXInput],
      description:
        "Regresses squared residuals on the predictors; the LM statistic is n \u00B7 R\u00B2 of that auxiliary regression. Uses the Koenker (robust) studentized form, matching the engine.",
      default: "4.2, 5.1, 6.0, 7.1, 8.0, 9.2, 10.1, 11.0, 12.3, 13.1, 14.0, 15.2",
    },
    {
      id: "white",
      name: "White's Test",
      category: "Heteroscedasticity",
      inputs: [yInput, predXInput],
      description:
        "Like Breusch-Pagan but the auxiliary regression also includes squares (and cross-products) of the predictors, making it sensitive to heteroscedasticity and to model misspecification.",
      default: "4.2, 5.1, 6.0, 7.1, 8.0, 9.2, 10.1, 11.0, 12.3, 13.1, 14.0, 15.2",
    },
    {
      id: "durbin_watson",
      name: "Durbin-Watson Test",
      category: "Independence",
      inputs: [yInput, predXInput],
      description:
        "Tests first-order autocorrelation in regression residuals. d \u2248 2 means no autocorrelation; values below 1.5 suggest positive, above 2.5 negative autocorrelation.",
      default: "4.2, 5.1, 6.0, 7.1, 8.0, 9.2, 10.1, 11.0, 12.3, 13.1, 14.0, 15.2",
    },
    {
      id: "ljung_box",
      name: "Ljung-Box Test",
      category: "Independence",
      inputs: [seriesInput, lagsInput],
      description:
        "Portmanteau test of autocorrelation in a time series: combines the squared sample autocorrelations up to lag m into a chi-square statistic.",
      default: "4.2, 4.5, 4.1, 4.8, 5.0, 4.6, 5.3, 5.1, 5.6, 5.4, 5.9, 5.7",
    },
    {
      id: "breusch_godfrey",
      name: "Breusch-Godfrey Test",
      category: "Independence",
      inputs: [yInput, predXInput, lagsInput],
      description:
        "Serial-correlation LM test for regression residuals: regresses residuals on the predictors and lagged residuals, then forms LM = n \u00B7 R\u00B2 and an F variant.",
      default: "4.2, 5.1, 6.0, 7.1, 8.0, 9.2, 10.1, 11.0, 12.3, 13.1, 14.0, 15.2",
    },
    {
      id: "von_neumann",
      name: "von Neumann Ratio Test",
      category: "Independence",
      inputs: [seriesInput],
      description:
        "Ratio of successive squared differences to the sum of squared deviations. V \u2248 2 for a random sequence; the standardized z uses the exact mean and variance.",
      default: "4.2, 4.5, 4.1, 4.8, 5.0, 4.6, 5.3, 5.1, 5.6, 5.4, 5.9, 5.7",
    },
    {
      id: "chow",
      name: "Chow Test (Structural Break)",
      category: "Structural Break",
      inputs: [yInput, predXInput, breakFracInput],
      description:
        "Tests whether the regression relationship is the same in two segments of the data (split at the break fraction). An F test compares the pooled fit with the two segment fits.",
      default: "4.2, 5.1, 6.0, 7.1, 8.0, 9.2, 10.1, 11.0, 12.3, 13.1, 14.0, 15.2",
    },
    {
      id: "grubbs",
      name: "Grubbs' Test (Outlier Detection)",
      category: "Outliers",
      inputs: [seriesInput],
      description:
        "Detects a single outlier: G is the largest standardized deviation from the mean, compared with a critical value derived from the t distribution.",
      default: "4.2, 4.5, 4.1, 4.8, 5.0, 4.6, 5.3, 5.1, 5.6, 5.4, 12.0, 5.7",
    },
    {
      id: "rosner",
      name: "Rosner's Test (Multiple Outlier Detection)",
      category: "Outliers",
      inputs: [seriesInput, maxOutliersInput],
      description:
        "Generalized ESD: repeatedly standardizes the most extreme remaining value and compares it with a critical value that accounts for the iterative testing. Detects up to the requested number of outliers.",
      default: "4.2, 4.5, 4.1, 4.8, 5.0, 4.6, 5.3, 5.1, 5.6, 5.4, 12.0, 5.7",
    },
    {
      id: "iqr_outliers",
      name: "IQR Method (Outlier Detection)",
      category: "Outliers",
      inputs: [seriesInput],
      description:
        "Tukey's fences: values outside Q1 \u2212 1.5\u00D7IQR or Q3 + 1.5\u00D7IQR are mild outliers; outside 3\u00D7IQR they are extreme.",
      default: "4.2, 4.5, 4.1, 4.8, 5.0, 4.6, 5.3, 5.1, 5.6, 5.4, 12.0, 5.7",
    },
    {
      id: "mahalanobis",
      name: "Mahalanobis Distance (Multivariate Outliers)",
      category: "Outliers",
      inputs: [x1Input, x2Input],
      description:
        "Multivariate outlier detection using the squared Mahalanobis distance D\u00B2 \u223C \u03C7\u00B2_p, with a Bonferroni-adjusted threshold \u03B1/n. Two variables in the step-by-step form.",
      default: "5.1, 4.9, 5.4, 6.2, 4.8, 5.6, 6.0, 5.3, 5.8, 4.7, 5.5, 6.1",
    },
    {
      id: "vif",
      name: "Variance Inflation Factor (Multicollinearity)",
      category: "Multicollinearity",
      inputs: [x1Input, x2Input],
      description:
        "VIF = 1/(1 \u2212 R\u00B2) from regressing each predictor on the others. VIF > 5 moderate, VIF > 10 severe. Two predictors in the step-by-step form.",
      default: "5.1, 4.9, 5.4, 6.2, 4.8, 5.6, 6.0, 5.3, 5.8, 4.7, 5.5, 6.1",
    },
    {
      id: "condition_index",
      name: "Condition Index (Multicollinearity)",
      category: "Multicollinearity",
      inputs: [x1Input, x2Input],
      description:
        "Singular-value decomposition of the design matrix [1, x1, x2]; condition indices are s_max/s_i. Condition number > 30 moderate, > 100 severe.",
      default: "5.1, 4.9, 5.4, 6.2, 4.8, 5.6, 6.0, 5.3, 5.8, 4.7, 5.5, 6.1",
    },
    {
      id: "tolerance",
      name: "Tolerance (Multicollinearity)",
      category: "Multicollinearity",
      inputs: [x1Input, x2Input],
      description:
        "Tolerance = 1/VIF. Tolerance < 0.2 (i.e. VIF > 5) indicates potential multicollinearity.",
      default: "5.1, 4.9, 5.4, 6.2, 4.8, 5.6, 6.0, 5.3, 5.8, 4.7, 5.5, 6.1",
    },
    {
      id: "cooks_distance",
      name: "Cook's Distance (Influential Points)",
      category: "Influence",
      inputs: [yInput, predXInput],
      description:
        "Combines leverage and standardized residuals to measure the overall influence of each observation on the fitted regression. Threshold 4/n.",
      default: "4.2, 5.1, 6.0, 7.1, 8.0, 9.2, 10.1, 11.0, 12.3, 13.1, 14.0, 15.2",
    },
    {
      id: "dffits",
      name: "DFFITS (Influential Points)",
      category: "Influence",
      inputs: [yInput, predXInput],
      description:
        "Standardized change in the fitted value when an observation is deleted, using the externally studentized residual. Threshold 2\u221A(k/n).",
      default: "4.2, 5.1, 6.0, 7.1, 8.0, 9.2, 10.1, 11.0, 12.3, 13.1, 14.0, 15.2",
    },
    {
      id: "leverage",
      name: "Leverage (Influential Points)",
      category: "Influence",
      inputs: [yInput, predXInput],
      description:
        "Hat-matrix diagonal h_i — how far each x is from the center of the predictors. High leverage: h > 2k/n.",
      default: "4.2, 5.1, 6.0, 7.1, 8.0, 9.2, 10.1, 11.0, 12.3, 13.1, 14.0, 15.2",
    },
    {
      id: "dfbetas",
      name: "DFBETAs (Influential Points)",
      category: "Influence",
      inputs: [yInput, predXInput],
      description:
        "Standardized change in each coefficient when an observation is deleted. Threshold 2/\u221An; refits the model once per observation.",
      default: "4.2, 5.1, 6.0, 7.1, 8.0, 9.2, 10.1, 11.0, 12.3, 13.1, 14.0, 15.2",
    },
    {
      id: "chi2_variance",
      name: "\u03C7\u00B2 Test for a Population Variance",
      category: "Variance",
      inputs: [seriesInput, sigma0Input],
      description:
        "Tests whether a population variance equals \u03C3\u2080\u00B2: \u03C7\u00B2 = (n\u22121)s\u00B2/\u03C3\u2080\u00B2 with n\u22121 df, plus a two-sided p-value and a confidence interval for \u03C3\u00B2.",
      default: "4.2, 4.5, 4.1, 4.8, 5.0, 4.6, 5.3, 5.1, 5.6, 5.4, 5.9, 5.7",
    },
    {
      id: "mardia",
      name: "Mardia's Test (Multivariate Normality)",
      category: "Multivariate Normality",
      inputs: [x1Input, x2Input],
      description:
        "Multivariate skewness (b1,p \u2192 \u03C7\u00B2) and kurtosis (b2,p \u2192 z) measures based on the Mahalanobis g matrix. Two variables in the step-by-step form.",
      default: "5.1, 4.9, 5.4, 6.2, 4.8, 5.6, 6.0, 5.3, 5.8, 4.7, 5.5, 6.1, 5.2, 4.9, 5.5, 6.0, 4.9, 5.7, 6.1, 5.4",
    },
    {
      id: "bartlett_sphericity",
      name: "Bartlett's Test of Sphericity",
      category: "Sphericity",
      inputs: [x1Input, x2Input],
      description:
        "Tests whether the correlation matrix is the identity: \u03C7\u00B2 = \u2212(n\u22121\u2212(2p+5)/6)\u00B7ln|R|. Significance means the variables are correlated (factor analysis is appropriate).",
      default: "5.1, 4.9, 5.4, 6.2, 4.8, 5.6, 6.0, 5.3, 5.8, 4.7, 5.5, 6.1",
    },
    {
      id: "mauchly",
      name: "Mauchly's Test of Sphericity",
      category: "Sphericity",
      inputs: [x1Input, x2Input, x3Input],
      description:
        "Repeated-measures sphericity: W = |S|/(trace(S)/p)^p on subject-centered data, with the Greenhouse-Geisser \u03B5 correction. Three repeated measures in the step-by-step form.",
      default: "5.1, 4.9, 5.4, 6.2, 4.8, 5.6, 6.0, 5.3, 5.8, 4.7, 5.5, 6.1",
    },
    {
      id: "kpss",
      name: "KPSS Test (Stationarity)",
      category: "Time Series",
      inputs: [seriesInput],
      description:
        "Kwiatkowski\u2013Phillips\u2013Schmidt\u2013Shin test: H\u2080 = series is stationary. Computes the KPSS statistic via Newey\u2013West HAC variance and compares to the asymptotic distribution (Kwiatkowski et al. 1992).",
      default: "4.2, 5.1, 6.0, 7.1, 8.0, 9.2, 10.1, 11.0, 12.3, 13.1, 14.0, 15.2",
    },
    {
      id: "adf",
      name: "Augmented Dickey-Fuller Test (Unit Root)",
      category: "Time Series",
      inputs: [seriesInput],
      description:
        "H\u2080: unit root present (non-stationary). Regresses \u0394y\u2099 on y\u2099\u208B\u2081 and lagged \u0394y; selects lag by AIC. The ADF t-statistic on the level term follows the Dickey\u2013Fuller distribution.",
      default: "4.2, 5.1, 6.0, 7.1, 8.0, 9.2, 10.1, 11.0, 12.3, 13.1, 14.0, 15.2",
    },
    {
      id: "pettitt",
      name: "Pettitt Test (Change Point)",
      category: "Time Series",
      inputs: [seriesInput],
      description:
        "Non-parametric change-point test. Computes cumulative rank statistic U\u2099 and K = max|U\u2099|; the position of K estimates the change point. p-value from the asymptotic approximation 2exp(\u22126K\u00B2/(n\u00B3+n\u00B2)).",
      default: "4.2, 5.1, 6.0, 7.1, 8.0, 9.2, 10.1, 11.0, 12.3, 13.1, 14.0, 15.2",
    },
    {
      id: "transformation",
      name: "Data Transformation Explorer",
      category: "Transformation",
      inputs: [seriesInput],
      description:
        "Finds the optimal Box-Cox (\u03BB) or Yeo-Johnson (\u03BB) transform via log-likelihood maximization (Brent). Reports skewness and Shapiro\u2013Wilk before/after.",
      default: "4.2, 5.1, 6.0, 7.1, 8.0, 9.2, 10.1, 11.0, 12.3, 13.1, 14.0, 15.2",
    },
  ].map((t) => [t.name, t])
);

export const ALL_TESTS: string[] = TEST_GROUPS.flatMap((g) => g.tests);
