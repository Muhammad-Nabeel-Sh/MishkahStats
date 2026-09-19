// Summary-statistics variants for the Analyze dialog (MedCalc-style): a test can
// be run from summary inputs (mean/SD/n, successes/trials, or observed counts)
// instead of dataset columns. The engine computes the result (including its steps)
// via `/api/summary/compute`; this module only declares the dialog's fields
// and maps them to the engine's summary parameters.

export interface SummaryField {
  key: string;
  label: string;
  /** "number" (default), or a text input: "counts"/"groups"/"table"/"text"/"cells". */
  kind?: "number" | "counts" | "groups" | "table" | "text" | "cells";
  default: number | string;
  min?: number;
  step?: number;
}

export interface SummaryTestDef {
  testId: string;
  fields: SummaryField[];
  /** Map the dialog's field values to the engine's summary parameter names. */
  toEngineParams: (values: Record<string, number | string>) => Record<string, unknown>;
  /** Optional caution shown above the fields in the dialog. */
  note?: string;
  /** Optional client-side validation; returns an error message or null. */
  validate?: (values: Record<string, number | string>) => string | null;
}

// Helpers for client-side validation (the engine still validates server-side).
function needNum(v: unknown, name: string, min?: number, max?: number): string | null {
  const n = typeof v === "number" ? v : Number(v);
  if (!Number.isFinite(n)) return `${name} must be a number.`;
  if (min !== undefined && n < min) return `${name} must be at least ${min}.`;
  if (max !== undefined && n > max) return `${name} must be at most ${max}.`;
  return null;
}
function firstError(...results: (string | null)[]): string | null {
  return results.find((r) => r !== null) ?? null;
}
function parseList(v: unknown): string[] {
  return String(v ?? "").split(/[,\s]+/).filter((s) => s.length > 0);
}
function parseGroupCount(v: unknown): number {
  return String(v ?? "").split(";").filter((c) => c.trim().length > 0).length;
}

const n = (key: string, label: string, def = 30): SummaryField => ({ key, label, default: def, min: 2, step: 1 });
const cnt = (key: string, label: string, def = 0): SummaryField => ({ key, label, default: def, min: 0, step: 1 });
const dec = (key: string, label: string, def = 0, min?: number): SummaryField => ({ key, label, default: def, min, step: 0.1 });
const counts = (key: string, label: string, def: string): SummaryField => ({ key, label, kind: "counts", default: def });
const groups = (key: string, label: string, def: string): SummaryField => ({ key, label, kind: "groups", default: def });
const table = (key: string, label: string, def: string): SummaryField => ({ key, label, kind: "table", default: def });
const text = (key: string, label: string, def: string): SummaryField => ({ key, label, kind: "text", default: def });
const cells = (key: string, label: string, def: string): SummaryField => ({ key, label, kind: "cells", default: def });

const TABLE_DEFAULT = "20, 10; 15, 25";
const tableTest = (testId: string): SummaryTestDef => ({
  testId,
  fields: [table("table", "Contingency table (rows ';', cells ',')", TABLE_DEFAULT)],
  toEngineParams: (v) => ({ table: v.table }),
});
const TABLE_TESTS = [
  "chi_square_2x2",
  "chi_square_independence",
  "fisher_exact_test",
  "barnard_exact_test",
  "boschloo_exact_test",
  "likelihood_ratio",
  "mcnemar_test",
  "cohens_kappa",
  "weighted_kappa",
  "gwets_ac1",
  "sensitivity_specificity",
  "tab_crosstab_2x2",
  "tab_crosstab_rxc",
  "tab_odds_ratio",
  "tab_agreement",
];

const TWO_GROUP_FIELDS = (): SummaryField[] => [
  n("n1", "Group 1 n"),
  dec("m1", "Group 1 mean"),
  dec("s1", "Group 1 SD", 1, 0.01),
  n("n2", "Group 2 n"),
  dec("m2", "Group 2 mean"),
  dec("s2", "Group 2 SD", 1, 0.01),
];

