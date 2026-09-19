// Registry that maps Analyze (engine) test ids to the step-by-step solvers and
// to the way their inputs are derived from selected dataset columns.
import {
  computeTtest,
  computeZtest,
  computeStudentsT,
  computeWelchT,
  computePairedT,
  computeMannWhitney,
  computeOneWayAnova,
  computeKruskalWallis,
} from "./solvers";
import {
  computeOneSampleWilcoxon,
  computeYuen,
  computeFTest,
  computeBrunnerMunzel,
  computeTwoSampleKS,
  computeTOST,
  computeWelchAnova,
  computeMoodMedian,
  computeJonckheereTerpstra,
  computePearsonCorr,
  computeSpearmanCorr,
  computeKendallTau,
  computePointBiserial,
} from "./solvers2";
import { computeMannKendall, computeSLR } from "./solvers3";
import {
  computeProportionExact,
  computeGOFUniform,
  computeGTest,
  computePoissonGOF,
} from "./solvers7";
import {
  computeWeightedKappaQ,
  computeSensSpecC,
  computeROCC,
  computeLogRankC,
  computeKMC,
  computeANCOVAC,
} from "./solvers8";
import {
  computeLRC,
  computeKrippendorff,
  computeFleissK,
  computeTwoWayAnovaC,
} from "./solvers9";
import {
  computeIntraRater,
  computeSemMdc,
  computePredictionIntervalC,
  computeNonInferiorityC,
} from "./solvers10";
import { computeCox, computeHotellingC, computePCAC } from "./solvers11";
import { computeMANOVAC } from "./solvers12";
import { computeSignTestOneSample, computeChiSquare2x2C, computeStuartMaxwellC } from "./solvers15";
import {
  computeTabFrequency,
  computeTabRelativeFrequency,
  computeTabCumulativeFrequency,
  computeTabProportion,
  computeTabDistributionSummary,
  computeTabCrosstab2x2,
  computeTabCrosstabRxc,
  computeTabOddsRatio,
  computeTabEffectSizes,
  computeTabOutliers,
  computeTabRegressionCoefficients,
  computeTabPivot,
  computeTabMultipleTesting,
  computeTabAnova,
} from "./steps/tabulation";
import {
  computeTwoPropC,
  computePermutationC,
  computeCMHC,
  computePermMANOVAC,
  computeClusterC,
} from "./solvers16";
import {
  computeChiIndepC,
  computeFisherC,
  computeBarnardC,
  computeBoschlooC,
  computeKappaC,
  computeAC1C,
  computeICC,
} from "./solvers6";
import {
  computeMLR,
  computeLogistic,
  computePoisson,
  computeNegBinomial,
  computeOLogistic,
  computeMLogistic,
  computeBlandAltman,
} from "./solvers5";
import {
  computeSignTestPaired,
  computeWilcoxonPairedSR,
  computeFriedman,
  computeRMAnova,
  computePageTest,
  computeRuns,
  computeMcNemar,
  computeCochranQ,
} from "./solvers4";
import { TEST_COMPUTE as DIAG_COMPUTE } from "../diagnostics";
import type { ProduceResult } from "./types";

export type StepsInputMode =
  | "univ"
  | "two-group"
  | "multi-group"
  | "paired"
  | "correlation"
  | "biserial"
  | "wide-groups"
  | "matrix"
  | "matrix-labels"
  | "matrix-group"
  | "y-predictors"
  | "per-column"
  | "per-column-labels"
  | "mapped"
  | "diag";

export interface DiagSpec {
  /** Key into the modular diagnostics `TEST_COMPUTE` table. */
  name: string;
  /** diag input key -> engine param holding a single column name. */
  cols?: Record<string, string>;
  /** Take exactly two columns from an engine multi-select param. */
  pairs?: { from: string; keys: [string, string] };
  /** diag input key -> engine param holding a scalar option. */
  opts?: Record<string, string>;
}

