// Second batch of pure step-by-step solvers (unification, extended coverage).
// Ported from `SolvedExamplesPage.svelte` closures; each takes flat CSV inputs.
import {
  parseNums,
  fmt,
  fmt6,
  f,
  toCsv,
  rankdata,
  tCDF,
  normalCDF,
  chi2CDF,
  fCDF,
} from "../math";
import type { ProduceResult } from "./types";
import { mean, sd, parseGroups, requireSample, requireEqualLength } from "./util";

/* ------------------------------------------------------------------ */
/* One-sample Wilcoxon signed-rank test                                */
/* ------------------------------------------------------------------ */
export function computeOneSampleWilcoxon(i: Record<string, string>): ProduceResult {
  const vals = parseNums(i.x ?? "");
  requireSample(vals, 2, "Sample");
  const theta0 = Number(i.mu ?? 0);
  const diffs = vals.map((v) => v - theta0);
  const nonZero = diffs.filter((d) => d !== 0);
  const n = nonZero.length;
  const absDiffs = nonZero.map(Math.abs);
  const ranks = rankdata(absDiffs);
  const signedRanks = ranks.map((r, k) => r * Math.sign(nonZero[k]));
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
  const alpha = 0.05;

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\theta = ${theta0} \\quad \\text{vs} \\quad H_1: \\theta \\neq ${theta0}$$` },
    {
      num: 2, title: "Compute deviations and absolute deviations",
      table: {
        columns: ["Observation", "Value", "dᵢ = Xᵢ − θ₀", "|dᵢ|"],
        data: vals.map((v, k) => [k + 1, f(v, 1), `${v - theta0 >= 0 ? "+" : ""}${f(v - theta0, 2)}`, f(Math.abs(v - theta0), 2)]),
      },
      csv_data: toCsv(["Observation", "Value", "dᵢ", "|dᵢ|"], vals.map((v, k) => [k + 1, f(v, 1), f(v - theta0, 2), f(Math.abs(v - theta0), 2)])),
      csv_filename: "wilcoxon_deviations.csv",
    },
    {
      num: 3, title: "Rank the absolute deviations (ignoring zeros)",
      table: {
        columns: ["|dᵢ|", "Rank", "Sign", "Signed Rank"],
        data: nonZero.map((_, k) => [f(absDiffs[k], 2), f(ranks[k], 1), signedRanks[k] > 0 ? "+ve" : "-ve", `${signedRanks[k] >= 0 ? "+" : ""}${f(signedRanks[k], 1)}`]),
      },
      csv_data: toCsv(["|dᵢ|", "Rank", "Sign", "Signed Rank"], nonZero.map((_, k) => [f(absDiffs[k], 2), f(ranks[k], 1), signedRanks[k] > 0 ? "+ve" : "-ve", f(signedRanks[k], 1)])),
      csv_filename: "wilcoxon_ranks.csv",
    },
    { num: 4, title: "Sum the signed ranks", formula: `$$W^+ = ${f(W_plus, 1)}, \\quad W^- = ${f(W_minus, 1)}$$` },
    { num: 4, title: "W statistic", formula: `$$W = \\min(W^+, W^-) = ${f(W_stat, 1)}$$` },
    { num: 5, title: "Mean and SD of W", formula: `$$\\mu_W = ${f(mu_W, 2)}, \\quad \\sigma_W = ${fmt(sigma_W)}$$` },
    { num: 5, title: "z-statistic and p-value", formula: `$$z = \\frac{${f(W_stat, 1)} - ${f(mu_W, 2)}}{${fmt(sigma_W)}} = ${fmt(z_stat)}, \\quad p = ${fmt6(p_value)}$$` },
    {
      num: 6, title: "Decision",
      formula: p_value < alpha
        ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The median differs significantly from ${theta0}.`
        : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. The median does not differ significantly from ${theta0}.`,
    },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [
    ["n (non-zero)", n], ["W⁺", f(W_plus, 1)], ["W⁻", f(W_minus, 1)],
    ["W", f(W_stat, 1)], ["μ_W", f(mu_W, 2)], ["σ_W", fmt(sigma_W)],
    ["z", fmt(z_stat)], ["p-value", fmt6(p_value)],
  ];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "wilcoxon_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Yuen's trimmed t-test                                               */
/* ------------------------------------------------------------------ */
export function computeYuen(i: Record<string, string>): ProduceResult {
  const gamma = Number(i.trim ?? 0.2);
  const v1 = parseNums(i.x1 ?? "").sort((a, b) => a - b);
  const v2 = parseNums(i.x2 ?? "").sort((a, b) => a - b);
  requireSample(v1, 4, "Group 1");
  requireSample(v2, 4, "Group 2");

  const n1 = v1.length;
  const n2 = v2.length;
  const g1 = Math.floor(n1 * gamma);
  const g2 = Math.floor(n2 * gamma);
  const h1 = n1 - 2 * g1;
  const h2 = n2 - 2 * g2;

  const trim1 = v1.slice(g1, n1 - g1);
  const trim2 = v2.slice(g2, n2 - g2);
  const mt1 = mean(trim1);
  const mt2 = mean(trim2);

  const w1 = [...Array(g1).fill(v1[g1]), ...trim1, ...Array(g1).fill(v1[n1 - g1 - 1])];
  const w2 = [...Array(g2).fill(v2[g2]), ...trim2, ...Array(g2).fill(v2[n2 - g2 - 1])];
  const meanW1 = mean(w1);
  const meanW2 = mean(w2);
  const sw1_2 = w1.reduce((a, b) => a + (b - meanW1) ** 2, 0) / (w1.length - 1);
  const sw2_2 = w2.reduce((a, b) => a + (b - meanW2) ** 2, 0) / (w2.length - 1);

  const denom = Math.sqrt(((n1 - 1) * sw1_2) / (h1 * (h1 - 1)) + ((n2 - 1) * sw2_2) / (h2 * (h2 - 1)));
  const t_y = (mt1 - mt2) / denom;
  const num_df = (((n1 - 1) * sw1_2) / (h1 * (h1 - 1)) + ((n2 - 1) * sw2_2) / (h2 * (h2 - 1))) ** 2;
  const denom_df =
    (((n1 - 1) * sw1_2) / (h1 * (h1 - 1))) ** 2 / (h1 - 1) +
    (((n2 - 1) * sw2_2) / (h2 * (h2 - 1))) ** 2 / (h2 - 1);
  const df_y = num_df / denom_df;
  const p_value = 2 * (1 - tCDF(Math.abs(t_y), df_y));
  const alpha = 0.05;

  const makeTrimTable = (vals: number[], g: number, n: number) =>
    vals.map((x, k) => [k + 1, f(x, 2), k < g || k >= n - g ? "trimmed" : "kept"]);

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\mu_{t1} = \\mu_{t2} \\quad \\text{vs} \\quad H_1: \\mu_{t1} \\neq \\mu_{t2}$$` },
    { num: 1, title: "Trimming proportion", subresult: `Trimming proportion $\\gamma = ${gamma.toFixed(2)}$` },
    { num: 2, title: "Trim limits", formula: `$$g_1 = ${g1}, \\quad g_2 = ${g2}, \\quad h_1 = ${h1}, \\quad h_2 = ${h2}$$` },
    {
      num: 3, title: "Sorted Group 1 with trimming markers",
      table: { columns: ["Rank", "Value", "Status"], data: makeTrimTable(v1, g1, n1) },
    },
    {
      num: 3, title: "Sorted Group 2 with trimming markers",
      table: { columns: ["Rank", "Value", "Status"], data: makeTrimTable(v2, g2, n2) },
    },
    { num: 4, title: "Trimmed means", formula: `$$\\bar{X}_{t1} = ${fmt(mt1)}, \\quad \\bar{X}_{t2} = ${fmt(mt2)}$$` },
    { num: 5, title: "Winsorized variances", formula: `$$s_{w1}^2 = ${fmt(sw1_2)}, \\quad s_{w2}^2 = ${fmt(sw2_2)}$$` },
    { num: 6, title: "Yuen's test statistic", formula: `$$t_y = \\frac{${fmt(mt1)} - ${fmt(mt2)}}{${fmt(denom)}} = ${fmt(t_y)}$$` },
    { num: 7, title: "Degrees of freedom", formula: `$$\\nu = ${fmt(df_y, 2)}$$` },
    { num: 8, title: "p-value", formula: `$$p = 2 \\times P(T_{${fmt(df_y, 2)}} > |${fmt(t_y)}|) = ${fmt6(p_value)}$$` },
    {
      num: 9, title: "Decision",
      formula: p_value < alpha
        ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The trimmed group means differ significantly.`
        : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. The trimmed group means are not significantly different.`,
    },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [
    ["n₁, n₂", `${n1}, ${n2}`], ["g₁, g₂", `${g1}, ${g2}`], ["h₁, h₂", `${h1}, ${h2}`],
    ["Trimmed mean₁", fmt(mt1)], ["Trimmed mean₂", fmt(mt2)],
    ["Winsorized var₁", fmt(sw1_2)], ["Winsorized var₂", fmt(sw2_2)],
    ["t_y", fmt(t_y)], ["df", fmt(df_y, 2)], ["p-value", fmt6(p_value)],
  ];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "yuen_ttest_results.csv" };
}