export const SUMMARY_TESTS: Record<string, SummaryTestDef> = {
  one_sample_ttest: {
    testId: "one_sample_ttest",
    fields: [dec("xbar", "Sample mean (x̄)"), dec("s", "Sample SD (s)", 1, 0.01), n("n", "Sample size (n)"), dec("mu", "Hypothesized mean (μ₀)")],
    toEngineParams: (v) => ({ xbar: v.xbar, s: v.s, n: v.n, mu0: v.mu }),
  },
  one_sample_z_test: {
    testId: "one_sample_z_test",
    fields: [dec("xbar", "Sample mean (x̄)"), dec("s", "Sample SD (s)", 1, 0.01), n("n", "Sample size (n)"), dec("mu", "Population mean (μ₀)"), dec("sigma", "Known σ", 1, 0.0001)],
    toEngineParams: (v) => ({ xbar: v.xbar, s: v.s, n: v.n, mu0: v.mu, sigma: v.sigma }),
  },
  independent_ttest: {
    testId: "independent_ttest",
    fields: TWO_GROUP_FIELDS(),
    toEngineParams: (v) => ({ n1: v.n1, mean1: v.m1, s1: v.s1, n2: v.n2, mean2: v.m2, s2: v.s2 }),
  },
  welch_ttest: {
    testId: "welch_ttest",
    fields: TWO_GROUP_FIELDS(),
    toEngineParams: (v) => ({ n1: v.n1, mean1: v.m1, s1: v.s1, n2: v.n2, mean2: v.m2, s2: v.s2 }),
  },
  paired_ttest: {
    testId: "paired_ttest",
    fields: [dec("dbar", "Mean difference (d̄)"), dec("sd", "SD of differences (s_d)", 1, 0.01), n("n", "Number of pairs (n)")],
    toEngineParams: (v) => ({ mean_diff: v.dbar, sd_diff: v.sd, n: v.n }),
  },
  one_sample_proportion: {
    testId: "one_sample_proportion",
    fields: [n("n", "Trials (n)"), cnt("k", "Successes (k)", 0), dec("p0", "Hypothesized p₀", 0.5, 0.0001)],
    toEngineParams: (v) => ({ n: v.n, k: v.k, p0: v.p0 }),
  },
  binomial_test: {
    testId: "binomial_test",
    fields: [n("n", "Trials (n)"), cnt("k", "Successes (k)", 0), dec("p0", "Hypothesized p₀", 0.5, 0.0001)],
    toEngineParams: (v) => ({ n: v.n, k: v.k, p0: v.p0 }),
  },
  chi_square_gof: {
    testId: "chi_square_gof",
    fields: [counts("counts", "Observed counts (comma-separated)", "10, 12, 8")],
    toEngineParams: (v) => ({ counts: v.counts }),
  },
  multinomial_test: {
    testId: "multinomial_test",
    fields: [counts("counts", "Observed counts (comma-separated)", "10, 12, 8")],
    toEngineParams: (v) => ({ counts: v.counts }),
  },
  f_test_variances: {
    testId: "f_test_variances",
    fields: [n("n1", "Group 1 n"), dec("s1", "Group 1 SD", 1, 0.01), n("n2", "Group 2 n"), dec("s2", "Group 2 SD", 1, 0.01)],
    toEngineParams: (v) => ({ n1: v.n1, s1: v.s1, n2: v.n2, s2: v.s2 }),
  },
  tost_equivalence: {
    testId: "tost_equivalence",
    fields: [...TWO_GROUP_FIELDS(), dec("delta", "Equivalence margin (Δ)", 1, 0.0001)],
    toEngineParams: (v) => ({ n1: v.n1, mean1: v.m1, s1: v.s1, n2: v.n2, mean2: v.m2, s2: v.s2, delta: v.delta }),
  },
  non_inferiority: {
    testId: "non_inferiority",
    fields: [...TWO_GROUP_FIELDS(), dec("margin", "Non-inferiority margin", 1, 0.0001)],
    toEngineParams: (v) => ({ n1: v.n1, mean1: v.m1, s1: v.s1, n2: v.n2, mean2: v.m2, s2: v.s2, margin: v.margin }),
  },
  one_way_anova: {
    testId: "one_way_anova",
    fields: [groups("groups", "Groups (n, mean, SD; …)", "20, 5, 1; 22, 6, 1.8; 21, 5.5, 1.2")],
    toEngineParams: (v) => ({ groups: v.groups }),
  },
  welch_anova: {
    testId: "welch_anova",
    fields: [groups("groups", "Groups (n, mean, SD; …)", "20, 5, 1; 22, 6, 1.8; 21, 5.5, 1.2")],
    toEngineParams: (v) => ({ groups: v.groups }),
  },
  pearson_correlation: {
    testId: "pearson_correlation",
    fields: [dec("r", "Correlation (r)", 0.5, -0.999), n("n", "Sample size (n)")],
    toEngineParams: (v) => ({ r: v.r, n: v.n }),
  },
  two_sample_proportion: {
    testId: "two_sample_proportion",
    fields: [n("n1", "Group 1 n"), cnt("k1", "Group 1 successes", 0), n("n2", "Group 2 n"), cnt("k2", "Group 2 successes", 0)],
    toEngineParams: (v) => ({ n1: v.n1, k1: v.k1, n2: v.n2, k2: v.k2 }),
  },
  sign_test_one_sample: {
    testId: "sign_test_one_sample",
    fields: [cnt("n_pos", "Positive signs", 20), cnt("n_neg", "Negative signs", 12)],
    toEngineParams: (v) => ({ n_pos: v.n_pos, n_neg: v.n_neg }),
  },
  sign_test_paired: {
    testId: "sign_test_paired",
    fields: [cnt("n_pos", "Positive differences", 20), cnt("n_neg", "Negative differences", 12)],
    toEngineParams: (v) => ({ n_pos: v.n_pos, n_neg: v.n_neg }),
  },
  chi2_variance: {
    testId: "chi2_variance",
    fields: [n("n", "Sample size (n)"), dec("s", "Sample SD (s)", 1, 0.01), dec("sigma0", "Hypothesized σ₀", 1, 0.0001)],
    toEngineParams: (v) => ({ n: v.n, s: v.s, sigma0: v.sigma0 }),
  },
  bartlett_test: {
    testId: "bartlett_test",
    fields: [groups("groups", "Groups (n, mean, SD; …)", "20, 5, 1; 22, 6, 1.8; 21, 5.5, 1.2")],
    toEngineParams: (v) => ({ groups: v.groups }),
  },
  cochran_c: {
    testId: "cochran_c",
    fields: [groups("groups", "Groups (equal n → n, mean, SD; …)", "20, 5, 1; 20, 6, 1.8; 20, 5.5, 1.2")],
    toEngineParams: (v) => ({ groups: v.groups }),
  },
  point_biserial: {
    testId: "point_biserial",
    fields: TWO_GROUP_FIELDS(),
    toEngineParams: (v) => ({ n1: v.n1, mean1: v.m1, s1: v.s1, n2: v.n2, mean2: v.m2, s2: v.s2 }),
  },
  bland_altman: {
    testId: "bland_altman",
    fields: [dec("dbar", "Mean difference (d̄)"), dec("sd", "SD of differences", 1, 0.01), n("n", "Number of pairs")],
    toEngineParams: (v) => ({ mean_diff: v.dbar, sd_diff: v.sd, n: v.n }),
  },
  g_test_gof: {
    testId: "g_test_gof",
    fields: [counts("counts", "Observed counts (comma-separated)", "10, 12, 8")],
    toEngineParams: (v) => ({ counts: v.counts }),
  },
  stuart_maxwell: {
    testId: "stuart_maxwell",
    fields: [table("table", "Paired square table (rows ';', cells ',')", "20, 5, 3; 6, 18, 4; 2, 7, 21")],
    toEngineParams: (v) => ({ table: v.table }),
  },
  tab_diagnostic_accuracy: {
    testId: "tab_diagnostic_accuracy",
    fields: [table("table", "2×2: rows = test 0/1, cols = reference 0/1", "20, 10; 15, 25")],
    toEngineParams: (v) => ({ table: v.table }),
  },
  cmh_test: {
    testId: "cmh_test",
    fields: [text("strata", "Strata 2×2 tables separated by '|'", "20, 10; 15, 25 | 18, 12; 10, 20")],
    toEngineParams: (v) => ({ strata: v.strata }),
  },
  cochrans_q: {
    testId: "cochrans_q",
    fields: [text("matrix", "Subjects × conditions (0/1 rows)", "0, 1, 0; 1, 1, 1; 0, 0, 1; 1, 1, 0; 1, 0, 1")],
    toEngineParams: (v) => ({ matrix: v.matrix }),
  },
  poisson_gof: {
    testId: "poisson_gof",
    fields: [counts("counts", "Frequencies of 0, 1, 2, …", "12, 20, 15, 8, 3")],
    toEngineParams: (v) => ({ counts: v.counts }),
  },
  tab_anova: {
    testId: "tab_anova",
    fields: [groups("groups", "Groups (n, mean, SD; …)", "20, 5, 1; 22, 6, 1.8; 21, 5.5, 1.2")],
    toEngineParams: (v) => ({ groups: v.groups }),
  },
  tab_effect_sizes: {
    testId: "tab_effect_sizes",
    fields: TWO_GROUP_FIELDS(),
    toEngineParams: (v) => ({ n1: v.n1, mean1: v.m1, s1: v.s1, n2: v.n2, mean2: v.m2, s2: v.s2 }),
  },
  simple_linear_regression: {
    testId: "simple_linear_regression",
    fields: [
      dec("mx", "Mean of x (x̄)"),
      dec("sx", "SD of x (sₓ)", 1, 0.01),
      dec("my", "Mean of y (ȳ)"),
      dec("sy", "SD of y (s_y)", 1, 0.01),
      dec("r", "Correlation r", 0.5, -0.999),
      n("n", "Sample size (n)"),
    ],
    toEngineParams: (v) => ({ mx: v.mx, sx: v.sx, my: v.my, sy: v.sy, r: v.r, n: v.n }),
  },
  two_way_anova: {
    testId: "two_way_anova",
    fields: [cells("cells", "Cells: A, B, n, mean, SD; …", "a1, b1, 15, 10, 1.0; a1, b2, 15, 12, 1.2; a2, b1, 15, 11, 1.1; a2, b2, 15, 15, 1.3")],
    toEngineParams: (v) => ({ cells: v.cells }),
  },
  ...Object.fromEntries(TABLE_TESTS.map((id) => [id, tableTest(id)])),
};

