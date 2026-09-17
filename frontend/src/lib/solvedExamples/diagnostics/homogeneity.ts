import type { SummaryTable } from "./types";
import { parseNums, normalInvCDF, chi2CDF, fCDF, regIncGamma } from "../math";
import { StepLibrary, mean, svar, rankdata, groupBy, fmt, f } from "./utils";
import type { ProduceResult } from "./types";

// ---------------------------------------------------------------------------
// Homogeneity of variance diagnostics. Algorithms mirror scipy so numbers
// match the engine output exactly.
// ---------------------------------------------------------------------------

function parseGroups(rawX: string, rawG: string): { groups: number[][]; labels: string[] } {
  const x = parseNums(rawX);
  const g = rawG.split(/[,\n]+/).map((s) => s.trim()).filter((s) => s.length > 0);
  if (g.length !== x.length) throw new Error("The grouping variable must have one label per data value.");
  const map = new Map<string, number[]>();
  for (let i = 0; i < x.length; i++) {
    if (!map.has(g[i])) map.set(g[i], []);
    map.get(g[i])!.push(x[i]);
  }
  const groups: number[][] = [];
  const labels: string[] = [];
  for (const [label, arr] of map) {
    labels.push(label);
    groups.push(arr);
  }
  if (groups.length < 2) throw new Error("Need at least 2 groups.");
  for (const arr of groups) {
    if (arr.length < 2) throw new Error("Each group needs at least 2 observations.");
  }
  return { groups, labels };
}

function chi2Survival(x: number, df: number): number {
  if (x <= 0) return 1;
  return 1 - regIncGamma(df / 2, x / 2);
}

function fSurvival(x: number, d1: number, d2: number): number {
  return 1 - fCDF(x, d1, d2);
}

function groupVarianceTable(labels: string[], groups: number[][], lib: StepLibrary): void {
  const columns = ["Group", "n", "Variance"];
  const data: (string | number)[][] = labels.map((l, i) => [l, groups[i].length, f(svar(groups[i]))]);
  lib.step(
    "Compute the group variances",
    "s_i^2 = \\frac{\\sum_{j=1}^{n_i}(x_{ij} - \\bar{x}_i)^2}{n_i - 1}",
    undefined
  );
  lib.table(columns, data, "group_variances.csv");
}

function leveneStat(groups: number[][], center: "mean" | "median"): { W: number; p: number; k: number; N: number } {
  const k = groups.length;
  const N = groups.reduce((s, g) => s + g.length, 0);
  const z: number[][] = groups.map((g) => {
    const c = center === "mean" ? mean(g) : medianOf(g);
    return g.map((v) => Math.abs(v - c));
  });
  const zAll = z.flat();
  const zMean = mean(zAll);
  const zCenter = z.map(mean);
  let num = 0;
  let den = 0;
  for (let i = 0; i < k; i++) {
    num += groups[i].length * (zCenter[i] - zMean) * (zCenter[i] - zMean);
    for (const v of z[i]) den += (v - zCenter[i]) * (v - zCenter[i]);
  }
  const W = ((N - k) / (k - 1)) * (num / den);
  const p = fSurvival(W, k - 1, N - k);
  return { W, p, k, N };
}

function medianOf(a: number[]): number {
  const s = [...a].sort((x, y) => x - y);
  const mid = Math.floor(s.length / 2);
  return s.length % 2 === 1 ? s[mid] : (s[mid - 1] + s[mid]) / 2;
}

// --- Levene (center = mean) ---------------------------------------------------

