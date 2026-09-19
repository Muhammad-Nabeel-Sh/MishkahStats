// Seventh batch: categorical goodness-of-fit and one-sample proportions.
// Matches the engine (engine/tests/categorical.py): exact binomial p-value for
// proportions, uniform expected for GOF, G-statistic for the G-test, and the
// pooled-Poisson procedure for the Poisson GOF.
import { comb, gammaln, fmt, fmt6, f, toCsv, chi2CDF } from "../math";
import type { ProduceResult } from "./types";

function labelsOf(raw: string): string[] {
  if (!raw.trim()) return [];
  return raw
    .split(",")
    .map((s) => s.trim())
    .filter((s) => s.length > 0);
}

function countsInOrder(labels: string[]): { cats: string[]; counts: number[] } {
  const cats: string[] = [];
  const counts: number[] = [];
  const idx = new Map<string, number>();
  for (const l of labels) {
    let i = idx.get(l);
    if (i === undefined) {
      i = cats.length;
      idx.set(l, i);
      cats.push(l);
      counts.push(0);
    }
    counts[i]++;
  }
  return { cats, counts };
}

function resolveSuccess(labels: string[], success: string): string {
  if (success && labels.includes(success)) return success;
  for (const cand of ["1", "true", "yes"]) {
    const hit = labels.find((l) => l.toLowerCase() === cand);
    if (hit !== undefined) return hit;
  }
  return labels.length > 1 ? labels[1] : labels[0] ?? "";
}

/** scipy.stats.binomtest two-sided p (probability-ordered outcomes). */
function binomTestTwoSided(k: number, n: number, p: number): number {
  const pmf = (i: number) => comb(n, i) * p ** i * (1 - p) ** (n - i);
  const pk = pmf(k);
  let total = 0;
  for (let i = 0; i <= n; i++) {
    if (pmf(i) <= pk + 1e-12) total += pmf(i);
  }
  return Math.min(total, 1);
}

