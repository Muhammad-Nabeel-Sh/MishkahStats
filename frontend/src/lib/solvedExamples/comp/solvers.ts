// Pure step-by-step solvers for the common Analyze tests (unification Phase 1).
//
// Each function takes flat CSV string inputs (`Record<string, string>`) and
// returns the same `{ steps, summary }` shape the modular diagnostics use, so
// the Analyze dialog can derive them from selected dataset columns without
// re-implementing any math.  The bodies are ported verbatim from the matching
// `SolvedExamplesPage.svelte` closures.
import {
  parseNums,
  fmt,
  fmt6,
  f,
  toCsv,
  effectSizeLabel,
  rankdata,
  tCDF,
  tPPF,
  fCDF,
  chi2CDF,
  normalCDF,
  normalInvCDF,
} from "../math";
import type { ProduceResult } from "./types";

function mean(v: number[]): number {
  return v.reduce((a, b) => a + b, 0) / v.length;
}

function sd(v: number[]): number {
  const m = mean(v);
  return Math.sqrt(v.reduce((a, b) => a + (b - m) ** 2, 0) / (v.length - 1));
}

function parseGroups(raw: string): number[][] {
  if (!raw.trim()) return [];
  return raw
    .split(";")
    .map((g) => parseNums(g))
    .filter((g) => g.length > 0);
}

function requireSample(x: number[], min: number, label: string): void {
  if (x.length < min) {
    throw new Error(`${label} needs at least ${min} values (got ${x.length}).`);
  }
}