// Client-side validation (the engine validates server-side too, but this gives
// immediate feedback and matches the engine's own minima).
const VALIDATORS: Record<string, (v: Record<string, number | string>) => string | null> = {
  one_sample_proportion: (v) =>
    firstError(needNum(v.n, "Trials n", 5), needNum(v.k, "Successes k", 0)) ??
    (Number(v.k) > Number(v.n) ? "Successes k cannot exceed n." : null),
  binomial_test: (v) =>
    firstError(needNum(v.n, "Trials n", 1), needNum(v.k, "Successes k", 0)) ??
    (Number(v.k) > Number(v.n) ? "Successes k cannot exceed n." : null),
  two_sample_proportion: (v) =>
    firstError(
      needNum(v.n1, "Group 1 n", 5),
      needNum(v.k1, "Group 1 successes", 0),
      needNum(v.n2, "Group 2 n", 5),
      needNum(v.k2, "Group 2 successes", 0),
    ) ?? (Number(v.k1) > Number(v.n1) || Number(v.k2) > Number(v.n2) ? "Successes cannot exceed n." : null),
  f_test_variances: (v) => firstError(needNum(v.n1, "Group 1 n", 3), needNum(v.n2, "Group 2 n", 3)),
  chi_square_gof: (v) => (parseList(v.counts).length < 2 ? "Provide at least 2 counts." : null),
  g_test_gof: (v) => (parseList(v.counts).length < 2 ? "Provide at least 2 counts." : null),
  multinomial_test: (v) => (parseList(v.counts).length < 3 ? "Provide at least 3 counts." : null),
  poisson_gof: (v) => (parseList(v.counts).length < 2 ? "Provide at least 2 frequencies." : null),
  one_way_anova: (v) => (parseGroupCount(v.groups) < 2 ? "Provide at least 2 groups." : null),
  welch_anova: (v) => (parseGroupCount(v.groups) < 2 ? "Provide at least 2 groups." : null),
  tab_anova: (v) => (parseGroupCount(v.groups) < 2 ? "Provide at least 2 groups." : null),
  bartlett_test: (v) => (parseGroupCount(v.groups) < 2 ? "Provide at least 2 groups." : null),
  cochran_c: (v) => (parseGroupCount(v.groups) < 2 ? "Provide at least 2 groups." : null),
  pearson_correlation: (v) =>
    firstError(needNum(v.r, "Correlation r", -0.999, 0.999), needNum(v.n, "Sample size n", 3)),
  simple_linear_regression: (v) =>
    firstError(
      needNum(v.r, "Correlation r", -0.999, 0.999),
      needNum(v.n, "Sample size n", 3),
      needNum(v.sx, "SD of x", 0.0001),
      needNum(v.sy, "SD of y", 0.0001),
    ),
  sign_test_one_sample: (v) => (Number(v.n_pos) + Number(v.n_neg) >= 1 ? null : "Provide at least one sign."),
  sign_test_paired: (v) => (Number(v.n_pos) + Number(v.n_neg) >= 1 ? null : "Provide at least one sign."),
  chi2_variance: (v) => firstError(needNum(v.n, "Sample size n", 2), needNum(v.s, "Sample SD", 0.0001)),
  two_way_anova: (v) =>
    String(v.cells ?? "").split(";").filter((c) => c.trim().length > 0).length < 2 ? "Provide at least 2 cells." : null,
};
for (const [id, fn] of Object.entries(VALIDATORS)) {
  const def = SUMMARY_TESTS[id];
  if (def) def.validate = fn;
}

// Caution notes: these summary runs synthesize inputs, so some reported outputs
// are not meaningful.
const NOTES: Record<string, string> = {
  paired_ttest: "Summary input has no raw pairs; the correlation and boxplot shown are not meaningful.",
  sign_test_one_sample: "The sign counts drive the test; the displayed median is synthesized.",
  sign_test_paired: "The sign counts drive the test; the displayed pairing is synthesized.",
  bland_altman: "Only the limits of agreement are meaningful from summary input.",
  simple_linear_regression: "A joint sample is synthesized from the means, SDs and r.",
};
for (const [id, note] of Object.entries(NOTES)) {
  const def = SUMMARY_TESTS[id];
  if (def) def.note = note;
}

export function summarySpecFor(testId: string): SummaryTestDef | undefined {
  return SUMMARY_TESTS[testId];
}