/* ------------------------------------------------------------------ */
/* One-sample proportion / binomial test (exact p)                     */
/* ------------------------------------------------------------------ */
export function computeProportionExact(i: Record<string, string>): ProduceResult {
  const labels = labelsOf(i.x ?? "");
  if (labels.length < 5) throw new Error("Need at least 5 observations.");
  const n = labels.length;
  const success = resolveSuccess(labels, i.success ?? "");
  const p0 = Number(i.p0 ?? 0.5);
  if (!(p0 > 0 && p0 < 1)) throw new Error("p₀ must be between 0 and 1.");
  const k = labels.filter((l) => l === success).length;
  const p_hat = k / n;
  const se0 = Math.sqrt((p0 * (1 - p0)) / n);
  const z = se0 > 0 ? (p_hat - p0) / se0 : 0;
  const p_value = binomTestTwoSided(k, n, p0);
  const alpha = 0.05;

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: p = ${p0} \\quad \\text{vs} \\quad H_1: p \\neq ${p0}$$` },
    { num: 2, title: "Count successes", formula: `$$k = ${k} \\text{ of } n = ${n} \\text{ (success level “${success}”)}$$` },
    { num: 3, title: "Observed proportion", formula: `$$\\hat{p} = \\frac{k}{n} = \\frac{${k}}{${n}} = ${fmt(p_hat)}$$` },
    { num: 4, title: "Normal approximation (z)", formula: `$$z = \\frac{\\hat{p} - p_0}{\\sqrt{p_0(1-p_0)/n}} = ${fmt(z)}$$` },
    { num: 5, title: "Exact p-value (binomial)", formula: `$$p = \\sum_{i: P(X=i) \\leq P(X=${k})} \\binom{${n}}{i} p_0^i (1-p_0)^{${n}-i} = ${fmt6(p_value)}$$` },
    { num: 6, title: "Decision", formula: p_value < alpha ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The proportion differs from ${p0}.` : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. No significant difference from ${p0}.` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [
    ["Successes", k], ["n", n], ["Observed proportion", fmt(p_hat)],
    ["p₀", p0], ["z-approximation", fmt(z)], ["Exact p-value", fmt6(p_value)],
  ];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "proportion_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Chi-square GOF / multinomial (uniform expected)                     */
/* ------------------------------------------------------------------ */
export function computeGOFUniform(i: Record<string, string>): ProduceResult {
  const { cats, counts } = countsInOrder(labelsOf(i.x ?? ""));
  if (counts.length < 2) throw new Error("Need at least 2 categories.");
  const n = counts.reduce((a, b) => a + b, 0);
  const expected = n / counts.length;
  let chi2 = 0;
  const rows: (string | number)[][] = cats.map((c, k) => {
    const contrib = (counts[k] - expected) ** 2 / expected;
    chi2 += contrib;
    return [c, counts[k], f(expected, 2), f(contrib, 4)];
  });
  const df = counts.length - 1;
  const p_value = 1 - chi2CDF(chi2, df);
  const alpha = 0.05;

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{All categories are equally likely} \\quad \\text{vs} \\quad H_1: \\text{Not uniform}$$` },
    { num: 2, title: "Observed vs expected (uniform)", table: { columns: ["Category", "Observed", "Expected", "(O−E)²/E"], data: rows }, csv_data: toCsv(["Category", "Observed", "Expected", "(O−E)²/E"], rows), csv_filename: "gof_contributions.csv" },
    { num: 3, title: "Chi-square statistic", formula: `$$\\chi^2 = \\sum \\frac{(O-E)^2}{E} = ${fmt(chi2)}$$` },
    { num: 4, title: "Degrees of freedom", formula: `$$df = k - 1 = ${df}$$` },
    { num: 5, title: "p-value", formula: `$$p = P(\\chi^2_{${df}} > ${fmt(chi2)}) = ${fmt6(p_value)}$$` },
    { num: 6, title: "Decision", formula: p_value < alpha ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. Observed frequencies differ from uniform.` : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. No significant deviation from uniform.` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [["k (categories)", counts.length], ["N", n], ["χ²", fmt(chi2)], ["df", df], ["p-value", fmt6(p_value)]];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "gof_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Goodness-of-fit G-test (uniform expected)                           */
/* ------------------------------------------------------------------ */
export function computeGTest(i: Record<string, string>): ProduceResult {
  const { cats, counts } = countsInOrder(labelsOf(i.x ?? ""));
  if (counts.length < 2) throw new Error("G-test needs at least 2 categories.");
  const n = counts.reduce((a, b) => a + b, 0);
  const expected = n / counts.length;
  let G = 0;
  const rows: (string | number)[][] = cats.map((c, k) => {
    if (counts[k] > 0) G += 2 * counts[k] * Math.log(counts[k] / expected);
    return [c, counts[k], f(expected, 2)];
  });
  const df = counts.length - 1;
  const p_value = 1 - chi2CDF(G, df);
  const alpha = 0.05;

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{All categories are equally likely} \\quad \\text{vs} \\quad H_1: \\text{Not uniform}$$` },
    { num: 2, title: "Observed vs expected", table: { columns: ["Category", "Observed", "Expected"], data: rows } },
    { num: 3, title: "G statistic", formula: `$$G = 2 \\sum O \\ln\\!\\left(\\frac{O}{E}\\right) = ${fmt(G)}$$` },
    { num: 4, title: "Degrees of freedom", formula: `$$df = k - 1 = ${df}$$` },
    { num: 5, title: "p-value", formula: `$$p = P(\\chi^2_{${df}} > ${fmt(G)}) = ${fmt6(p_value)}$$` },
    { num: 6, title: "Decision", formula: p_value < alpha ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$.` : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$.` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [["G", fmt(G)], ["df", df], ["p-value", fmt6(p_value)]];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "g_test_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Poisson goodness-of-fit                                             */
/* ------------------------------------------------------------------ */
export function computePoissonGOF(i: Record<string, string>): ProduceResult {
  const x = (i.x ?? "")
    .split(",")
    .map((s) => Number(s.trim()))
    .filter((v) => Number.isFinite(v));
  if (x.length < 10) throw new Error("Need at least 10 observations.");
  if (x.some((v) => v < 0 || v !== Math.floor(v))) {
    throw new Error("Poisson GOF needs non-negative integer counts.");
  }
  const n = x.length;
  const lam = x.reduce((a, b) => a + b, 0) / n;
  if (lam <= 0) throw new Error("Mean must be positive.");
  const maxK = Math.max(...x);
  const bins = Array.from({ length: maxK + 1 }, (_, k) => k);
  let observed = bins.map((k) => x.filter((v) => v === k).length);
  const poissonPmf = (k: number) => Math.exp(-lam + k * Math.log(lam) - gammaln(k + 1));
  let expectedRaw = bins.map((k) => poissonPmf(k) * n);
  while (observed.length > 1 && expectedRaw[expectedRaw.length - 1] < 1.0) {
    observed[observed.length - 2] += observed[observed.length - 1];
    expectedRaw[expectedRaw.length - 2] += expectedRaw[expectedRaw.length - 1];
    observed = observed.slice(0, -1);
    expectedRaw = expectedRaw.slice(0, -1);
  }
  let expected = expectedRaw.map((e) => Math.max(e, 0.5));
  const sumObs = observed.reduce((a, b) => a + b, 0);
  const sumExp = expected.reduce((a, b) => a + b, 0);
  expected = expected.map((e) => (e * sumObs) / sumExp);
  let chi2 = 0;
  for (let k = 0; k < observed.length; k++) chi2 += (observed[k] - expected[k]) ** 2 / expected[k];
  const df = Math.max(1, observed.length - 2);
  const p_value = 1 - chi2CDF(chi2, df);
  const alpha = 0.05;

  const rows: (string | number)[][] = observed.map((o, k) => [String(bins[k]), o, f(expected[k], 2)]);

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{The counts follow a Poisson distribution} \\quad \\text{vs} \\quad H_1: \\text{They do not}$$` },
    { num: 2, title: "Estimate λ", formula: `$$\\hat{\\lambda} = \\bar{x} = ${fmt(lam)}$$` },
    { num: 3, title: "Observed vs expected (pooled upper bins)", table: { columns: ["Count", "Observed", "Expected"], data: rows } },
    { num: 4, title: "Chi-square statistic", formula: `$$\\chi^2 = ${fmt(chi2)}$$` },
    { num: 5, title: "Degrees of freedom", formula: `$$df = \\text{categories} - 2 = ${df}$$` },
    { num: 6, title: "p-value", formula: `$$p = P(\\chi^2_{${df}} > ${fmt(chi2)}) = ${fmt6(p_value)}$$` },
    { num: 7, title: "Decision", formula: p_value < alpha ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The counts are not Poisson.` : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. Consistent with a Poisson distribution.` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [["n", n], ["λ̂", fmt(lam)], ["χ²", fmt(chi2)], ["df", df], ["p-value", fmt6(p_value)]];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "poisson_gof_results.csv" };
}