export interface StepsTestDef {
  mode: StepsInputMode;
  compute: (inputs: Record<string, string>) => ProduceResult;
  /** Params key holding the dependent-variable column (default "dv"). */
  dvRole?: string;
  /** Params key holding the grouping column (default "group"). */
  groupRole?: string;
  /** Params key holding the second column for paired tests (default "dv2"). */
  dv2Role?: string;
  /** Params key for the X column of a correlation (default "x_col"). */
  xRole?: string;
  /** Params key for the Y column of a correlation (default "y_col"). */
  yRole?: string;
  /** Generic map: solver input key -> engine param holding one column. */
  cols?: Record<string, string>;
  /** Take exactly two columns from an engine multi-select param. */
  pairs?: { from: string; keys: [string, string] };
  /** Scalar passthrough: solver input key -> engine param. */
  opts?: Record<string, string>;
  /** Categorical map: solver input key -> engine param holding a label column. */
  labelCols?: Record<string, string>;
}

function diag(name: string, spec: Omit<DiagSpec, "name">): StepsTestDef {
  return {
    mode: "diag",
    ...spec,
    compute: (i) => DIAG_COMPUTE[name](i),
  };
}

/** Keyed by the engine test id, which is stable across display-name changes. */
export const STEPS_TESTS: Record<string, StepsTestDef> = {
  // ── univariate (one column) ─────────────────────────────────────────
  one_sample_ttest: { mode: "univ", compute: computeTtest },
  one_sample_z_test: { mode: "univ", compute: computeZtest },
  one_sample_wilcoxon: { mode: "univ", compute: computeOneSampleWilcoxon },
  mann_kendall: { mode: "univ", compute: computeMannKendall },
  runs_test: { mode: "univ", compute: computeRuns },

  // ── two independent groups ──────────────────────────────────────────
  independent_ttest: { mode: "two-group", compute: computeStudentsT },
  welch_ttest: { mode: "two-group", compute: computeWelchT },
  mann_whitney: { mode: "two-group", compute: computeMannWhitney },
  yuen_ttest: { mode: "two-group", compute: computeYuen },
  f_test_variances: { mode: "two-group", compute: computeFTest },
  brunner_munzel: { mode: "two-group", compute: computeBrunnerMunzel },
  two_sample_ks: { mode: "two-group", compute: computeTwoSampleKS },
  tost_equivalence: { mode: "two-group", compute: computeTOST },

  // ── paired (two selected columns, row-wise) ─────────────────────────
  paired_ttest: { mode: "paired", compute: computePairedT, dvRole: "dv1", dv2Role: "dv2" },
  sign_test_paired: { mode: "paired", compute: computeSignTestPaired, dvRole: "dv1", dv2Role: "dv2" },
  wilcoxon_paired: { mode: "paired", compute: computeWilcoxonPairedSR, dvRole: "dv1", dv2Role: "dv2" },
  mcnemar_test: { mode: "paired", compute: computeMcNemar, dvRole: "col1", dv2Role: "col2" },

  // ── repeated-measures (multiple selected columns, row-aligned) ──────
  friedman: { mode: "wide-groups", compute: computeFriedman },
  repeated_measures_anova: { mode: "wide-groups", compute: computeRMAnova },
  page_test: { mode: "wide-groups", compute: computePageTest },

  // ── matrix (one row per subject, selected binary columns) ────────────
  cochrans_q: { mode: "matrix", compute: computeCochranQ },

  // ── multi-group (dv split by every grouping level) ──────────────────
  one_way_anova: { mode: "multi-group", compute: computeOneWayAnova },
  kruskal_wallis: { mode: "multi-group", compute: computeKruskalWallis },
  welch_anova: { mode: "multi-group", compute: computeWelchAnova },
  moods_median: { mode: "multi-group", compute: computeMoodMedian },
  jonckheere_terpstra: { mode: "multi-group", compute: computeJonckheereTerpstra },

  // ── correlation / regression (two selected columns) ─────────────────
  pearson_correlation: { mode: "correlation", compute: computePearsonCorr },
  spearman_correlation: { mode: "correlation", compute: computeSpearmanCorr },
  kendall_tau_b: { mode: "correlation", compute: computeKendallTau },
  simple_linear_regression: {
    mode: "correlation",
    compute: computeSLR,
    xRole: "predictor",
    yRole: "dv",
  },

  // ── point-biserial ──────────────────────────────────────────────────
  point_biserial: { mode: "biserial", compute: computePointBiserial },

  // ── regression (mapped columns) ─────────────────────────────────────
  logistic_regression: { mode: "mapped", cols: { y: "dv", x: "predictor" }, compute: computeLogistic },
  poisson_regression: { mode: "mapped", cols: { y: "dv", x: "predictor" }, compute: computePoisson },
  negative_binomial_regression: { mode: "mapped", cols: { y: "dv", x: "predictor" }, compute: computeNegBinomial },
  ordinal_logistic: { mode: "mapped", cols: { y: "dv", x: "predictor" }, compute: computeOLogistic },
  multinomial_logistic: { mode: "mapped", cols: { y: "dv", x: "predictor" }, compute: computeMLogistic },
  multiple_linear_regression: {
    mode: "mapped",
    cols: { y: "dv" },
    pairs: { from: "predictors", keys: ["x1", "x2"] },
    compute: computeMLR,
  },

  // ── agreement (mapped columns) ──────────────────────────────────────
  bland_altman: { mode: "mapped", cols: { x1: "col1", x2: "col2" }, compute: computeBlandAltman },

  // ── categorical & agreement (label columns / matrix) ────────────────
  chi_square_independence: { mode: "mapped", labelCols: { r1: "col1", r2: "col2" }, compute: computeChiIndepC },
  fisher_exact_test: { mode: "mapped", labelCols: { r1: "col1", r2: "col2" }, compute: computeFisherC },
  barnard_exact_test: { mode: "mapped", labelCols: { r1: "col1", r2: "col2" }, compute: computeBarnardC },
  boschloo_exact_test: { mode: "mapped", labelCols: { r1: "col1", r2: "col2" }, compute: computeBoschlooC },
  cohens_kappa: { mode: "mapped", labelCols: { r1: "col1", r2: "col2" }, compute: computeKappaC },
  gwets_ac1: { mode: "mapped", labelCols: { r1: "col1", r2: "col2" }, compute: computeAC1C },
  icc: { mode: "matrix", compute: computeICC },

  // ── proportions & goodness-of-fit (label / count columns) ───────────
  one_sample_proportion: { mode: "mapped", labelCols: { x: "dv" }, opts: { success: "success", p0: "p0" }, compute: computeProportionExact },
  binomial_test: { mode: "mapped", labelCols: { x: "dv" }, opts: { success: "success", p0: "p0" }, compute: computeProportionExact },
  chi_square_gof: { mode: "mapped", labelCols: { x: "dv" }, compute: computeGOFUniform },
  multinomial_test: { mode: "mapped", labelCols: { x: "dv" }, compute: computeGOFUniform },
  g_test_gof: { mode: "mapped", labelCols: { x: "dv" }, compute: computeGTest },
  poisson_gof: { mode: "mapped", cols: { x: "dv" }, compute: computePoissonGOF },

  // ── agreement / accuracy / survival / ANCOVA ────────────────────────
  weighted_kappa: { mode: "mapped", labelCols: { r1: "col1", r2: "col2" }, compute: computeWeightedKappaQ },
  sensitivity_specificity: { mode: "mapped", labelCols: { r1: "col1", r2: "col2" }, compute: computeSensSpecC },
  roc_curve: { mode: "mapped", labelCols: { y: "dv", score: "score" }, compute: computeROCC },
  log_rank: { mode: "mapped", labelCols: { time: "time_col", event: "event_col", group: "group" }, opts: { group1: "group1", group2: "group2" }, compute: computeLogRankC },
  kaplan_meier: { mode: "mapped", labelCols: { time: "time_col", event: "event_col", group: "group" }, opts: { group1: "group1", group2: "group2" }, compute: computeKMC },
  ancova: { mode: "mapped", labelCols: { group: "group", y: "dv", cov: "covariate" }, compute: computeANCOVAC },

  // ── additional agreement / accuracy / two-way ───────────────────────
  likelihood_ratio: { mode: "mapped", labelCols: { r1: "col1", r2: "col2" }, compute: computeLRC },
  krippendorff_alpha: { mode: "matrix-labels", opts: { level: "level" }, compute: computeKrippendorff },
  fleiss_kappa: { mode: "matrix-labels", compute: computeFleissK },
  two_way_anova: { mode: "mapped", labelCols: { y: "dv", a: "factor_a", b: "factor_b" }, compute: computeTwoWayAnovaC },

  // ── reliability / prediction / equivalence ──────────────────────────
  intra_rater_reliability: { mode: "mapped", cols: { x1: "col1", x2: "col2" }, compute: computeIntraRater },
  sem_mdc: { mode: "matrix", compute: computeSemMdc },
  prediction_interval: { mode: "mapped", cols: { y: "dv", x: "x_col" }, compute: computePredictionIntervalC },
  non_inferiority: { mode: "mapped", labelCols: { y: "dv", group: "group" }, opts: { margin: "margin", group1: "group1", group2: "group2" }, compute: computeNonInferiorityC },

  // ── survival / multivariate / dimension reduction ───────────────────
  cox_regression: { mode: "mapped", cols: { time: "time_col", event: "event_col", x: "predictor" }, compute: computeCox },
  hotelling_t2: { mode: "matrix-group", opts: { group1: "group1", group2: "group2" }, compute: computeHotellingC },
  pca: { mode: "matrix", compute: computePCAC },
  manova: { mode: "matrix-group", compute: computeMANOVAC },

  // ── tabulation ──────────────────────────────────────────────────────
  tab_frequency: { mode: "per-column", opts: { nbins: "nbins" }, compute: computeTabFrequency },
  tab_relative_frequency: { mode: "per-column", opts: { nbins: "nbins" }, compute: computeTabRelativeFrequency },
  tab_cumulative_frequency: { mode: "per-column", opts: { nbins: "nbins" }, compute: computeTabCumulativeFrequency },
  tab_proportion: { mode: "per-column-labels", compute: computeTabProportion },
  tab_distribution_summary: { mode: "per-column", opts: { nbins: "nbins" }, compute: computeTabDistributionSummary },
  tab_crosstab_2x2: { mode: "mapped", labelCols: { r1: "row", r2: "column" }, compute: computeTabCrosstab2x2 },
  tab_crosstab_rxc: { mode: "mapped", labelCols: { r1: "row", r2: "column" }, compute: computeTabCrosstabRxc },
  tab_odds_ratio: { mode: "mapped", labelCols: { r1: "exposure", r2: "outcome" }, compute: computeTabOddsRatio },
  tab_effect_sizes: { mode: "matrix-group", compute: computeTabEffectSizes },
  tab_outliers: { mode: "per-column", opts: { method: "method", threshold: "threshold" }, compute: computeTabOutliers },
  tab_regression_coefficients: { mode: "y-predictors", opts: { include_intercept: "include_intercept" }, compute: computeTabRegressionCoefficients },
  tab_pivot: { mode: "mapped", labelCols: { r1: "row", r2: "column", v: "values" }, opts: { aggfunc: "aggfunc" }, compute: computeTabPivot },
  tab_multiple_testing: { mode: "matrix-group", opts: { corrections: "corrections" }, compute: computeTabMultipleTesting },
  tab_anova: { mode: "mapped", labelCols: { y: "dependent", group: "factor" }, compute: computeTabAnova },

  // ── remaining categorical ───────────────────────────────────────────
  sign_test_one_sample: { mode: "univ", compute: computeSignTestOneSample },
  chi_square_2x2: { mode: "mapped", labelCols: { r1: "col1", r2: "col2" }, compute: computeChiSquare2x2C },
  stuart_maxwell: { mode: "mapped", labelCols: { r1: "col1", r2: "col2" }, compute: computeStuartMaxwellC },

  // ── monolith-only solvers preserved from SolvedExamplesPage ─────────
  two_sample_proportion: { mode: "mapped", labelCols: { x: "dv", g: "group" }, opts: { success: "success", group1: "group1", group2: "group2" }, compute: computeTwoPropC },
  cmh_test: { mode: "mapped", labelCols: { o: "outcome", e: "exposure", s: "strata" }, compute: computeCMHC },
  permutation_test: { mode: "two-group", compute: computePermutationC },
  permutation_manova: { mode: "matrix-group", compute: computePermMANOVAC },
  cluster_analysis: { mode: "matrix", opts: { k: "k" }, compute: computeClusterC },

  // ── Diagnostics: Normality (reuse the modular diagnostics module) ────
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

export interface WindowData {
  columns: string[];
  rows: (string | number | boolean | null)[][];
}

function numeric(v: unknown): number | null {
  if (v == null || v === "") return null;
  const n = Number(v);
  return Number.isFinite(n) ? n : null;
}

function levelKey(v: unknown): string | null {
  if (v == null) return null;
  const s = String(v);
  return s.trim() === "" ? null : s;
}

function sortedLevels(map: Map<string, number[]>): string[] {
  return [...map.keys()].sort((a, b) =>
    a.localeCompare(b, undefined, { numeric: true, sensitivity: "base" }),
  );
}

/**
 * Turns the Analyze dialog's selected columns into the flat CSV inputs the
 * step-by-step solvers consume.  Rows with a missing/non-numeric DV are dropped;
 * two-/multi-group modes additionally drop rows without a grouping value.
 */
export function buildStepsInputs(
  def: StepsTestDef,
  data: WindowData,
  params: Record<string, unknown>,
): Record<string, string> {
  const colIndex = (name: unknown): number =>
    typeof name === "string" && name ? data.columns.indexOf(name) : -1;

  // ── Categorical mapped inputs (raw labels, listwise deletion) ───────
  if (def.labelCols) {
    const refs = Object.entries(def.labelCols).map(([key, param]) => {
      const idx = colIndex(params[param]);
      if (idx < 0) throw new Error(`Select the “${param}” variable first.`);
      return { key, idx };
    });
    const buffers: string[][] = refs.map(() => []);
    for (const row of data.rows) {
      const vals = refs.map((r) => row[r.idx]);
      if (vals.some((v) => v == null || String(v).trim() === "")) continue;
      vals.forEach((v, k) => buffers[k].push(String(v)));
    }
    const rec: Record<string, string> = {};
    refs.forEach((r, k) => (rec[r.key] = buffers[k].join(", ")));
    for (const [key, param] of Object.entries(def.opts ?? {})) {
      const v = params[param];
      if (v != null && v !== "") rec[key] = String(v);
    }
    return rec;
  }

  // ── Rater matrix with raw labels (Fleiss, Krippendorff) ─────────────
  if (def.mode === "matrix-labels") {
    const arr = params.variables;
    const names = Array.isArray(arr) ? arr.map(String) : [];
    if (names.length < 2) throw new Error("Select at least 2 variables.");
    const idxs = names.map((n) => colIndex(n));
    if (idxs.some((i) => i < 0)) throw new Error("Selected variables were not found.");
    const rowStrings: string[] = [];
    for (const row of data.rows) {
      const vals = idxs.map((i) => row[i]);
      if (vals.some((v) => v == null || String(v).trim() === "")) continue;
      rowStrings.push(vals.map(String).join(","));
    }
    const out: Record<string, string> = { rows: rowStrings.join("; ") };
    for (const [key, param] of Object.entries(def.opts ?? {})) {
      const v = params[param];
      if (v != null && v !== "") out[key] = String(v);
    }
    return out;
  }

  const dvRole = def.dvRole ?? "dv";
  const groupRole = def.groupRole ?? "group";
  const out: Record<string, string> = {};

  // ── Multivariate matrix + grouping column (Hotelling's T²) ──────────
  if (def.mode === "matrix-group") {
    const arr = params.variables;
    const names = Array.isArray(arr) ? arr.map(String) : [];
    if (names.length < 1) throw new Error("Select at least 1 variable.");
    const gIdx = colIndex(params.group);
    if (gIdx < 0) throw new Error("Select the grouping variable first.");
    const idxs = names.map((n) => colIndex(n));
    if (idxs.some((i) => i < 0)) throw new Error("Selected variables were not found.");
    const rowStrings: string[] = [];
    const groupVals: string[] = [];
    for (const row of data.rows) {
      const vals = idxs.map((i) => numeric(row[i]));
      const gv = row[gIdx];
      if (gv == null || String(gv).trim() === "" || vals.some((v) => v == null)) continue;
      rowStrings.push((vals as number[]).join(","));
      groupVals.push(String(gv));
    }
    const rec: Record<string, string> = { rows: rowStrings.join("; "), group: groupVals.join(", ") };
    for (const [key, param] of Object.entries(def.opts ?? {})) {
      const v = params[param];
      if (v != null && v !== "") rec[key] = String(v);
    }
    return rec;
  }

  // ── Dependent column + predictor matrix (regression) ────────────────
  if (def.mode === "y-predictors") {
    const yIdx = colIndex(params.dependent);
    if (yIdx < 0) throw new Error("Select the dependent variable first.");
    const arr = params.predictors;
    const names = Array.isArray(arr) ? arr.map(String) : [];
    if (names.length < 1) throw new Error("Select at least one predictor.");
    const idxs = names.map((n) => colIndex(n));
    if (idxs.some((i) => i < 0)) throw new Error("Selected predictors were not found.");
    const yVals: number[] = [];
    const rowStrings: string[] = [];
    for (const row of data.rows) {
      const yv = numeric(row[yIdx]);
      const preds = idxs.map((i) => numeric(row[i]));
      if (yv == null || preds.some((v) => v == null)) continue;
      yVals.push(yv);
      rowStrings.push((preds as number[]).join(","));
    }
    const rec: Record<string, string> = { y: yVals.join(", "), rows: rowStrings.join("; ") };
    for (const [key, param] of Object.entries(def.opts ?? {})) {
      const v = params[param];
      if (v != null && v !== "") rec[key] = String(v);
    }
    return rec;
  }

  // ── Per-column values, independently dropped (tabulation tables) ────
  if (def.mode === "per-column" || def.mode === "per-column-labels") {
    const arr = params.variables;
    const names = Array.isArray(arr) ? arr.map(String) : [];
    if (names.length < 1) throw new Error("Select at least one variable.");
    const idxs = names.map((n) => colIndex(n));
    if (idxs.some((i) => i < 0)) throw new Error("Selected variables were not found.");
    const groups: string[] = [];
    for (const idx of idxs) {
      if (def.mode === "per-column-labels") {
        const vals: string[] = [];
        for (const row of data.rows) {
          const v = row[idx];
          if (v != null && String(v).trim() !== "") vals.push(String(v));
        }
        groups.push(vals.join(", "));
      } else {
        const vals: number[] = [];
        for (const row of data.rows) {
          const v = numeric(row[idx]);
          if (v != null) vals.push(v);
        }
        groups.push(vals.join(", "));
      }
    }
    const rec: Record<string, string> = { groups: groups.join("; ") };
    for (const [key, param] of Object.entries(def.opts ?? {})) {
      const v = params[param];
      if (v != null && v !== "") rec[key] = String(v);
    }
    return rec;
  }

  // ── Generic mapped inputs (diagnostics, regression, agreement) ──────
  if (def.cols || def.pairs || def.opts) {
    const refs: { key: string; idx: number }[] = [];
    for (const [key, param] of Object.entries(def.cols ?? {})) {
      const idx = colIndex(params[param]);
      if (idx < 0) throw new Error(`Select the “${param}” variable first.`);
      refs.push({ key, idx });
    }
    if (def.pairs) {
      const arr = params[def.pairs.from];
      const names = Array.isArray(arr) ? arr.map(String) : [];
      if (names.length !== 2) {
        throw new Error("Select exactly 2 variables for this test.");
      }
      const [k1, k2] = def.pairs.keys;
      const i1 = colIndex(names[0]);
      const i2 = colIndex(names[1]);
      if (i1 < 0 || i2 < 0) throw new Error("Selected variables were not found.");
      refs.push({ key: k1, idx: i1 }, { key: k2, idx: i2 });
    }
    const rec: Record<string, string> = {};
    if (refs.length > 0) {
      const buffers: number[][] = refs.map(() => []);
      for (const row of data.rows) {
        const vals = refs.map((r) => numeric(row[r.idx]));
        if (vals.some((v) => v == null)) continue; // listwise deletion
        vals.forEach((v, k) => buffers[k].push(v as number));
      }
      refs.forEach((r, k) => (rec[r.key] = buffers[k].join(", ")));
    }
    for (const [key, param] of Object.entries(def.opts ?? {})) {
      const v = params[param];
      if (v != null && v !== "") rec[key] = String(v);
    }
    return rec;
  }

  // ── Repeated measures: several selected columns, listwise-aligned ────
  if (def.mode === "wide-groups" || def.mode === "matrix") {
    const arr = params.variables;
    const names = Array.isArray(arr) ? arr.map(String) : [];
    if (names.length < 2) throw new Error("Select at least 2 variables.");
    const idxs = names.map((n) => colIndex(n));
    if (idxs.some((i) => i < 0)) throw new Error("Selected variables were not found.");
    const cols: number[][] = idxs.map(() => []);
    for (const row of data.rows) {
      const vals = idxs.map((i) => numeric(row[i]));
      if (vals.some((v) => v == null)) continue;
      vals.forEach((v, k) => cols[k].push(v as number));
    }
    if (def.mode === "matrix") {
      const rowStrings: string[] = [];
      const subjects = cols[0]?.length ?? 0;
      for (let r = 0; r < subjects; r++) {
        rowStrings.push(cols.map((c) => c[r]).join(","));
      }
      out.rows = rowStrings.join("; ");
      const opts: Record<string, string> = def.opts ?? {};
      for (const [key, param] of Object.entries(opts)) {
        const v = params[param];
        if (v != null && v !== "") out[key] = String(v);
      }
      return out;
    }
    out.groups = cols.map((c) => c.join(", ")).join("; ");
    return out;
  }

  if (def.mode === "paired") {
    const i1 = colIndex(params[dvRole]);
    const i2 = colIndex(params[def.dv2Role ?? "dv2"]);
    if (i1 < 0 || i2 < 0) throw new Error("Select both variables first.");
    const x1: number[] = [];
    const x2: number[] = [];
    for (const row of data.rows) {
      const a = numeric(row[i1]);
      const b = numeric(row[i2]);
      if (a == null || b == null) continue;
      x1.push(a);
      x2.push(b);
    }
    out.x1 = x1.join(", ");
    out.x2 = x2.join(", ");
    return out;
  }

  if (def.mode === "correlation") {
    const i1 = colIndex(params[def.xRole ?? "x_col"]);
    const i2 = colIndex(params[def.yRole ?? "y_col"]);
    if (i1 < 0 || i2 < 0) throw new Error("Select both variables first.");
    const x1: number[] = [];
    const x2: number[] = [];
    for (const row of data.rows) {
      const a = numeric(row[i1]);
      const b = numeric(row[i2]);
      if (a == null || b == null) continue;
      x1.push(a);
      x2.push(b);
    }
    out.x1 = x1.join(", ");
    out.x2 = x2.join(", ");
    return out;
  }

  if (def.mode === "biserial") {
    const gIdx = colIndex(params[groupRole]);
    const vIdx = colIndex(params[dvRole]);
    if (gIdx < 0 || vIdx < 0) throw new Error("Select both variables first.");
    const g: number[] = [];
    const v: number[] = [];
    for (const row of data.rows) {
      const gv = numeric(row[gIdx]);
      const vv = numeric(row[vIdx]);
      if (gv == null || vv == null) continue;
      g.push(gv);
      v.push(vv);
    }
    out.x1 = g.join(", ");
    out.x2 = v.join(", ");
    return out;
  }

  const dvIdx = colIndex(params[dvRole]);
  if (dvIdx < 0) throw new Error("Select the test variable first.");

  if (def.mode === "univ") {
    const x: number[] = [];
    for (const row of data.rows) {
      const v = numeric(row[dvIdx]);
      if (v != null) x.push(v);
    }
    out.x = x.join(", ");
    if (params.mu != null && params.mu !== "") out.mu = String(params.mu);
    if (params.sigma != null && params.sigma !== "") out.sigma = String(params.sigma);
    if (params.trim != null && params.trim !== "") out.trim = String(params.trim);
    if (params.theta != null && params.theta !== "") out.theta = String(params.theta);
    return out;
  }

  const gIdx = colIndex(params[groupRole]);
  if (gIdx < 0) throw new Error("Select the grouping variable first.");

  const byLevel = new Map<string, number[]>();
  for (const row of data.rows) {
    const v = numeric(row[dvIdx]);
    if (v == null) continue;
    const g = levelKey(row[gIdx]);
    if (g == null) continue;
    if (!byLevel.has(g)) byLevel.set(g, []);
    byLevel.get(g)!.push(v);
  }

  if (def.mode === "two-group") {
    let l1 = params.group1 != null ? String(params.group1) : undefined;
    let l2 = params.group2 != null ? String(params.group2) : undefined;
    const levels = sortedLevels(byLevel);
    if (l1 == null || !byLevel.has(l1)) l1 = levels[0];
    if (l2 == null || !byLevel.has(l2)) l2 = levels[1];
    out.x1 = (l1 != null ? byLevel.get(l1) ?? [] : []).join(", ");
    out.x2 = (l2 != null ? byLevel.get(l2) ?? [] : []).join(", ");
    if (params.delta != null && params.delta !== "") out.delta = String(params.delta);
    if (params.trim != null && params.trim !== "") out.trim = String(params.trim);
    if (params.n_perm != null && params.n_perm !== "") out.iter = String(params.n_perm);
    return out;
  }

  const levels = sortedLevels(byLevel);
  out.groups = levels.map((l) => (byLevel.get(l) ?? []).join(", ")).join("; ");
  return out;
}