/* ------------------------------------------------------------------ */
/* One-sample t-test                                                   */
/* ------------------------------------------------------------------ */
export function computeTtest(i: Record<string, string>): ProduceResult {
  let n: number;
  let xbar: number;
  let s: number;
  const mu0 = Number(i.mu ?? 0);
  const raw = (i.x ?? "").trim();
  if (raw !== "") {
    const vals = parseNums(raw);
    requireSample(vals, 2, "Sample");
    n = vals.length;
    xbar = mean(vals);
    s = sd(vals);
  } else {
    n = Number(i.n);
    xbar = Number(i.xbar);
    s = Number(i.s);
    if (!(n >= 2) || !Number.isFinite(xbar) || !Number.isFinite(s)) {
      throw new Error("Provide raw data or summary statistics (mean, SD, n).");
    }
  }
  const df = n - 1;
  const se = s / Math.sqrt(n);
  const t_stat = (xbar - mu0) / se;
  const p_value = 2 * (1 - tCDF(Math.abs(t_stat), df));
  const cohens_d = (xbar - mu0) / s;
  const alpha = 0.05;

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\mu = ${mu0} \\quad \\text{vs} \\quad H_1: \\mu \\neq ${mu0}$$` },
    { num: 2, title: "Compute the standard error of the mean", formula: `$$SE = \\frac{s}{\\sqrt{n}} = \\frac{${f(s)}}{\\sqrt{${n}}} = ${fmt(se)}$$` },
    { num: 3, title: "Calculate the test statistic", formula: `$$t = \\frac{\\bar{x} - \\mu_0}{SE} = \\frac{${f(xbar)} - (${f(mu0)})}{${fmt(se)}} = ${fmt(t_stat)}$$` },
    { num: 4, title: "Determine the degrees of freedom", formula: `$$df = n - 1 = ${n} - 1 = ${df}$$` },
    { num: 5, title: "Find the p-value", formula: `$$p = 2 \\times P(T_{${df}} > |${fmt(t_stat)}|) = ${fmt6(p_value)}$$` },
    {
      num: 6, title: "Decision",
      formula: p_value < alpha
        ? `$\\text{Since p = }${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. There is sufficient evidence that the population mean differs from ${mu0}.`
        : `$\\text{Since p = }${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. There is insufficient evidence that the population mean differs from ${mu0}.`,
    },
    { num: 7, title: "Effect size (Cohen's d)", formula: `$$d = \\frac{\\bar{x} - \\mu_0}{s} = \\frac{${f(xbar)} - ${f(mu0)}}{${f(s)}} = ${fmt(cohens_d)}$$` },
    { num: 7, title: "Effect size interpretation", formula: `$$\\text{Cohen's } d = ${fmt(cohens_d)} \\text{ — this is a } ${effectSizeLabel(cohens_d)} \\text{ effect size.}$$` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [
    ["Sample mean", f(xbar)],
    ["Reference mean", f(mu0)],
    ["Sample SD", f(s)],
    ["n", n],
    ["SE", fmt(se)],
    ["t", fmt(t_stat)],
    ["df", df],
    ["p-value", fmt6(p_value)],
    ["Cohen's d", fmt(cohens_d)],
  ];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "ttest_results.csv" };
}

/* ------------------------------------------------------------------ */
/* One-sample z-test                                                   */
/* ------------------------------------------------------------------ */
export function computeZtest(i: Record<string, string>): ProduceResult {
  let n: number;
  let xbar: number;
  const raw = (i.x ?? "").trim();
  if (raw !== "") {
    const vals = parseNums(raw);
    requireSample(vals, 2, "Sample");
    n = vals.length;
    xbar = mean(vals);
  } else {
    n = Number(i.n);
    xbar = Number(i.xbar);
    if (!(n >= 2) || !Number.isFinite(xbar)) {
      throw new Error("Provide raw data or summary statistics (mean, n).");
    }
  }
  const mu0 = Number(i.mu ?? 0);
  const sigma = Number(i.sigma ?? 0);
  if (!(sigma > 0)) throw new Error("Known population SD (sigma) must be > 0.");
  const se = sigma / Math.sqrt(n);
  const z_stat = (xbar - mu0) / se;
  const p_value = 2 * (1 - normalCDF(Math.abs(z_stat)));
  const z_crit = normalInvCDF(0.975);
  const alpha = 0.05;

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\mu = ${mu0} \\quad \\text{vs} \\quad H_1: \\mu \\neq ${mu0}$$` },
    { num: 2, title: "Compute the standard error", formula: `$$SE = \\frac{\\sigma}{\\sqrt{n}} = \\frac{${f(sigma)}}{\\sqrt{${n}}} = ${fmt(se)}$$` },
    { num: 3, title: "Calculate the z-statistic", formula: `$$z = \\frac{\\bar{x} - \\mu_0}{SE} = \\frac{${f(xbar)} - ${f(mu0)}}{${fmt(se)}} = ${fmt(z_stat)}$$` },
    { num: 4, title: "Find the p-value", formula: `$$p = 2 \\times P(Z > |${fmt(z_stat)}|) = ${fmt6(p_value)}$$` },
    { num: 5, title: "Decision", formula: `$$\\text{Critical value (two-tailed, }\\alpha = ${alpha}):  z_{critical} = \\pm${fmt(z_crit)}$$` },
    {
      num: 5, title: "Decision (continued)",
      formula: Math.abs(z_stat) > z_crit
        ? `$|z| = ${fmt(Math.abs(z_stat))} > ${fmt(z_crit)} \\rightarrow \\text{reject } H_0.$`
        : `$|z| = ${fmt(Math.abs(z_stat))} \\leq ${fmt(z_crit)} \\rightarrow \\text{fail to reject } H_0.$`,
    },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [
    ["Sample mean", f(xbar)],
    ["Population mean", f(mu0)],
    ["Population SD", f(sigma)],
    ["n", n],
    ["SE", fmt(se)],
    ["z", fmt(z_stat)],
    ["p-value", fmt6(p_value)],
  ];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "ztest_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Student's t-test (independent, pooled variance)                     */
/* ------------------------------------------------------------------ */
export function computeStudentsT(i: Record<string, string>): ProduceResult {
  let n1: number, n2: number, mean1: number, mean2: number, s1: number, s2: number;
  const raw1 = (i.x1 ?? "").trim();
  const raw2 = (i.x2 ?? "").trim();
  if (raw1 !== "" && raw2 !== "") {
    const v1 = parseNums(raw1);
    const v2 = parseNums(raw2);
    requireSample(v1, 3, "Group 1");
    requireSample(v2, 3, "Group 2");
    n1 = v1.length; n2 = v2.length;
    mean1 = mean(v1); mean2 = mean(v2);
    s1 = sd(v1); s2 = sd(v2);
  } else {
    n1 = Number(i.n1); n2 = Number(i.n2);
    mean1 = Number(i.m1); mean2 = Number(i.m2);
    s1 = Number(i.s1); s2 = Number(i.s2);
    if (!(n1 >= 2 && n2 >= 2) || [mean1, mean2, s1, s2].some((v) => !Number.isFinite(v))) {
      throw new Error("Provide raw data or summary statistics (n, mean, SD per group).");
    }
  }

  const df = n1 + n2 - 2;
  const sp2 = ((n1 - 1) * s1 ** 2 + (n2 - 1) * s2 ** 2) / df;
  const sp = Math.sqrt(sp2);
  const se = sp * Math.sqrt(1 / n1 + 1 / n2);
  const t_stat = (mean1 - mean2) / se;
  const p_value = 2 * (1 - tCDF(Math.abs(t_stat), df));
  const cohens_d = (mean1 - mean2) / sp;
  const t_crit = tPPF(0.975, df);
  const alpha = 0.05;

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\mu_1 = \\mu_2 \\quad \\text{vs} \\quad H_1: \\mu_1 \\neq \\mu_2$$` },
    { num: 2, title: "Pooled variance", formula: `$$s_p^2 = \\frac{(${n1 - 1})(${f(s1)})^2 + (${n2 - 1})(${f(s2)})^2}{${n1}+${n2}-2} = ${fmt(sp2)}$$` },
    { num: 2, title: "Pooled SD", formula: `$$s_p = \\sqrt{${fmt(sp2)}} = ${fmt(sp)}$$` },
    { num: 3, title: "Compute the standard error of the difference", formula: `$$SE = s_p \\sqrt{\\frac{1}{n_1} + \\frac{1}{n_2}} = ${fmt(sp)} \\times \\sqrt{\\frac{1}{${n1}} + \\frac{1}{${n2}}} = ${fmt(se)}$$` },
    { num: 4, title: "Calculate the t-statistic", formula: `$$t = \\frac{\\bar{x}_1 - \\bar{x}_2}{SE} = \\frac{${f(mean1)} - ${f(mean2)}}{${fmt(se)}} = ${fmt(t_stat)}$$` },
    { num: 5, title: "Degrees of freedom", formula: `$$df = n_1 + n_2 - 2 = ${n1} + ${n2} - 2 = ${df}$$` },
    { num: 6, title: "Find the p-value", formula: `$$p = 2 \\times P(T_{${df}} > |${fmt(t_stat)}|) = ${fmt6(p_value)}$$` },
    {
      num: 7, title: "Conclusion",
      formula: p_value < alpha
        ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The group means differ significantly.`
        : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. The group means are not significantly different.`,
    },
    { num: 8, title: "Effect interpretation", formula: `$$\\text{Cohen's } d = ${fmt(cohens_d)} \\text{ — } ${effectSizeLabel(cohens_d)} \\text{ effect.}$$` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [
    ["x̄₁", f(mean1)], ["x̄₂", f(mean2)],
    ["s₁", f(s1)], ["s₂", f(s2)],
    ["n₁", n1], ["n₂", n2],
    ["s_p", fmt(sp)], ["SE", fmt(se)],
    ["t", fmt(t_stat)], ["df", df],
    ["p-value", fmt6(p_value)], ["Cohen's d", fmt(cohens_d)],
  ];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "students_ttest_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Welch's t-test                                                      */
/* ------------------------------------------------------------------ */
export function computeWelchT(i: Record<string, string>): ProduceResult {
  let n1: number, n2: number, mean1: number, mean2: number, s1: number, s2: number;
  const raw1 = (i.x1 ?? "").trim();
  const raw2 = (i.x2 ?? "").trim();
  if (raw1 !== "" && raw2 !== "") {
    const v1 = parseNums(raw1);
    const v2 = parseNums(raw2);
    requireSample(v1, 3, "Group 1");
    requireSample(v2, 3, "Group 2");
    n1 = v1.length; n2 = v2.length;
    mean1 = mean(v1); mean2 = mean(v2);
    s1 = sd(v1); s2 = sd(v2);
  } else {
    n1 = Number(i.n1); n2 = Number(i.n2);
    mean1 = Number(i.m1); mean2 = Number(i.m2);
    s1 = Number(i.s1); s2 = Number(i.s2);
    if (!(n1 >= 2 && n2 >= 2) || [mean1, mean2, s1, s2].some((v) => !Number.isFinite(v))) {
      throw new Error("Provide raw data or summary statistics (n, mean, SD per group).");
    }
  }

  const se = Math.sqrt(s1 ** 2 / n1 + s2 ** 2 / n2);
  const t_stat = (mean1 - mean2) / se;
  const num_df = (s1 ** 2 / n1 + s2 ** 2 / n2) ** 2;
  const denom_df = (s1 ** 2 / n1) ** 2 / (n1 - 1) + (s2 ** 2 / n2) ** 2 / (n2 - 1);
  const df_w = num_df / denom_df;
  const p_value = 2 * (1 - tCDF(Math.abs(t_stat), df_w));
  const t_crit = tPPF(0.975, df_w);
  const alpha = 0.05;

  const sp2 = ((n1 - 1) * s1 ** 2 + (n2 - 1) * s2 ** 2) / (n1 + n2 - 2);
  const sp = Math.sqrt(sp2);
  const cohens_d = (mean1 - mean2) / sp;

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\mu_1 = \\mu_2 \\quad \\text{vs} \\quad H_1: \\mu_1 \\neq \\mu_2$$` },
    { num: 2, title: "Compute the standard error (unequal variances)", formula: `$$SE = \\sqrt{\\frac{s_1^2}{n_1} + \\frac{s_2^2}{n_2}} = \\sqrt{\\frac{${f(s1)}^2}{${n1}} + \\frac{${f(s2)}^2}{${n2}}} = ${fmt(se)}$$` },
    { num: 3, title: "Calculate the t-statistic", formula: `$$t = \\frac{\\bar{x}_1 - \\bar{x}_2}{SE} = \\frac{${f(mean1)} - ${f(mean2)}}{${fmt(se)}} = ${fmt(t_stat)}$$` },
    { num: 4, title: "Welch-Satterthwaite degrees of freedom", formula: `$$\\nu = \\frac{(\\frac{s_1^2}{n_1} + \\frac{s_2^2}{n_2})^2}{\\frac{(s_1^2/n_1)^2}{n_1-1} + \\frac{(s_2^2/n_2)^2}{n_2-1}} = ${fmt(df_w, 2)}$$` },
    { num: 5, title: "Find the p-value", formula: `$$p = 2 \\times P(T_{${fmt(df_w, 2)}} > |${fmt(t_stat)}|) = ${fmt6(p_value)}$$` },
    { num: 6, title: "Decision", formula: `$$\\text{Critical value (two-tailed, }\\alpha=${alpha}\\text{, df=}${fmt(df_w, 2)}\\text{): } t_{critical} = \\pm${fmt(t_crit)}$$` },
    {
      num: 6, title: "Conclusion",
      formula: p_value < alpha
        ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The group means differ significantly.`
        : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. The group means are not significantly different.`,
    },
    { num: 7, title: "Effect interpretation", formula: `$$\\text{Cohen's } d = ${fmt(cohens_d)} \\text{ — } ${effectSizeLabel(cohens_d)} \\text{ effect.}$$` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [
    ["x̄₁", f(mean1)], ["x̄₂", f(mean2)],
    ["s₁", f(s1)], ["s₂", f(s2)],
    ["n₁", n1], ["n₂", n2],
    ["SE", fmt(se)], ["t", fmt(t_stat)],
    ["df (Welch)", fmt(df_w, 2)], ["p-value", fmt6(p_value)],
    ["Cohen's d", fmt(cohens_d)],
  ];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "welch_ttest_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Paired t-test                                                       */
/* ------------------------------------------------------------------ */
export function computePairedT(i: Record<string, string>): ProduceResult {
  let n: number;
  let d_bar: number;
  let s_d: number;
  let before: number[] = [];
  let after: number[] = [];
  let diffs: number[] = [];
  const raw1 = (i.x1 ?? "").trim();
  const raw2 = (i.x2 ?? "").trim();
  if (raw1 !== "" && raw2 !== "") {
    before = parseNums(raw1);
    after = parseNums(raw2);
    requireSample(before, 2, "First variable");
    requireSample(after, 2, "Second variable");
    if (before.length !== after.length) {
      throw new Error("Both variables must have the same number of observations.");
    }
    diffs = after.map((a, k) => a - before[k]);
    n = diffs.length;
    d_bar = mean(diffs);
    s_d = sd(diffs);
  } else {
    n = Number(i.n);
    d_bar = Number(i.dbar);
    s_d = Number(i.sd);
    if (!(n >= 2) || !Number.isFinite(d_bar) || !Number.isFinite(s_d)) {
      throw new Error("Provide raw data or summary statistics (mean difference, SD, n).");
    }
  }

  const se = s_d / Math.sqrt(n);
  const t_stat = d_bar / se;
  const df = n - 1;
  const p_value = 2 * (1 - tCDF(Math.abs(t_stat), df));
  const d_z = d_bar / s_d;
  const alpha = 0.05;

  const steps: ProduceResult["steps"] = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\mu_d = 0 \\quad \\text{vs} \\quad H_1: \\mu_d \\neq 0$$` },
  ];

  if (before.length > 0) {
    steps.push({
      num: 2, title: "Compute differences",
      table: {
        columns: ["Pair", "Before", "After", "d = After − Before"],
        data: before.map((b, k) => [k + 1, f(b, 2), f(after[k], 2), `${diffs[k] >= 0 ? "+" : ""}${f(diffs[k], 2)}`]),
      },
      csv_data: toCsv(["Pair", "Before", "After", "d"], before.map((b, k) => [k + 1, f(b, 2), f(after[k], 2), f(diffs[k], 2)])),
      csv_filename: "paired_diffs.csv",
    });
  }

  steps.push(
    { num: 3, title: "Mean of differences", formula: `$$\\bar{d} = \\frac{\\sum d_i}{n} = ${fmt(d_bar)}$$` },
    { num: 3, title: "SD of differences", formula: `$$s_d = ${fmt(s_d)}$$` },
    { num: 4, title: "Compute the standard error", formula: `$$SE = \\frac{s_d}{\\sqrt{n}} = \\frac{${fmt(s_d)}}{\\sqrt{${n}}} = ${fmt(se)}$$` },
    { num: 5, title: "Calculate the t-statistic", formula: `$$t = \\frac{\\bar{d}}{SE} = \\frac{${fmt(d_bar)}}{${fmt(se)}} = ${fmt(t_stat)}$$` },
    { num: 6, title: "Degrees of freedom", formula: `$$df = n - 1 = ${n} - 1 = ${df}$$` },
    { num: 7, title: "Find the p-value", formula: `$$p = 2 \\times P(T_{${df}} > |${fmt(t_stat)}|) = ${fmt6(p_value)}$$` },
    {
      num: 8, title: "Decision",
      formula: p_value < alpha
        ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The mean difference is significantly different from zero.`
        : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. The mean difference is not significantly different from zero.`,
    },
    { num: 9, title: "Effect size (Cohen's d_z)", formula: `$$d_z = \\frac{\\bar{d}}{s_d} = \\frac{${fmt(d_bar)}}{${fmt(s_d)}} = ${fmt(d_z)}$$` },
  );

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [
    ["d̄", fmt(d_bar)], ["s_d", fmt(s_d)], ["n", n],
    ["SE", fmt(se)], ["t", fmt(t_stat)], ["df", df],
    ["p-value", fmt6(p_value)], ["Cohen's d_z", fmt(d_z)],
  ];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "paired_ttest_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Mann-Whitney U test                                                 */
/* ------------------------------------------------------------------ */
export function computeMannWhitney(i: Record<string, string>): ProduceResult {
  const v1 = parseNums(i.x1 ?? "");
  const v2 = parseNums(i.x2 ?? "");
  requireSample(v1, 3, "Group 1");
  requireSample(v2, 3, "Group 2");
  const n1 = v1.length;
  const n2 = v2.length;
  const combined = [...v1.map((x) => ({ v: x, g: 1 })), ...v2.map((x) => ({ v: x, g: 2 }))];
  combined.sort((a, b) => a.v - b.v);
  const allRanks = rankdata(combined.map((c) => c.v));
  let R1 = 0;
  let R2 = 0;
  for (let k = 0; k < combined.length; k++) {
    if (combined[k].g === 1) R1 += allRanks[k];
    else R2 += allRanks[k];
  }
  const U1 = R1 - (n1 * (n1 + 1)) / 2;
  const U2 = R2 - (n2 * (n2 + 1)) / 2;
  const U = Math.min(U1, U2);
  const mu_U = (n1 * n2) / 2;
  const sigma_U = Math.sqrt((n1 * n2 * (n1 + n2 + 1)) / 12);
  const z = (U - mu_U) / sigma_U;
  const p_value = 2 * (1 - normalCDF(Math.abs(z)));
  const alpha = 0.05;

  const rankTable: (string | number)[][] = combined.map((c, k) => [c.v, c.g, f(allRanks[k], 1)]);

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{The two populations have the same distribution} \\quad \\text{vs} \\quad H_1: \\text{Distributions differ}$$` },
    {
      num: 2, title: "Combine and rank all observations",
      table: { columns: ["Value", "Group", "Rank"], data: rankTable.slice(0, 30) },
      csv_data: toCsv(["Value", "Group", "Rank"], rankTable),
      csv_filename: "mann_whitney_ranks.csv",
    },
    { num: 3, title: "Sum of ranks", formula: `$$R_1 = ${f(R1, 1)}, \\quad R_2 = ${f(R2, 1)}$$` },
    { num: 4, title: "Compute U statistics", formula: `$$U = \\min(U_1, U_2) = \\min(${f(U1, 1)}, ${f(U2, 1)}) = ${f(U, 1)}$$` },
    { num: 5, title: "Normal approximation", formula: `$$\\mu_U = \\frac{n_1 n_2}{2} = ${f(mu_U, 1)}, \\quad \\sigma_U = ${fmt(sigma_U)}$$` },
    { num: 6, title: "z-statistic and p-value", formula: `$$z = \\frac{${f(U, 1)} - ${f(mu_U, 1)}}{${fmt(sigma_U)}} = ${fmt(z)}, \\quad p = ${fmt6(p_value)}$$` },
    {
      num: 7, title: "Decision",
      formula: p_value < alpha
        ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The groups differ significantly.`
        : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. No significant difference.`,
    },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [
    ["n₁", n1], ["n₂", n2], ["R₁", f(R1, 1)], ["R₂", f(R2, 1)],
    ["U₁", f(U1, 1)], ["U₂", f(U2, 1)], ["U", f(U, 1)],
    ["z", fmt(z)], ["p-value", fmt6(p_value)],
  ];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "mann_whitney_results.csv" };
}

/* ------------------------------------------------------------------ */
/* One-way ANOVA                                                       */
/* ------------------------------------------------------------------ */
export function computeOneWayAnova(i: Record<string, string>): ProduceResult {
  const groups = parseGroups(i.groups ?? "");
  const valid = groups.filter((g) => g.length > 1);
  if (valid.length < 2) throw new Error("Need at least 2 groups with 2+ values each.");

  const N = valid.reduce((s, g) => s + g.length, 0);
  const means = valid.map(mean);
  const grandMean = means.reduce((s, m, k) => s + m * valid[k].length, 0) / N;
  const SSB = valid.reduce((s, g, k) => s + g.length * (means[k] - grandMean) ** 2, 0);
  const SSW = valid.reduce((s, g, k) => s + g.reduce((a, b) => a + (b - means[k]) ** 2, 0), 0);
  const dfB = valid.length - 1;
  const dfW = N - valid.length;
  const MSB = SSB / dfB;
  const MSW = SSW / dfW;
  const F_stat = MSB / MSW;
  const p_value = 1 - fCDF(F_stat, dfB, dfW);
  const alpha = 0.05;

  const groupTable: (string | number)[][] = valid.map((g, k) => [`Group ${k + 1}`, g.length, f(means[k], 4)]);

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\mu_1 = \\mu_2 = \\cdots = \\mu_k \\quad \\text{vs} \\quad H_1: \\text{At least one mean differs}$$` },
    {
      num: 2, title: "Group statistics",
      table: { columns: ["Group", "n", "Mean"], data: groupTable },
      csv_data: toCsv(["Group", "n", "Mean"], groupTable),
      csv_filename: "anova_groups.csv",
    },
    { num: 3, title: "Grand mean", formula: `$$\\bar{\\bar{x}} = ${fmt(grandMean)}$$` },
    { num: 4, title: "Between-group sum of squares", formula: `$$SSB = \\sum n_i(\\bar{x}_i - \\bar{\\bar{x}})^2 = ${fmt(SSB)}$$` },
    { num: 5, title: "Within-group sum of squares", formula: `$$SSW = \\sum \\sum (x_{ij} - \\bar{x}_i)^2 = ${fmt(SSW)}$$` },
    { num: 6, title: "Mean squares", formula: `$$MSB = ${fmt(MSB)}, \\quad MSW = ${fmt(MSW)}$$` },
    { num: 7, title: "F-statistic", formula: `$$F = \\frac{MSB}{MSW} = \\frac{${fmt(MSB)}}{${fmt(MSW)}} = ${fmt(F_stat)}$$` },
    { num: 8, title: "Degrees of freedom", formula: `$$df_B = ${dfB}, \\quad df_W = ${dfW}$$` },
    { num: 9, title: "p-value", formula: `$$p = P(F_{${dfB},${dfW}} > ${fmt(F_stat)}) = ${fmt6(p_value)}$$` },
    {
      num: 10, title: "Decision",
      formula: p_value < alpha
        ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. At least one group mean differs significantly.`
        : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. No significant differences among group means.`,
    },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [
    ["k (groups)", valid.length], ["N", N], ["SSB", fmt(SSB)], ["SSW", fmt(SSW)],
    ["MSB", fmt(MSB)], ["MSW", fmt(MSW)], ["F", fmt(F_stat)],
    ["df_B", dfB], ["df_W", dfW], ["p-value", fmt6(p_value)],
  ];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "anova_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Kruskal-Wallis test                                                 */
/* ------------------------------------------------------------------ */
export function computeKruskalWallis(i: Record<string, string>): ProduceResult {
  const groups = parseGroups(i.groups ?? "");
  const valid = groups.filter((g) => g.length > 0);
  if (valid.length < 2) throw new Error("Need at least 2 groups.");

  const N = valid.reduce((s, g) => s + g.length, 0);
  const allVals = valid.flat();
  const allRanks = rankdata(allVals);
  let offset = 0;
  const R = valid.map((g) => {
    const rSum = allRanks.slice(offset, offset + g.length).reduce((a, b) => a + b, 0);
    offset += g.length;
    return rSum;
  });
  const H = (12 / (N * (N + 1))) * R.reduce((s, Ri, k) => s + (Ri * Ri) / valid[k].length, 0) - 3 * (N + 1);
  const df = valid.length - 1;
  const p_value = 1 - chi2CDF(H, df);
  const alpha = 0.05;

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{All group distributions are equal} \\quad \\text{vs} \\quad H_1: \\text{At least one differs}$$` },
    { num: 2, title: "Rank all observations", formula: `$$N = ${N} \\text{ total observations}$$` },
    {
      num: 3, title: "Sum of ranks per group",
      table: { columns: ["Group", "n_i", "R_i"], data: valid.map((g, k) => [`Group ${k + 1}`, g.length, f(R[k], 1)]) },
    },
    { num: 4, title: "H-statistic", formula: `$$H = \\frac{12}{N(N+1)} \\sum \\frac{R_i^2}{n_i} - 3(N+1) = ${fmt(H)}$$` },
    { num: 5, title: "Degrees of freedom", formula: `$$df = k - 1 = ${df}$$` },
    { num: 6, title: "p-value", formula: `$$p = P(\\chi^2_{${df}} > ${fmt(H)}) = ${fmt6(p_value)}$$` },
    {
      num: 7, title: "Decision",
      formula: p_value < alpha
        ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The group distributions differ significantly.`
        : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. No significant difference among groups.`,
    },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [
    ["k", valid.length], ["N", N], ["H", fmt(H)],
    ["df", df], ["p-value", fmt6(p_value)],
  ];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "kruskal_wallis_results.csv" };
}
