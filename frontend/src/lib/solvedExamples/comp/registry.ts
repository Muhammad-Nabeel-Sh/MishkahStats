// Registry for the frontend-only step-by-step fallback.
//
// Every numeric Analyze test now returns engine-authored `steps` (see
// UNIFY_PLAN.md §9), which `StepByStepPanel` renders directly. The only tests
// whose derivation is still computed in the browser are the assumptions
// diagnostics, which reuse the modular `solvedExamples/diagnostics` module; this
// table maps their engine ids to that module plus the input-builder spec.
import { TEST_COMPUTE as DIAG_COMPUTE } from "../diagnostics";
import type { DiagSpec, StepsTestDef } from "./inputs/modes";

export { buildStepsInputs } from "./inputs/modes";
export type { StepsInputMode, DiagSpec, StepsTestDef, WindowData } from "./inputs/modes";

function diag(name: string, spec: Omit<DiagSpec, "name">): StepsTestDef {
  return {
    mode: "diag",
    ...spec,
    compute: (i) => DIAG_COMPUTE[name](i),
  };
}

/** Keyed by the engine test id, which is stable across display-name changes. */
export const STEPS_TESTS: Record<string, StepsTestDef> = {
  // ── Diagnostics: Normality ──────────────────────────────────────────
  shapiro_wilk: diag("Shapiro-Wilk Test", { cols: { x: "dv" } }),
  ks_normality: diag("Kolmogorov-Smirnov Normality Test", { cols: { x: "dv" } }),
  anderson_darling: diag("Anderson-Darling Test", { cols: { x: "dv" } }),
  jarque_bera: diag("Jarque-Bera Test", { cols: { x: "dv" } }),
  dagostino: diag("D'Agostino-Pearson Test", { cols: { x: "dv" } }),

  // ── Diagnostics: Homogeneity of variance ────────────────────────────
  levene_test: diag("Levene's Test", { cols: { x: "dv", g: "group" } }),
  bartlett_test: diag("Bartlett's Test", { cols: { x: "dv", g: "group" } }),
  fligner_killeen: diag("Fligner-Killeen Test", { cols: { x: "dv", g: "group" } }),
  brown_forsythe: diag("Brown-Forsythe Test", { cols: { x: "dv", g: "group" } }),
  cochran_c: diag("Cochran's C Test", { cols: { x: "dv", g: "group" } }),

  // ── Diagnostics: Regression residuals ───────────────────────────────
  rainbow_test: diag("Rainbow Test (Linearity)", { cols: { y: "dv", x: "predictor" } }),
  durbin_watson: diag("Durbin-Watson Test", { cols: { y: "dv", x: "predictor" } }),
  chow_test: diag("Chow Test (Structural Break)", {
    cols: { y: "dv", x: "predictor" },
    opts: { break_frac: "break_frac" },
  }),

  // ── Diagnostics: Outliers ───────────────────────────────────────────
  grubbs: diag("Grubbs' Test (Outlier Detection)", { cols: { x: "dv" } }),
  rosner: diag("Rosner's Test (Multiple Outlier Detection)", {
    cols: { x: "dv" },
    opts: { max_outliers: "max_outliers" },
  }),
  iqr_outliers: diag("IQR Method (Outlier Detection)", { cols: { x: "dv" } }),

  // ── Diagnostics: Multicollinearity (exactly two predictors) ─────────
  vif: diag("Variance Inflation Factor (Multicollinearity)", {
    pairs: { from: "predictors", keys: ["x1", "x2"] },
  }),
  condition_index: diag("Condition Index (Multicollinearity)", {
    pairs: { from: "predictors", keys: ["x1", "x2"] },
  }),
  tolerance: diag("Tolerance (Multicollinearity)", {
    pairs: { from: "predictors", keys: ["x1", "x2"] },
  }),

  // ── Diagnostics: Variance & sphericity (exactly two variables) ──────
  mahalanobis: diag("Mahalanobis Distance (Multivariate Outliers)", {
    pairs: { from: "variables", keys: ["x1", "x2"] },
  }),
  mardia: diag("Mardia's Test (Multivariate Normality)", {
    pairs: { from: "variables", keys: ["x1", "x2"] },
  }),
  bartlett_sphericity: diag("Bartlett's Test of Sphericity", {
    pairs: { from: "variables", keys: ["x1", "x2"] },
  }),
  chi2_variance: diag("χ² Test for a Population Variance", {
    cols: { x: "dv" },
    opts: { sigma0: "sigma0" },
  }),

  // ── Diagnostics: Time series / randomness ───────────────────────────
  ljung_box: diag("Ljung-Box Test", { cols: { x: "dv" }, opts: { lags: "lags" } }),
  von_neumann: diag("von Neumann Ratio Test", { cols: { x: "dv" } }),
  kpss: diag("KPSS Test (Stationarity)", { cols: { x: "dv" } }),
  adf: diag("Augmented Dickey-Fuller Test (Unit Root)", { cols: { x: "dv" } }),
  pettitt: diag("Pettitt Test (Change Point)", { cols: { x: "dv" } }),
  transformation_explorer: diag("Data Transformation Explorer", { cols: { x: "dv" } }),
};

export function stepsTestFor(testId: string): StepsTestDef | undefined {
  return STEPS_TESTS[testId];
}
