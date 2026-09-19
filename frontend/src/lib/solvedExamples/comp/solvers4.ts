// Fourth batch: paired nonparametric, repeated-measures, runs, McNemar, Cochran's Q.
import {
  parseNums,
  fmt,
  fmt6,
  f,
  toCsv,
  rankdata,
  normalCDF,
  chi2CDF,
  fCDF,
  binomCDF,
} from "../math";
import type { ProduceResult } from "./types";
import { mean, parseGroups, requireSample, requireEqualLength } from "./util";

/* ------------------------------------------------------------------ */
/* Sign test (paired) — x1 = variable 1, x2 = variable 2               */
/* ------------------------------------------------------------------ */
export function computeSignTestPaired(i: Record<string, string>): ProduceResult {
  const before = parseNums(i.x1 ?? "");
  const after = parseNums(i.x2 ?? "");
  requireSample(before, 2, "Variable 1");
  requireEqualLength(before, after);

  const diffs = after.map((a, k) => a - before[k]);
  const n_total = diffs.length;
  const signs = diffs.map((d) => (d > 0 ? 1 : d < 0 ? -1 : 0));
  const n_pos = signs.filter((s) => s === 1).length;
  const n_neg = signs.filter((s) => s === -1).length;
  const n_zero = signs.filter((s) => s === 0).length;
  const n_eff = n_pos + n_neg;
  const k = Math.min(n_pos, n_neg);

  let p_value_exact = 2 * Math.min(binomCDF(k, n_eff, 0.5), 1 - binomCDF(k - 1, n_eff, 0.5));
  p_value_exact = Math.min(p_value_exact, 1);
  const alpha = 0.05;
  const prop_pos = n_pos / n_eff;
  const sorted = [...diffs].sort((a, b) => a - b);
  const mid = Math.floor(sorted.length / 2);
  const medianDiff = sorted.length % 2 !== 0 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{median difference} = 0 \\quad \\text{vs} \\quad H_1: \\text{median difference} \\neq 0$$` },
    {
      num: 2, title: "Compute signs of differences",
      table: {
        columns: ["Pair", "Before", "After", "d", "Sign"],
        data: before.map((b, j) => {
          const d = diffs[j];
          return [j + 1, f(b, 2), f(after[j], 2), `${d >= 0 ? "+" : ""}${f(d, 2)}`, d > 0 ? "+" : d < 0 ? "−" : "0"];
        }),
      },
      csv_data: toCsv(["Pair", "Before", "After", "d", "Sign"], before.map((b, j) => {
        const d = diffs[j];
        return [j + 1, f(b, 2), f(after[j], 2), f(d, 2), d > 0 ? "+" : d < 0 ? "−" : "0"];
      })),
      csv_filename: "sign_test_diffs.csv",
    },
    { num: 3, title: "Count signs", formula: `$$\\text{Positive}: ${n_pos}, \\quad \\text{Negative}: ${n_neg}, \\quad \\text{Zeros (dropped)}: ${n_zero}$$` },
    { num: 4, title: "Test statistic", formula: `$$S = \\min(S^+, S^-) = ${k}$$` },
    { num: 5, title: "Exact p-value", formula: `$$p = 2 \\times P(\\text{Binomial}(${n_eff}, 0.5) \\leq ${k}) = ${fmt6(p_value_exact)}$$` },
    {
      num: 6, title: "Decision",
      formula: p_value_exact < alpha
        ? `$p = ${fmt6(p_value_exact)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The median difference is significantly different from zero.`
        : `$p = ${fmt6(p_value_exact)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. The median difference is not significantly different from zero.`,
    },
    { num: 7, title: "Effect size", formula: `$$\\text{Proportion positive} = ${fmt(prop_pos)}, \\quad \\text{Median difference} = ${fmt(medianDiff)}$$` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [
    ["n_total", n_total], ["n' (non-zero)", n_eff], ["S⁺", n_pos], ["S⁻", n_neg], ["S", k],
    ["Exact p-value", fmt6(p_value_exact)], ["Prop. positive", fmt(prop_pos)],
  ];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "sign_test_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Wilcoxon signed-rank (paired) — x1 = variable 1, x2 = variable 2    */
/* ------------------------------------------------------------------ */
export function computeWilcoxonPairedSR(i: Record<string, string>): ProduceResult {
  const before = parseNums(i.x1 ?? "");
  const after = parseNums(i.x2 ?? "");
  requireSample(before, 2, "Variable 1");
  requireEqualLength(before, after);

  const diffs = after.map((a, k) => a - before[k]);
  const nonZero = diffs.filter((d) => d !== 0);
  const n = nonZero.length;
  const absDiffs = nonZero.map(Math.abs);
  const ranksArr = rankdata(absDiffs);
  const signedRanks = ranksArr.map((r, k) => r * Math.sign(nonZero[k]));
  const W_plus = signedRanks.reduce((s, r) => (r > 0 ? s + r : s), 0);
  const W_minus = Math.abs(signedRanks.reduce((s, r) => (r < 0 ? s + r : s), 0));
  const W_stat = Math.min(W_plus, W_minus);

  const mu_W = (n * (n + 1)) / 4;
  let sigma_W = Math.sqrt((n * (n + 1) * (2 * n + 1)) / 24);
  const uniqueAbs = [...new Set(absDiffs)].sort((a, b) => a - b);
  let tieCorrection = 0;
  for (const u of uniqueAbs) {
    const t = absDiffs.filter((d) => d === u).length;
    if (t > 1) tieCorrection += t * (t * t - 1);
  }
  if (tieCorrection > 0) {
    sigma_W = Math.sqrt((n * (n + 1) * (2 * n + 1) - tieCorrection / 2) / 24);
  }
  const z_stat = (W_stat - mu_W) / sigma_W;
  const p_value = 2 * normalCDF(z_stat);
  const r_effect = Math.abs(z_stat) / Math.sqrt(n);
  const alpha = 0.05;

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{median difference} = 0 \\quad \\text{vs} \\quad H_1: \\text{median difference} \\neq 0$$` },
    {
      num: 2, title: "Differences and absolute differences",
      table: {
        columns: ["Pair", "Before", "After", "d", "|d|"],
        data: before.map((b, j) => [j + 1, f(b, 2), f(after[j], 2), `${diffs[j] >= 0 ? "+" : ""}${f(diffs[j], 2)}`, f(Math.abs(diffs[j]), 2)]),
      },
      csv_data: toCsv(["Pair", "Before", "After", "d", "|d|"], before.map((b, j) => [j + 1, f(b, 2), f(after[j], 2), f(diffs[j], 2), f(Math.abs(diffs[j]), 2)])),
      csv_filename: "wilcoxon_paired_diffs.csv",
    },
    {
      num: 3, title: "Rank absolute differences (exclude zeros)",
      subresult: `Non-zero differences: $n = ${n}$`,
      table: {
        columns: ["|d|", "Rank", "Sign", "Signed Rank"],
        data: nonZero.map((_, j) => [f(absDiffs[j], 2), f(ranksArr[j], 1), signedRanks[j] > 0 ? "+" : "−", `${signedRanks[j] >= 0 ? "+" : ""}${f(signedRanks[j], 1)}`]),
      },
      csv_data: toCsv(["|d|", "Rank", "Sign", "Signed Rank"], nonZero.map((_, j) => [f(absDiffs[j], 2), f(ranksArr[j], 1), signedRanks[j] > 0 ? "+" : "−", f(signedRanks[j], 1)])),
      csv_filename: "wilcoxon_paired_ranks.csv",
    },
    { num: 4, title: "Sum the signed ranks", formula: `$$W^+ = ${f(W_plus, 1)}, \\quad W^- = ${f(W_minus, 1)}, \\quad W = ${f(W_stat, 1)}$$` },
    { num: 5, title: "Normal approximation", formula: `$$\\mu_W = ${f(mu_W, 2)}, \\quad \\sigma_W = ${fmt(sigma_W)}, \\quad z = ${fmt(z_stat)}$$` },
    { num: 6, title: "p-value", formula: `$$p = 2 \\times P(Z < ${fmt(z_stat)}) = ${fmt6(p_value)}$$` },
    {
      num: 7, title: "Decision",
      formula: p_value < alpha
        ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The median difference is significantly different from zero.`
        : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. The median difference is not significantly different from zero.`,
    },
    { num: 8, title: "Effect size", formula: `$$r = \\frac{|z|}{\\sqrt{n}} = ${fmt(r_effect)}$$` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [
    ["n (non-zero)", n], ["W⁺", f(W_plus, 1)], ["W⁻", f(W_minus, 1)], ["W", f(W_stat, 1)],
    ["μ_W", f(mu_W, 2)], ["σ_W", fmt(sigma_W)], ["z", fmt(z_stat)],
    ["p-value", fmt6(p_value)], ["Effect size r", fmt(r_effect)],
  ];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "wilcoxon_paired_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Friedman test (groups = repeated-measure columns)                   */
/* ------------------------------------------------------------------ */
export function computeFriedman(i: Record<string, string>): ProduceResult {
  const valid = parseGroups(i.groups ?? "");
  if (valid.length < 2) throw new Error("Need at least 2 groups.");
  const k = valid.length;
  const n = valid[0].length;
  if (!valid.every((g) => g.length === n)) {
    throw new Error("All groups must have the same number of observations.");
  }

  const Rj: number[] = Array(k).fill(0);
  const rankTable: (string | number)[][] = [];
  for (let r = 0; r < n; r++) {
    const rowVals = valid.map((g) => g[r]);
    const ranks = rankdata(rowVals);
    for (let j = 0; j < k; j++) {
      Rj[j] += ranks[j];
      rankTable.push([r + 1, f(rowVals[j], 2), f(ranks[j], 1)]);
    }
  }
  const sumRj2 = Rj.reduce((s, r) => s + r * r, 0);
  const Fr = (12 / (n * k * (k + 1))) * sumRj2 - 3 * n * (k + 1);
  const df = k - 1;
  const p_value = 1 - chi2CDF(Fr, df);
  const alpha = 0.05;

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{All treatment effects are equal} \\quad \\text{vs} \\quad H_1: \\text{At least one differs}$$` },
    { num: 2, title: "Rank within each subject", table: { columns: ["Subject", "Value", "Rank"], data: rankTable.slice(0, 20) }, csv_data: toCsv(["Subject", "Value", "Rank"], rankTable), csv_filename: "friedman_ranks.csv" },
    { num: 3, title: "Sum of ranks per treatment", table: { columns: Array.from({ length: k }, (_, j) => `R${j + 1}`), data: [["", ...Rj.map((r) => f(r, 1))]] } },
    { num: 4, title: "Friedman statistic", formula: `$$Fr = \\frac{12}{${n} \\times ${k} \\times ${k + 1}} \\times ${f(sumRj2, 1)} - 3 \\times ${n} \\times ${k + 1} = ${fmt(Fr)}$$` },
    { num: 5, title: "Degrees of freedom", formula: `$$df = k - 1 = ${df}$$` },
    { num: 6, title: "p-value", formula: `$$p = P(\\chi^2_{${df}} > ${fmt(Fr)}) = ${fmt6(p_value)}$$` },
    { num: 7, title: "Decision", formula: p_value < alpha ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The treatment effects differ significantly.` : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. No significant difference.` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [["n (subjects)", n], ["k (treatments)", k], ["Fr", fmt(Fr)], ["df", df], ["p-value", fmt6(p_value)]];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "friedman_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Repeated-measures ANOVA (groups = repeated-measure columns)         */
/* ------------------------------------------------------------------ */
export function computeRMAnova(i: Record<string, string>): ProduceResult {
  const valid = parseGroups(i.groups ?? "");
  if (valid.length < 2) throw new Error("Need at least 2 time points.");
  const k = valid.length;
  const n = valid[0].length;
  if (!valid.every((g) => g.length === n)) {
    throw new Error("All time points must have the same number of subjects.");
  }
  const N = k * n;
  const allVals = valid.flat();
  const grandMean = mean(allVals);
  const SS_total = allVals.reduce((s, v) => s + (v - grandMean) ** 2, 0);
  const subjectMeans = Array.from({ length: n }, (_, j) => valid.reduce((s, g) => s + g[j], 0) / k);
  const SS_between_subjects = k * subjectMeans.reduce((s, m) => s + (m - grandMean) ** 2, 0);
  const SS_within = SS_total - SS_between_subjects;
  const timeMeans = valid.map((g) => mean(g));
  const SS_time = n * timeMeans.reduce((s, m) => s + (m - grandMean) ** 2, 0);
  const SS_error = SS_within - SS_time;
  const MS_time = SS_time / (k - 1);
  const MS_error = SS_error / ((k - 1) * (n - 1));
  const F_stat = MS_error > 0 ? MS_time / MS_error : 0;
  const df1 = k - 1;
  const df2 = (k - 1) * (n - 1);
  const p_value = 1 - fCDF(F_stat, df1, df2);
  const alpha = 0.05;

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\mu_1 = \\mu_2 = \\cdots = \\mu_k \\quad \\text{vs} \\quad H_1: \\text{At least one time point differs}$$` },
    { num: 2, title: "Time-point means", formula: timeMeans.map((m, j) => `$$\\bar{x}_{${j + 1}} = ${fmt(m)}$$`).join(", ") },
    { num: 3, title: "Grand mean", formula: `$$\\bar{\\bar{x}} = ${fmt(grandMean)}$$` },
    { num: 4, title: "Sums of squares", formula: `$$SS_{time} = ${fmt(SS_time)}, \\quad SS_{error} = ${fmt(SS_error)}$$` },
    { num: 5, title: "Mean squares", formula: `$$MS_{time} = ${fmt(MS_time)}, \\quad MS_{error} = ${fmt(MS_error)}$$` },
    { num: 6, title: "F-statistic", formula: `$$F = \\frac{${fmt(MS_time)}}{${fmt(MS_error)}} = ${fmt(F_stat)}$$` },
    { num: 7, title: "Degrees of freedom", formula: `$$df_1 = ${df1}, \\quad df_2 = ${df2}$$` },
    { num: 8, title: "p-value", formula: `$$p = P(F_{${df1},${df2}} > ${fmt(F_stat)}) = ${fmt6(p_value)}$$` },
    { num: 9, title: "Decision", formula: p_value < alpha ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$.` : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$.` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [["k (time points)", k], ["n (subjects)", n], ["F", fmt(F_stat)], ["df₁", df1], ["df₂", df2], ["p-value", fmt6(p_value)]];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "rm_anova_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Page test (groups = ordered repeated-measure columns)               */
/* ------------------------------------------------------------------ */
export function computePageTest(i: Record<string, string>): ProduceResult {
  const valid = parseGroups(i.groups ?? "");
  if (valid.length < 2) throw new Error("Need at least 2 groups.");
  const k = valid.length;
  const n = valid[0].length;
  if (!valid.every((g) => g.length === n)) throw new Error("All groups must have equal n.");

  const Rj: number[] = Array(k).fill(0);
  for (let r = 0; r < n; r++) {
    const rowVals = valid.map((g) => g[r]);
    const ranks = rankdata(rowVals);
    for (let j = 0; j < k; j++) Rj[j] += ranks[j];
  }
  let L = 0;
  for (let j = 0; j < k; j++) L += (j + 1) * Rj[j];
  const EL = (n * k * (k + 1) ** 2) / 4;
  const VL = (n * k * k * (k + 1) * (k * k - 1)) / 144;
  const Z = VL > 0 ? (L - EL) / Math.sqrt(VL) : 0;
  const p_value = 2 * (1 - normalCDF(Math.abs(Z)));
  const alpha = 0.05;

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{No ordered trend} \\quad \\text{vs} \\quad H_1: \\text{Ordered alternatives}$$` },
    { num: 2, title: "Rank sums", formula: Rj.map((r, j) => `$$R_{${j + 1}} = ${f(r, 1)}$$`).join(", ") },
    { num: 3, title: "Page L statistic", formula: `$$L = \\sum_{j=1}^{${k}} j \\cdot R_j = ${f(L, 1)}$$` },
    { num: 4, title: "E(L) and Var(L)", formula: `$$E(L) = ${fmt(EL)}, \\quad Var(L) = ${fmt(VL)}$$` },
    { num: 5, title: "Z", formula: `$$Z = ${fmt(Z)}$$` },
    { num: 6, title: "p-value", formula: `$$p = 2 \\times P(Z > |${fmt(Z)}|) = ${fmt6(p_value)}$$` },
    { num: 7, title: "Decision", formula: p_value < alpha ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$.` : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$.` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [["k", k], ["n", n], ["L", f(L, 1)], ["Z", fmt(Z)], ["p-value", fmt6(p_value)]];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "page_test_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Runs test for randomness                                            */
/* ------------------------------------------------------------------ */
export function computeRuns(i: Record<string, string>): ProduceResult {
  const raw = parseNums(i.x ?? "").map(Math.round);
  requireSample(raw, 3, "Series");
  const vals = raw.map((v) => (v === 0 ? 0 : 1));
  const n = vals.length;
  const n1 = vals.filter((v) => v === 1).length;
  const n0 = vals.filter((v) => v === 0).length;
  let R = 1;
  const runsTable: (string | number)[][] = [[1, vals[0], 1]];
  for (let j = 1; j < n; j++) {
    if (vals[j] !== vals[j - 1]) R++;
    runsTable.push([j + 1, vals[j], vals[j] !== vals[j - 1] ? "new run" : "same run"]);
  }
  const E_R = (2 * n1 * n0) / n + 1;
  const varR = (2 * n1 * n0 * (2 * n1 * n0 - n)) / (n * n * (n - 1));
  const Z = (R - E_R) / Math.sqrt(varR);
  const p_value = 2 * (1 - normalCDF(Math.abs(Z)));
  const alpha = 0.05;

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{The sequence is random} \\quad \\text{vs} \\quad H_1: \\text{The sequence is not random}$$` },
    { num: 2, title: "Data sequence", table: { columns: ["Position", "Value", "Note"], data: runsTable.slice(0, 30) }, csv_data: toCsv(["Position", "Value", "Note"], runsTable), csv_filename: "runs_data.csv" },
    { num: 3, title: "Count categories", formula: `$$n_1 = ${n1}, \\quad n_0 = ${n0}, \\quad N = ${n}$$` },
    { num: 4, title: "Number of runs", formula: `$$R = ${R}$$` },
    { num: 5, title: "Expected runs", formula: `$$E(R) = ${fmt(E_R)}$$` },
    { num: 6, title: "Variance of runs", formula: `$$\\text{Var}(R) = ${fmt(varR)}$$` },
    { num: 7, title: "Z-statistic", formula: `$$Z = ${fmt(Z)}$$` },
    { num: 8, title: "p-value", formula: `$$p = ${fmt6(p_value)}$$` },
    { num: 9, title: "Decision", formula: p_value < alpha ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The sequence is not random.` : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. No evidence against randomness.` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [
    ["N", n], ["n₁ (ones)", n1], ["n₀ (zeros)", n0], ["R (runs)", R],
    ["E(R)", fmt(E_R)], ["Var(R)", fmt(varR)], ["Z", fmt(Z)], ["p-value", fmt6(p_value)],
  ];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "runs_test_results.csv" };
}

/* ------------------------------------------------------------------ */
/* McNemar's test — x1 = variable 1, x2 = variable 2 (both 0/1)        */
/* ------------------------------------------------------------------ */
export function computeMcNemar(i: Record<string, string>): ProduceResult {
  const before = parseNums(i.x1 ?? "").map(Math.round);
  const after = parseNums(i.x2 ?? "").map(Math.round);
  requireSample(before, 2, "Variable 1");
  requireEqualLength(before, after);
  let a = 0;
  let b = 0;
  let c = 0;
  let d = 0;
  for (let j = 0; j < before.length; j++) {
    if (before[j] === 1 && after[j] === 1) a++;
    else if (before[j] === 1 && after[j] === 0) b++;
    else if (before[j] === 0 && after[j] === 1) c++;
    else d++;
  }
  const chi2 = ((b - c) * (b - c)) / (b + c);
  const p_value = 1 - chi2CDF(chi2, 1);
  const alpha = 0.05;
  const n = before.length;

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{Marginal homogeneity (b = c)} \\quad \\text{vs} \\quad H_1: b \\neq c$$` },
    { num: 2, title: "Build the 2×2 table", table: { columns: ["", "After = 1", "After = 0"], data: [["Before = 1", a, b], ["Before = 0", c, d]] } },
    { num: 3, title: "Discordant pairs", formula: `$$b = ${b}, \\quad c = ${c}$$` },
    { num: 4, title: "McNemar's chi-square", formula: `$$\\chi^2 = \\frac{(${b} - ${c})^2}{${b} + ${c}} = ${fmt(chi2)}$$` },
    { num: 5, title: "Degrees of freedom", formula: `$$df = 1$$` },
    { num: 6, title: "p-value", formula: `$$p = P(\\chi^2_1 > ${fmt(chi2)}) = ${fmt6(p_value)}$$` },
    { num: 7, title: "Decision", formula: p_value < alpha ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The proportions differ significantly.` : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. No significant difference in proportions.` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [
    ["n", n], ["a (both 1)", a], ["b (1→0)", b], ["c (0→1)", c], ["d (both 0)", d],
    ["χ²", fmt(chi2)], ["df", 1], ["p-value", fmt6(p_value)],
  ];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "mcnemar_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Cochran's Q — rows = "subject1: cond1,cond2,…; subject2: …"         */
/* ------------------------------------------------------------------ */
export function computeCochranQ(i: Record<string, string>): ProduceResult {
  const rows = (i.rows ?? "")
    .split(";")
    .map((r) => parseNums(r))
    .filter((r) => r.length > 0);
  if (rows.length < 2) throw new Error("Need at least 2 subjects (rows).");
  const n = rows.length;
  const k = rows[0].length;
  const Tj: number[] = Array(k).fill(0);
  let G = 0;
  for (let j = 0; j < k; j++) {
    for (let r = 0; r < n; r++) {
      Tj[j] += rows[r][j];
      G += rows[r][j];
    }
  }
  const sumTj2 = Tj.reduce((s, t) => s + t * t, 0);
  const Q = ((k - 1) * (k * sumTj2 - G * G)) / (k * G - sumTj2);
  const df = k - 1;
  const p_value = 1 - chi2CDF(Q, df);
  const alpha = 0.05;

  const dataTable: (string | number)[][] = rows.map((r, j) => [`Subject ${j + 1}`, ...r.map(String)]);

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: p_1 = p_2 = \\cdots = p_k \\quad \\text{vs} \\quad H_1: \\text{At least one } p_j \\text{ differs}$$` },
    { num: 2, title: "Data matrix", table: { columns: ["Subject", ...Array.from({ length: k }, (_, j) => `Cond ${j + 1}`)], data: dataTable.slice(0, 20) } },
    { num: 3, title: "Column sums", table: { columns: Array.from({ length: k }, (_, j) => `T${j + 1}`), data: [["", ...Tj.map((t) => f(t, 0))]] } },
    { num: 4, title: "Grand total", formula: `$$G = \\sum T_j = ${G}$$` },
    { num: 5, title: "Cochran's Q", formula: `$$Q = \\frac{(${k - 1})\\left[${k} \\times ${f(sumTj2)} - ${G}^2\\right]}{${k} \\times ${G} - ${f(sumTj2)}} = ${fmt(Q)}$$` },
    { num: 6, title: "Degrees of freedom", formula: `$$df = k - 1 = ${df}$$` },
    { num: 7, title: "p-value", formula: `$$p = P(\\chi^2_{${df}} > ${fmt(Q)}) = ${fmt6(p_value)}$$` },
    { num: 8, title: "Decision", formula: p_value < alpha ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The proportions differ across conditions.` : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. No significant difference.` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [
    ["k (conditions)", k], ["n (subjects)", n], ["G", G],
    ["Q", fmt(Q)], ["df", df], ["p-value", fmt6(p_value)],
  ];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "cochran_q_results.csv" };
}