export function computeLevene(rawX: string, rawG: string): ProduceResult {
  const { groups, labels } = parseGroups(rawX, rawG);
  const { W, p, k, N } = leveneStat(groups, "mean");
  const lib = new StepLibrary();
  groupVarianceTable(labels, groups, lib);
  lib.step(
    "Compute absolute deviations from group means",
    "z_{ij} = |x_{ij} - \\bar{x}_i|",
    "Levene's test runs an ANOVA on the absolute deviations $z_{ij}$."
  );
  lib.step(
    "Form the Levene F statistic",
    "W = \\frac{(N-k)}{(k-1)} \\frac{\\sum_{i=1}^{k} n_i (\\bar{z}_i - \\bar{z})^2}{\\sum_{i=1}^{k}\\sum_{j=1}^{n_i}(z_{ij} - \\bar{z}_i)^2}",
    `With $k=${k}$ groups and $N=${N}$ observations: $W = ${f(W)}$, $p = ${f(p)}$ ($F$ with ${k - 1}, ${N - k} df).`
  );
  const summary: SummaryTable = {
    columns: ["Metric", "Value"],
    data: [["F", f(W)], ["p-value", f(p)], ["Groups", k]],
  };
  return lib.build(summary, "levene.csv");
}

// --- Brown-Forsythe (center = median) ------------------------------------------

export function computeBrownForsythe(rawX: string, rawG: string): ProduceResult {
  const { groups, labels } = parseGroups(rawX, rawG);
  const { W, p, k, N } = leveneStat(groups, "median");
  const lib = new StepLibrary();
  groupVarianceTable(labels, groups, lib);
  lib.step(
    "Compute absolute deviations from group medians",
    "z_{ij} = |x_{ij} - \\tilde{x}_i|",
    "Brown-Forsythe is Levene's test centered on medians, making it robust to skew and outliers."
  );
  lib.step(
    "Form the Brown-Forsythe F statistic",
    "W = \\frac{(N-k)}{(k-1)} \\frac{\\sum_{i=1}^{k} n_i (\\bar{z}_i - \\bar{z})^2}{\\sum_{i=1}^{k}\\sum_{j=1}^{n_i}(z_{ij} - \\bar{z}_i)^2}",
    `$W = ${f(W)}$, $p = ${f(p)}$ ($F$ with ${k - 1}, ${N - k} df).`
  );
  const summary: SummaryTable = {
    columns: ["Metric", "Value"],
    data: [["F", f(W)], ["p-value", f(p)], ["Groups", k]],
  };
  return lib.build(summary, "brown_forsythe.csv");
}

// --- Bartlett ------------------------------------------------------------------

export function computeBartlett(rawX: string, rawG: string): ProduceResult {
  const { groups, labels } = parseGroups(rawX, rawG);
  const k = groups.length;
  const N = groups.reduce((s, g) => s + g.length, 0);
  const vars = groups.map((g) => svar(g));
  const sPool2 = groups.reduce((s, g, i) => s + (g.length - 1) * vars[i], 0) / (N - k);
  const lib = new StepLibrary();
  groupVarianceTable(labels, groups, lib);
  lib.step(
    "Compute the pooled variance",
    "s_p^2 = \\frac{\\sum_{i=1}^{k}(n_i - 1)s_i^2}{N - k}",
    `$s_p^2 = ${f(sPool2)}$.`
  );
  const numer = (N - k) * Math.log(sPool2) - groups.reduce((s, g, i) => s + (g.length - 1) * Math.log(vars[i]), 0);
  const denom = 1 + (1 / (3 * (k - 1))) * (groups.reduce((s, g) => s + 1 / (g.length - 1), 0) - 1 / (N - k));
  const T = numer / denom;
  const p = chi2Survival(T, k - 1);
  lib.step(
    "Form the Bartlett statistic",
    "T = \\frac{(N-k)\\ln s_p^2 - \\sum_{i=1}^{k}(n_i-1)\\ln s_i^2}{1 + \\frac{1}{3(k-1)}\\left(\\sum_{i=1}^{k}\\frac{1}{n_i-1} - \\frac{1}{N-k}\\right)}",
    `$T = ${f(T)}$, $p = ${f(p)}$ ($\\chi^2$ with ${k - 1} df). Bartlett's test is sensitive to non-normality; prefer Levene's.`
  );
  const summary: SummaryTable = {
    columns: ["Metric", "Value"],
    data: [["chi2", f(T)], ["p-value", f(p)], ["Groups", k]],
  };
  return lib.build(summary, "bartlett.csv");
}