/* ------------------------------------------------------------------ */
/* F-test for two variances                                            */
/* ------------------------------------------------------------------ */
export function computeFTest(i: Record<string, string>): ProduceResult {
  const v1 = parseNums(i.x1 ?? "");
  const v2 = parseNums(i.x2 ?? "");
  requireSample(v1, 2, "Group 1");
  requireSample(v2, 2, "Group 2");
  const n1 = v1.length;
  const n2 = v2.length;
  const s1 = sd(v1);
  const s2 = sd(v2);
  let fStat: number;
  let df1: number;
  let df2: number;
  if (s1 >= s2) {
    fStat = (s1 * s1) / (s2 * s2);
    df1 = n1 - 1;
    df2 = n2 - 1;
  } else {
    fStat = (s2 * s2) / (s1 * s1);
    df1 = n2 - 1;
    df2 = n1 - 1;
  }
  const p_value = 2 * (1 - fCDF(fStat, df1, df2));
  const alpha = 0.05;

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\sigma_1^2 = \\sigma_2^2 \\quad \\text{vs} \\quad H_1: \\sigma_1^2 \\neq \\sigma_2^2$$` },
    { num: 2, title: "Compute the F-statistic", formula: `$$F = \\frac{s_1^2}{s_2^2} = \\frac{${f(s1)}^2}{${f(s2)}^2} = ${fmt(fStat)}$$` },
    { num: 3, title: "Degrees of freedom", formula: `$$df_1 = ${df1}, \\quad df_2 = ${df2}$$` },
    { num: 4, title: "Find the p-value", formula: `$$p = 2 \\times (1 - F_{${df1},${df2}}(${fmt(fStat)})) = ${fmt6(p_value)}$$` },
    {
      num: 5, title: "Decision",
      formula: p_value < alpha
        ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The population variances differ significantly.`
        : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. No significant difference in variances.`,
    },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [
    ["n₁", n1], ["s₁", f(s1)], ["n₂", n2], ["s₂", f(s2)],
    ["F", fmt(fStat)], ["df₁", df1], ["df₂", df2], ["p-value", fmt6(p_value)],
  ];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "ftest_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Brunner-Munzel test                                                 */
/* ------------------------------------------------------------------ */
export function computeBrunnerMunzel(i: Record<string, string>): ProduceResult {
  const v1 = parseNums(i.x1 ?? "");
  const v2 = parseNums(i.x2 ?? "");
  requireSample(v1, 3, "Group 1");
  requireSample(v2, 3, "Group 2");
  const n1 = v1.length;
  const n2 = v2.length;
  let S = 0;
  for (let a = 0; a < n1; a++) {
    for (let b = 0; b < n2; b++) {
      if (v1[a] > v2[b]) S += 1;
      else if (v1[a] < v2[b]) S -= 1;
    }
  }
  const N = n1 * n2;
  const S_scaled = S / N;
  const combined = [...v1, ...v2];
  const cRanks = rankdata(combined);
  let T1 = 0;
  const seen1 = new Set<number>();
  for (let a = 0; a < n1; a++) {
    const u = v1[a];
    if (!seen1.has(u)) {
      seen1.add(u);
      const t = combined.filter((v) => v === u).length;
      if (t > 1) T1 += t * (t - 1) * (t + 1);
    }
  }
  let T2 = 0;
  const seen2 = new Set<number>();
  for (let b = 0; b < n2; b++) {
    const u = v2[b];
    if (!seen2.has(u)) {
      seen2.add(u);
      const t = combined.filter((v) => v === u).length;
      if (t > 1) T2 += t * (t - 1) * (t + 1);
    }
  }
  void cRanks;
  const varS = ((n1 * n2) / (N * (N - 1))) * ((N + 1) / 12 - T1 / (12 * N * (N - 1)) - T2 / (12 * N * (N - 1)));
  const se = Math.sqrt(Math.max(varS, 1e-15));
  const z = (S_scaled - 0) / se;
  const p_value = 2 * (1 - normalCDF(Math.abs(z)));
  const alpha = 0.05;

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: P(X > Y) = 0.5 \\quad \\text{vs} \\quad H_1: P(X > Y) \\neq 0.5$$` },
    { num: 2, title: "Data summary", table: { columns: ["Group", "n", "Values"], data: [["Group 1", n1, v1.join(", ")], ["Group 2", n2, v2.join(", ")]] } },
    { num: 3, title: "Pairwise comparison statistic", formula: `$$S = \\sum_{i,j} \\text{sign}(x_i - y_j) = ${f(S, 1)}$$` },
    { num: 4, title: "Scale S", formula: `$$\\hat{S} = \\frac{S}{n_1 n_2} = ${fmt(S_scaled)}$$` },
    { num: 5, title: "Variance of S", formula: `$$\\text{Var}(\\hat{S}) = ${fmt(varS)}$$` },
    { num: 6, title: "z-statistic and p-value", formula: `$$z = ${fmt(z)}, \\quad p = ${fmt6(p_value)}$$` },
    {
      num: 7, title: "Decision",
      formula: p_value < alpha
        ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The distributions differ.`
        : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. No significant difference.`,
    },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [
    ["n₁", n1], ["n₂", n2], ["S", f(S, 1)], ["Ŝ", fmt(S_scaled)],
    ["Var(Ŝ)", fmt(varS)], ["z", fmt(z)], ["p-value", fmt6(p_value)],
  ];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "brunner_munzel_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Two-sample Kolmogorov-Smirnov test                                  */
/* ------------------------------------------------------------------ */
export function computeTwoSampleKS(i: Record<string, string>): ProduceResult {
  const v1 = parseNums(i.x1 ?? "");
  const v2 = parseNums(i.x2 ?? "");
  requireSample(v1, 2, "Group 1");
  requireSample(v2, 2, "Group 2");
  const n1 = v1.length;
  const n2 = v2.length;
  const s1 = [...v1].sort((a, b) => a - b);
  const s2 = [...v2].sort((a, b) => a - b);
  const allVals = [...new Set([...s1, ...s2])].sort((a, b) => a - b);
  let maxD = 0;
  const ecdfTable: (string | number)[][] = [];
  for (const x of allVals) {
    const f1 = s1.filter((v) => v <= x).length / n1;
    const f2 = s2.filter((v) => v <= x).length / n2;
    const diff = Math.abs(f1 - f2);
    if (diff > maxD) maxD = diff;
    ecdfTable.push([f(x, 2), f(f1, 4), f(f2, 4), f(diff, 4)]);
  }
  const D = maxD;
  const z = D * Math.sqrt((n1 * n2) / (n1 + n2));
  const p_value = 2 * Math.exp(-2 * z * z);
  const alpha = 0.05;

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: F_1(x) = F_2(x) \\quad \\text{vs} \\quad H_1: F_1(x) \\neq F_2(x) \\text{ for some } x$$` },
    { num: 2, title: "Sorted data", table: { columns: ["Group 1 (sorted)", "Group 2 (sorted)"], data: Array.from({ length: Math.max(s1.length, s2.length) }, (_, k) => [k < s1.length ? f(s1[k], 1) : "", k < s2.length ? f(s2[k], 1) : ""]) } },
    { num: 3, title: "Empirical CDF computation", table: { columns: ["x", "F₁(x)", "F₂(x)", "|F₁(x) − F₂(x)|"], data: ecdfTable.slice(0, 20) }, csv_data: toCsv(["x", "F₁(x)", "F₂(x)", "|F₁(x) − F₂(x)|"], ecdfTable), csv_filename: "ks_ecdf.csv" },
    { num: 4, title: "Kolmogorov-Smirnov statistic", formula: `$$D = \\max_x |F_1(x) - F_2(x)| = ${fmt(D)}$$` },
    { num: 5, title: "z-statistic (asymptotic)", formula: `$$z = D \\sqrt{\\frac{n_1 n_2}{n_1 + n_2}} = ${fmt(z)}$$` },
    { num: 6, title: "p-value (asymptotic)", formula: `$$p \\approx 2 e^{-2z^2} = ${fmt6(p_value)}$$` },
    {
      num: 7, title: "Decision",
      formula: p_value < alpha
        ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The samples come from different distributions.`
        : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. No evidence of different distributions.`,
    },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [["n₁", n1], ["n₂", n2], ["D", fmt(D)], ["z", fmt(z)], ["p-value", fmt6(p_value)]];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "ks_test_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Equivalence test (TOST)                                             */
/* ------------------------------------------------------------------ */
export function computeTOST(i: Record<string, string>): ProduceResult {
  const v1 = parseNums(i.x1 ?? "");
  const v2 = parseNums(i.x2 ?? "");
  requireSample(v1, 3, "Group 1");
  requireSample(v2, 3, "Group 2");
  const n1 = v1.length;
  const n2 = v2.length;
  const mean1 = mean(v1);
  const mean2 = mean(v2);
  const s1 = sd(v1);
  const s2 = sd(v2);
  const delta = Number(i.delta ?? 1);
  const diff = mean1 - mean2;
  const se = Math.sqrt((s1 * s1) / n1 + (s2 * s2) / n2);
  const t1 = (diff - delta) / se;
  const t2 = (diff + delta) / se;
  const num_df = ((s1 * s1) / n1 + (s2 * s2) / n2) ** 2;
  const denom_df = ((s1 * s1) / n1) ** 2 / (n1 - 1) + ((s2 * s2) / n2) ** 2 / (n2 - 1);
  const df = num_df / denom_df;
  const p1 = tCDF(t1, df);
  const p2 = 1 - tCDF(t2, df);
  const p_TOST = Math.max(p1, p2);
  const alpha = 0.05;

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: |\\mu_1 - \\mu_2| \\geq \\delta \\quad \\text{vs} \\quad H_1: |\\mu_1 - \\mu_2| < \\delta$$` },
    { num: 1, title: "Equivalence margin", subresult: `$$\\delta = ${delta}$$` },
    { num: 2, title: "Summary statistics", table: { columns: ["", "Group 1", "Group 2"], data: [["n", n1, n2], ["Mean", f(mean1, 4), f(mean2, 4)], ["SD", f(s1, 4), f(s2, 4)]] } },
    { num: 3, title: "Difference in means", formula: `$$\\bar{x}_1 - \\bar{x}_2 = ${fmt(diff)}$$` },
    { num: 4, title: "Standard error", formula: `$$SE = ${fmt(se)}$$` },
    { num: 5, title: "Lower and upper bound tests", formula: `$$t_1 = ${fmt(t1)}, \\quad t_2 = ${fmt(t2)}, \\quad df = ${fmt(df, 2)}$$` },
    { num: 6, title: "TOST p-value", formula: `$$p_{\\text{TOST}} = \\max(p_1, p_2) = \\max(${fmt6(p1)}, ${fmt6(p2)}) = ${fmt6(p_TOST)}$$` },
    {
      num: 7, title: "Decision",
      formula: p_TOST < alpha
        ? `$p_{\\text{TOST}} = ${fmt6(p_TOST)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The groups are equivalent (within \\pm${delta}).`
        : `$p_{\\text{TOST}} = ${fmt6(p_TOST)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. Cannot conclude equivalence.`,
    },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [
    ["n₁", n1], ["n₂", n2], ["x̄₁", f(mean1, 4)], ["x̄₂", f(mean2, 4)],
    ["s₁", f(s1, 4)], ["s₂", f(s2, 4)], ["δ", delta],
    ["diff", fmt(diff)], ["SE", fmt(se)], ["df", fmt(df, 2)],
    ["p₁", fmt6(p1)], ["p₂", fmt6(p2)], ["p_TOST", fmt6(p_TOST)],
  ];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "tost_results.csv" };
}