// --- Fligner-Killeen ------------------------------------------------------------

export function computeFlignerKilleen(rawX: string, rawG: string): ProduceResult {
  const { groups, labels } = parseGroups(rawX, rawG);
  const k = groups.length;
  const N = groups.reduce((s, g) => s + g.length, 0);
  const z: number[][] = groups.map((g) => {
    const med = medianOf(g);
    return g.map((v) => Math.abs(v - med));
  });
  const zAll = z.flat();
  const ranks = rankdata(zAll);
  const a = ranks.map((r) => normalInvCDF(0.5 + r / (2 * (N + 1))));
  const aBar = mean(a);
  const lib = new StepLibrary();
  groupVarianceTable(labels, groups, lib);
  lib.step(
    "Rank absolute deviations from group medians",
    "z_{ij} = |x_{ij} - \\tilde{x}_i|, \\quad a_{ij} = \\Phi^{-1}\\left(\\frac{0.5 + r_{ij}}{2(N+1)}\\right)",
    "Fligner-Killeen replaces absolute deviations by their normal scores."
  );
  let num = 0;
  let off = 0;
  for (let i = 0; i < k; i++) {
    const ai = mean(a.slice(off, off + groups[i].length));
    num += groups[i].length * (ai - aBar) * (ai - aBar);
    off += groups[i].length;
  }
  const den = a.reduce((s, v) => s + (v - aBar) * (v - aBar), 0) / (N - 1);
  const Xsq = num / den;
  const p = chi2Survival(Xsq, k - 1);
  lib.step(
    "Form the chi-square statistic",
    "X^2 = \\frac{\\sum_{i=1}^{k} n_i (\\bar{a}_i - \\bar{a})^2}{\\frac{1}{N-1}\\sum_{i,j}(a_{ij} - \\bar{a})^2}",
    `$X^2 = ${f(Xsq)}$, $p = ${f(p)}$ ($\\chi^2$ with ${k - 1} df). Rank-based; robust to non-normality.`
  );
  const summary: SummaryTable = {
    columns: ["Metric", "Value"],
    data: [["chi2", f(Xsq)], ["p-value", f(p)]],
  };
  return lib.build(summary, "fligner_killeen.csv");
}

// --- Cochran's C ----------------------------------------------------------------

export function computeCochranC(rawX: string, rawG: string): ProduceResult {
  const { groups, labels } = parseGroups(rawX, rawG);
  const sizes = new Set(groups.map((g) => g.length));
  if (sizes.size !== 1) throw new Error("Cochran's C requires equal group sizes.");
  const vars = groups.map((g) => svar(g));
  const sumVars = vars.reduce((s, v) => s + v, 0);
  const cStat = Math.max(...vars) / sumVars;
  const lib = new StepLibrary();
  lib.step(
    "Compute the group variances",
    "s_i^2 = \\frac{\\sum_{j=1}^{n_i}(x_{ij} - \\bar{x}_i)^2}{n_i - 1}",
    undefined
  );
  lib.table(
    ["Group", "Variance"],
    labels.map((l, i) => [l, f(vars[i])]),
    "cochran_variances.csv"
  );
  lib.step(
    "Form the Cochran C statistic",
    "C = \\frac{\\max_i s_i^2}{\\sum_{i=1}^{k} s_i^2}",
    `$C = ${f(cStat)}$. C is the ratio of the largest group variance to the sum of variances; a large C (greater than $1/k = ${f(1 / groups.length)}$) indicates one group dominates the variance structure.`
  );
  const summary: SummaryTable = {
    columns: ["Metric", "Value"],
    data: [["C", f(cStat)], ["Max variance", f(Math.max(...vars))], ["n per group", groups[0].length]],
  };
  return lib.build(summary, "cochran_c.csv");
}