/* ------------------------------------------------------------------ */
/* One-way Welch ANOVA                                                 */
/* ------------------------------------------------------------------ */
export function computeWelchAnova(i: Record<string, string>): ProduceResult {
  const groups = parseGroups(i.groups ?? "");
  const valid = groups.filter((g) => g.length > 1);
  if (valid.length < 2) throw new Error("Need at least 2 groups with 2+ values each.");
  const n = valid.map((g) => g.length);
  const means = valid.map(mean);
  const vars = valid.map((g, k) => g.reduce((a, b) => a + (b - means[k]) ** 2, 0) / (g.length - 1));
  const weights = vars.map((v, k) => n[k] / v);
  const W_total = weights.reduce((a, b) => a + b, 0);
  const weightedMean = weights.reduce((s, w, k) => s + w * means[k], 0) / W_total;
  const num = weights.reduce((s, w, k) => s + w * (means[k] - weightedMean) ** 2, 0) / (valid.length - 1);
  let denomSum = 0;
  for (let k = 0; k < valid.length; k++) denomSum += (1 - weights[k] / W_total) ** 2 / (n[k] - 1);
  const denom = 1 + ((2 * (valid.length - 2)) / (valid.length ** 2 - 1)) * denomSum;
  const W_stat = num / denom;
  const df1 = valid.length - 1;
  let numDf2 = 0;
  for (let k = 0; k < valid.length; k++) numDf2 += (1 - weights[k] / W_total) ** 2 / (n[k] - 1);
  const df2 = (valid.length ** 2 - 1) / (3 * numDf2);
  const p_value = 1 - fCDF(W_stat, df1, df2);
  const alpha = 0.05;

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\mu_1 = \\mu_2 = \\cdots = \\mu_k \\quad \\text{vs} \\quad H_1: \\text{At least one mean differs}$$` },
    { num: 2, title: "Group statistics", table: { columns: ["Group", "n", "Mean", "Variance", "Weight"], data: valid.map((_, k) => [`Group ${k + 1}`, n[k], f(means[k], 4), f(vars[k], 4), f(weights[k], 4)]) } },
    { num: 3, title: "Weighted grand mean", formula: `$$\\bar{x}_w = ${fmt(weightedMean)}$$` },
    { num: 4, title: "Welch's W statistic", formula: `$$W = ${fmt(W_stat)}$$` },
    { num: 5, title: "Degrees of freedom", formula: `$$df_1 = ${df1}, \\quad df_2 = ${fmt(df2, 2)}$$` },
    { num: 6, title: "p-value", formula: `$$p = P(F_{${df1},${fmt(df2, 2)}} > ${fmt(W_stat)}) = ${fmt6(p_value)}$$` },
    {
      num: 7, title: "Decision",
      formula: p_value < alpha
        ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$.`
        : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$.`,
    },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [["k", valid.length], ["W", fmt(W_stat)], ["df₁", df1], ["df₂", fmt(df2, 2)], ["p-value", fmt6(p_value)]];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "welch_anova_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Mood's median test                                                  */
/* ------------------------------------------------------------------ */
export function computeMoodMedian(i: Record<string, string>): ProduceResult {
  const valid = parseGroups(i.groups ?? "");
  if (valid.length < 2) throw new Error("Need at least 2 groups.");
  const all = valid.flat();
  const sorted = [...all].sort((a, b) => a - b);
  const N = sorted.length;
  const grandMedian = N % 2 !== 0 ? sorted[Math.floor(N / 2)] : (sorted[N / 2 - 1] + sorted[N / 2]) / 2;
  const table: number[][] = valid.map((g) => [g.filter((v) => v > grandMedian).length, g.filter((v) => v <= grandMedian).length]);
  const rowTotals = table.map((r) => r[0] + r[1]);
  const colTotals = [table.reduce((s, r) => s + r[0], 0), table.reduce((s, r) => s + r[1], 0)];
  const grandTotal = rowTotals.reduce((a, b) => a + b, 0);
  let chi2 = 0;
  const cellData: (string | number)[][] = [];
  for (let a = 0; a < valid.length; a++) {
    for (let b = 0; b < 2; b++) {
      const expected = (rowTotals[a] * colTotals[b]) / grandTotal;
      if (expected > 0) chi2 += (table[a][b] - expected) ** 2 / expected;
      cellData.push([`Group ${a + 1}, ${b === 0 ? "Above" : "Below"}`, table[a][b], f(expected, 2)]);
    }
  }
  const df = valid.length - 1;
  const p_value = 1 - chi2CDF(chi2, df);
  const alpha = 0.05;

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{All group medians are equal} \\quad \\text{vs} \\quad H_1: \\text{At least one differs}$$` },
    { num: 2, title: "Grand median", formula: `$$N = ${N}, \\quad \\text{Grand Median} = ${fmt(grandMedian)}$$` },
    { num: 3, title: "2 × k contingency table", table: { columns: ["Group", "Above", "Below"], data: cellData } },
    { num: 4, title: "Chi-square statistic", formula: `$$\\chi^2 = \\sum \\frac{(O - E)^2}{E} = ${fmt(chi2)}$$` },
    { num: 5, title: "Degrees of freedom", formula: `$$df = k - 1 = ${df}$$` },
    { num: 6, title: "p-value", formula: `$$p = P(\\chi^2_{${df}} > ${fmt(chi2)}) = ${fmt6(p_value)}$$` },
    { num: 7, title: "Decision", formula: p_value < alpha ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$.` : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$.` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [["k", valid.length], ["N", N], ["Grand Median", fmt(grandMedian)], ["χ²", fmt(chi2)], ["df", df], ["p-value", fmt6(p_value)]];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "mood_median_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Jonckheere-Terpstra test                                            */
/* ------------------------------------------------------------------ */
export function computeJonckheereTerpstra(i: Record<string, string>): ProduceResult {
  const valid = parseGroups(i.groups ?? "");
  if (valid.length < 2) throw new Error("Need at least 2 groups.");
  const N = valid.reduce((s, g) => s + g.length, 0);
  let JT = 0;
  const pairTable: (string | number)[][] = [];
  for (let a = 0; a < valid.length; a++) {
    for (let b = a + 1; b < valid.length; b++) {
      let Tij = 0;
      for (const xi of valid[a]) for (const xj of valid[b]) if (xi > xj) Tij++;
      JT += Tij;
      pairTable.push([`Group ${a + 1} vs ${b + 1}`, valid[a].length, valid[b].length, Tij]);
    }
  }
  const E_JT = (N * (N - 1)) / 4;
  const V_JT = (N * N * (N + 1)) / 72;
  const Z = V_JT > 0 ? (JT - E_JT) / Math.sqrt(V_JT) : 0;
  const p_value = 2 * (1 - normalCDF(Math.abs(Z)));
  const alpha = 0.05;

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{The groups are stochastically equal} \\quad \\text{vs} \\quad H_1: \\text{Ordered alternatives}$$` },
    { num: 2, title: "Pairwise comparisons", table: { columns: ["Pair", "n_i", "n_j", "T_ij"], data: pairTable } },
    { num: 3, title: "JT statistic", formula: `$$JT = ${JT}$$` },
    { num: 4, title: "Expected value", formula: `$$E(JT) = \\frac{N(N-1)}{4} = ${fmt(E_JT)}$$` },
    { num: 5, title: "Variance", formula: `$$Var(JT) = \\frac{N^2(N+1)}{72} = ${fmt(V_JT)}$$` },
    { num: 6, title: "Z-statistic", formula: `$$Z = \\frac{${JT} - ${fmt(E_JT)}}{${fmt(Math.sqrt(V_JT))}} = ${fmt(Z)}$$` },
    { num: 7, title: "p-value", formula: `$$p = 2 \\times P(Z > |${fmt(Z)}|) = ${fmt6(p_value)}$$` },
    { num: 8, title: "Decision", formula: p_value < alpha ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$.` : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$.` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [["k", valid.length], ["N", N], ["JT", JT], ["Z", fmt(Z)], ["p-value", fmt6(p_value)]];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "jonckheere_terpstra_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Pearson correlation                                                 */
/* ------------------------------------------------------------------ */
export function computePearsonCorr(i: Record<string, string>): ProduceResult {
  const xs = parseNums(i.x1 ?? "");
  const ys = parseNums(i.x2 ?? "");
  requireSample(xs, 3, "Variable X");
  requireEqualLength(xs, ys);
  const n = xs.length;
  const xMean = mean(xs);
  const yMean = mean(ys);
  let num = 0;
  let denomX = 0;
  let denomY = 0;
  const rows: (string | number)[][] = [];
  for (let k = 0; k < n; k++) {
    const dx = xs[k] - xMean;
    const dy = ys[k] - yMean;
    num += dx * dy;
    denomX += dx * dx;
    denomY += dy * dy;
    rows.push([k + 1, f(xs[k], 2), f(ys[k], 2), f(dx, 4), f(dy, 4), f(dx * dy, 4), f(dx * dx, 4), f(dy * dy, 4)]);
  }
  const r = num / Math.sqrt(denomX * denomY);
  const t_stat = r * Math.sqrt((n - 2) / (1 - r * r));
  const df = n - 2;
  const p_value = 2 * (1 - tCDF(Math.abs(t_stat), df));
  const alpha = 0.05;

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\rho = 0 \\quad \\text{vs} \\quad H_1: \\rho \\neq 0$$` },
    { num: 2, title: "Compute deviations and products", table: { columns: ["i", "x_i", "y_i", "x_i−x̄", "y_i−ȳ", "(x_i−x̄)(y_i−ȳ)", "(x_i−x̄)²", "(y_i−ȳ)²"], data: rows.slice(0, 15) }, csv_data: toCsv(["i", "x_i", "y_i", "x_i−x̄", "y_i−ȳ", "(x_i−x̄)(y_i−ȳ)", "(x_i−x̄)²", "(y_i−ȳ)²"], rows), csv_filename: "pearson_data.csv" },
    { num: 3, title: "Means", formula: `$$\\bar{x} = ${fmt(xMean)}, \\quad \\bar{y} = ${fmt(yMean)}$$` },
    { num: 4, title: "Correlation coefficient", formula: `$$r = \\frac{${f(num, 4)}}{\\sqrt{${f(denomX, 4)} \\times ${f(denomY, 4)}}} = ${fmt(r)}$$` },
    { num: 5, title: "t-statistic", formula: `$$t = ${fmt(t_stat)}$$` },
    { num: 6, title: "Degrees of freedom", formula: `$$df = n - 2 = ${df}$$` },
    { num: 7, title: "p-value", formula: `$$p = 2 \\times P(T_{${df}} > |${fmt(t_stat)}|) = ${fmt6(p_value)}$$` },
    { num: 8, title: "Decision", formula: p_value < alpha ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. There is a significant linear correlation.` : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. No significant correlation.` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [["n", n], ["r", fmt(r)], ["t", fmt(t_stat)], ["df", df], ["p-value", fmt6(p_value)]];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "pearson_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Spearman rank correlation                                           */
/* ------------------------------------------------------------------ */
export function computeSpearmanCorr(i: Record<string, string>): ProduceResult {
  const xs = parseNums(i.x1 ?? "");
  const ys = parseNums(i.x2 ?? "");
  requireSample(xs, 3, "Variable X");
  requireEqualLength(xs, ys);
  const n = xs.length;
  const ranksX = rankdata(xs);
  const ranksY = rankdata(ys);
  let sumD2 = 0;
  const rows: (string | number)[][] = [];
  for (let k = 0; k < n; k++) {
    const d = ranksX[k] - ranksY[k];
    sumD2 += d * d;
    rows.push([k + 1, f(xs[k], 2), f(ranksX[k], 1), f(ys[k], 2), f(ranksY[k], 1), f(d, 2), f(d * d, 2)]);
  }
  const rho = 1 - (6 * sumD2) / (n * (n * n - 1));
  const z = rho * Math.sqrt(n - 1);
  const p_value = 2 * (1 - normalCDF(Math.abs(z)));
  const alpha = 0.05;

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\rho_s = 0 \\quad \\text{vs} \\quad H_1: \\rho_s \\neq 0$$` },
    { num: 2, title: "Rank the data", table: { columns: ["i", "x_i", "Rank(x)", "y_i", "Rank(y)", "d_i", "d_i²"], data: rows.slice(0, 15) }, csv_data: toCsv(["i", "x_i", "Rank(x)", "y_i", "Rank(y)", "d_i", "d_i²"], rows), csv_filename: "spearman_ranks.csv" },
    { num: 3, title: "Sum of squared differences", formula: `$$\\sum d_i^2 = ${f(sumD2, 2)}$$` },
    { num: 4, title: "Spearman's rho", formula: `$$\\rho_s = 1 - \\frac{6 \\sum d_i^2}{n(n^2 - 1)} = ${fmt(rho)}$$` },
    { num: 5, title: "z-statistic (large sample)", formula: `$$z = \\rho_s \\sqrt{n - 1} = ${fmt(z)}$$` },
    { num: 6, title: "p-value", formula: `$$p = 2 \\times P(Z > |${fmt(z)}|) = ${fmt6(p_value)}$$` },
    { num: 7, title: "Decision", formula: p_value < alpha ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. There is a significant monotonic association.` : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. No significant monotonic association.` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [["n", n], ["ρ_s", fmt(rho)], ["z", fmt(z)], ["p-value", fmt6(p_value)]];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "spearman_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Kendall's tau-b                                                     */
/* ------------------------------------------------------------------ */
export function computeKendallTau(i: Record<string, string>): ProduceResult {
  const xs = parseNums(i.x1 ?? "");
  const ys = parseNums(i.x2 ?? "");
  requireSample(xs, 3, "Variable X");
  requireEqualLength(xs, ys);
  const n = xs.length;
  let C = 0;
  let D = 0;
  const rows: (string | number)[][] = [];
  for (let a = 0; a < n; a++) {
    for (let b = a + 1; b < n; b++) {
      const s = Math.sign(xs[a] - xs[b]) * Math.sign(ys[a] - ys[b]);
      if (s > 0) C++;
      else if (s < 0) D++;
    }
    rows.push([a + 1, f(xs[a], 2), f(ys[a], 2)]);
  }
  const n0 = (n * (n - 1)) / 2;
  const tieX: Record<number, number> = {};
  const tieY: Record<number, number> = {};
  for (const x of xs) tieX[x] = (tieX[x] || 0) + 1;
  for (const y of ys) tieY[y] = (tieY[y] || 0) + 1;
  let n1 = 0;
  for (const t of Object.values(tieX)) if (t > 1) n1 += (t * (t - 1)) / 2;
  let n2 = 0;
  for (const t of Object.values(tieY)) if (t > 1) n2 += (t * (t - 1)) / 2;
  const tau_b = (C - D) / Math.sqrt((n0 - n1) * (n0 - n2));
  const denom = Math.sqrt((n * (n - 1) * (2 * n + 5) - (n1 + n2) * 2) / 18);
  const z = denom > 0 ? (C - D) / denom : 0;
  const p_value = 2 * (1 - normalCDF(Math.abs(z)));
  const alpha = 0.05;

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\tau_b = 0 \\quad \\text{vs} \\quad H_1: \\tau_b \\neq 0$$` },
    { num: 2, title: "Data pairs", table: { columns: ["i", "x_i", "y_i"], data: rows.slice(0, 15) } },
    { num: 3, title: "Concordant and discordant pairs", formula: `$$C = ${C}, \\quad D = ${D}$$` },
    { num: 4, title: "Tie corrections", formula: `$$n_0 = ${n0}, \\quad n_1 = ${n1}, \\quad n_2 = ${n2}$$` },
    { num: 5, title: "Kendall's tau-b", formula: `$$\\tau_b = \\frac{${C} - ${D}}{\\sqrt{(${n0} - ${n1})(${n0} - ${n2})}} = ${fmt(tau_b)}$$` },
    { num: 6, title: "z-statistic", formula: `$$z = ${fmt(z)}$$` },
    { num: 7, title: "p-value", formula: `$$p = 2 \\times P(Z > |${fmt(z)}|) = ${fmt6(p_value)}$$` },
    { num: 8, title: "Decision", formula: p_value < alpha ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. There is a significant monotonic association.` : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. No significant association.` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [["n", n], ["C", C], ["D", D], ["τ_b", fmt(tau_b)], ["z", fmt(z)], ["p-value", fmt6(p_value)]];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "kendall_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Point-biserial correlation (x1 = binary group, x2 = outcome)        */
/* ------------------------------------------------------------------ */
export function computePointBiserial(i: Record<string, string>): ProduceResult {
  const g = parseNums(i.x1 ?? "");
  const v = parseNums(i.x2 ?? "");
  requireSample(g, 3, "Group");
  requireEqualLength(g, v);
  const n = g.length;
  const group0: number[] = [];
  const group1: number[] = [];
  for (let k = 0; k < n; k++) {
    if (g[k] === 0) group0.push(v[k]);
    else group1.push(v[k]);
  }
  const n0 = group0.length;
  const n1 = group1.length;
  if (n0 < 1 || n1 < 1) throw new Error("Need observations in both groups.");
  const M0 = mean(group0);
  const M1 = mean(group1);
  const allVals = [...group0, ...group1];
  const grandMean = mean(allVals);
  const S_total = Math.sqrt(allVals.reduce((s, x) => s + (x - grandMean) ** 2, 0) / (n - 1));
  const r_pb = ((M1 - M0) / S_total) * Math.sqrt((n0 * n1) / (n * n));
  const t_stat = r_pb * Math.sqrt((n - 2) / (1 - r_pb * r_pb));
  const df = n - 2;
  const p_value = 2 * (1 - tCDF(Math.abs(t_stat), df));
  const alpha = 0.05;

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\rho_{pb} = 0 \\quad \\text{vs} \\quad H_1: \\rho_{pb} \\neq 0$$` },
    { num: 2, title: "Group statistics", table: { columns: ["Group", "n", "Mean"], data: [["Group 0", n0, f(M0, 4)], ["Group 1", n1, f(M1, 4)]] } },
    { num: 3, title: "Grand mean and total SD", formula: `$$\\bar{x} = ${fmt(grandMean)}, \\quad s_{total} = ${fmt(S_total)}$$` },
    { num: 4, title: "Point-biserial correlation", formula: `$$r_{pb} = \\frac{${f(M1, 4)} - ${f(M0, 4)}}{${fmt(S_total)}} \\sqrt{\\frac{${n0} \\times ${n1}}{${n}^2}} = ${fmt(r_pb)}$$` },
    { num: 5, title: "t-statistic", formula: `$$t = ${fmt(t_stat)}$$` },
    { num: 6, title: "Degrees of freedom", formula: `$$df = ${df}$$` },
    { num: 7, title: "p-value", formula: `$$p = 2 \\times P(T_{${df}} > |${fmt(t_stat)}|) = ${fmt6(p_value)}$$` },
    { num: 8, title: "Decision", formula: p_value < alpha ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. There is a significant association.` : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. No significant association.` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [["n", n], ["n₀", n0], ["n₁", n1], ["M₀", fmt(M0)], ["M₁", fmt(M1)], ["r_pb", fmt(r_pb)], ["t", fmt(t_stat)], ["df", df], ["p-value", fmt6(p_value)]];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "point_biserial_results.csv" };
}
