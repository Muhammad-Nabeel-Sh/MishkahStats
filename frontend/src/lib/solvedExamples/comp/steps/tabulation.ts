// Tabulation step solvers (moved out of solvers12–15). Matched to the engine
// (engine/tests/tabulation.py): pandas unbiased skew/kurtosis, numpy histograms,
// scipy chi2_contingency (Yates for df = 1), Fisher exact, OR/RR with CIs, pivot,
// multiple-testing corrections, one-way ANOVA table, effect sizes, outliers.
import { comb, fmt, fmt6, f, toCsv, chi2CDF, tCDF, fCDF, normalCDF } from "../../math";
import type { ProduceResult } from "../types";
import { mean, sd } from "../util";

function rawList(raw: string): string[] {
  if (!raw.trim()) return [];
  return raw
    .split(",")
    .map((s) => s.trim())
    .filter((s) => s.length > 0);
}

function parseMatrix(rowsRaw: string): number[][] {
  return (rowsRaw ?? "")
    .split(";")
    .map((r) => r.split(",").map((s) => Number(s.trim())))
    .filter((r) => r.length > 0);
}

function pyG(x: number, sig = 2): string {
  if (x === 0) return "0";
  const exp = Math.floor(Math.log10(Math.abs(x)));
  if (exp < -4 || exp >= sig) {
    const ms = (x / 10 ** exp).toFixed(sig - 1).replace(/\.?0+$/, "");
    return `${ms}e${exp < 0 ? "-" : "+"}${String(Math.abs(exp)).padStart(2, "0")}`;
  }
  return x.toFixed(Math.max(0, sig - 1 - exp)).replace(/\.?0+$/, "");
}

function histogram(vals: number[], nbins: number): { counts: number[]; edges: number[] } {
  const min = Math.min(...vals);
  const max = Math.max(...vals);
  const width = (max - min) / nbins;
  const edges = Array.from({ length: nbins + 1 }, (_, a) => min + a * width);
  const counts = Array(nbins).fill(0);
  for (const v of vals) {
    if (v === max) counts[nbins - 1]++;
    else {
      let idx = Math.floor((v - min) / width);
      if (idx < 0) idx = 0;
      if (idx >= nbins) idx = nbins - 1;
      counts[idx]++;
    }
  }
  return { counts, edges };
}

function quantile(sorted: number[], p: number): number {
  const n = sorted.length;
  const pos = (n - 1) * p;
  const lo = Math.floor(pos);
  const hi = Math.ceil(pos);
  if (lo === hi) return sorted[lo];
  return sorted[lo] + (pos - lo) * (sorted[hi] - sorted[lo]);
}

function invert(M: number[][]): number[][] {
  const n = M.length;
  const A = M.map((r, i) => [...r, ...Array.from({ length: n }, (_, j) => (i === j ? 1 : 0))]);
  for (let col = 0; col < n; col++) {
    let pivot = col;
    for (let r = col + 1; r < n; r++) if (Math.abs(A[r][col]) > Math.abs(A[pivot][col])) pivot = r;
    if (Math.abs(A[pivot][col]) < 1e-12) throw new Error("Singular design matrix; try fewer predictors.");
    [A[col], A[pivot]] = [A[pivot], A[col]];
    const pv = A[col][col];
    for (let j = 0; j < 2 * n; j++) A[col][j] /= pv;
    for (let r = 0; r < n; r++) {
      if (r === col) continue;
      const factor = A[r][col];
      for (let j = 0; j < 2 * n; j++) A[r][j] -= factor * A[col][j];
    }
  }
  return A.map((r) => r.slice(n));
}

function crosstab(r1: string[], r2: string[]): { rows: string[]; cols: string[]; t: number[][] } {
  const rows = [...new Set(r1)].sort();
  const cols = [...new Set(r2)].sort();
  const t: number[][] = Array.from({ length: rows.length }, () => Array(cols.length).fill(0));
  const n = Math.min(r1.length, r2.length);
  for (let a = 0; a < n; a++) t[rows.indexOf(r1[a])][cols.indexOf(r2[a])]++;
  return { rows, cols, t };
}

function chiSquare(t: number[][], yates: boolean): { chi2: number; df: number; expected: number[][] } {
  const R = t.length;
  const C = t[0].length;
  const rowT = t.map((r) => r.reduce((a, b) => a + b, 0));
  const colT = Array.from({ length: C }, (_, c) => t.reduce((s, r) => s + r[c], 0));
  const n = rowT.reduce((a, b) => a + b, 0);
  const expected = t.map((r, i) => r.map((_, j) => (rowT[i] * colT[j]) / n));
  const df = (R - 1) * (C - 1);
  const corr = yates && df === 1 ? 0.5 : 0;
  let chi2 = 0;
  for (let i = 0; i < R; i++) {
    for (let j = 0; j < C; j++) {
      const diff = Math.max(0, Math.abs(t[i][j] - expected[i][j]) - corr);
      chi2 += (diff * diff) / expected[i][j];
    }
  }
  return { chi2, df, expected };
}

function fisherTwoSided(a: number, b: number, c: number, d: number): number {
  const n = a + b + c + d;
  const R1 = a + b;
  const R2 = c + d;
  const C1 = a + c;
  const pObs = (comb(R1, a) * comb(R2, c)) / comb(n, C1);
  let p = 0;
  for (let x = Math.max(0, C1 - R2); x <= Math.min(R1, C1); x++) {
    const pp = (comb(R1, x) * comb(R2, C1 - x)) / comb(n, C1);
    if (pp <= pObs + 1e-12) p += pp;
  }
  return Math.min(p, 1);
}

/* ------------------------------------------------------------------ */
/* Frequency tables (histograms)                                       */
/* ------------------------------------------------------------------ */
function tabFreq(i: Record<string, string>, kind: "absolute" | "relative" | "cumulative"): ProduceResult {
  const groups = (i.groups ?? "").split(";").map((g) => rawList(g)).filter((g) => g.length > 0);
  if (groups.length === 0) throw new Error("Select at least one variable.");
  const nbins = Math.max(2, Math.min(50, Number(i.nbins ?? 10) || 10));
  const steps: ProduceResult["steps"] = [];
  const summaryRows: (string | number)[][] = [];

  groups.forEach((g, gi) => {
    const nums = g.map(Number).filter((v) => Number.isFinite(v));
    const n = nums.length;
    if (n === 0) return;
    const { counts, edges } = histogram(nums, nbins);
    const cum = counts.map((_, a) => counts.slice(0, a + 1).reduce((s, c) => s + c, 0));
    const rows: (string | number)[][] = counts.map((c, a) => {
      const intervals = `${pyG(edges[a])} – ${pyG(edges[a + 1])}`;
      const cumPct = (cum[a] / n) * 100;
      if (kind === "absolute") return [intervals, c, Number((c / n).toFixed(4)), Number(((c / n) * 100).toFixed(1)), Number(cumPct.toFixed(1))];
      if (kind === "relative") return [intervals, c, Number((c / n).toFixed(4)), Number(((c / n) * 100).toFixed(2))];
      return [`≤ ${pyG(edges[a + 1])}`, c, cum[a], Number(cumPct.toFixed(1))];
    });
    const cols =
      kind === "cumulative"
        ? ["Upper bound", "Frequency", "Cumulative freq", "Cumulative %"]
        : kind === "relative"
          ? ["Class interval", "Frequency", "Relative freq", "Percentage (%)"]
          : ["Class interval", "Frequency", "Relative freq", "Percentage", "Cumulative %"];
    steps.push({ num: gi + 1, title: `Frequency table — variable ${gi + 1}`, table: { columns: cols, data: rows } });
    summaryRows.push([`Variable ${gi + 1}`, n, counts[0]]);
  });

  const columns = ["Variable", "N", "First bin freq"];
  return { steps, summary: { columns, data: summaryRows }, summaryCsv: toCsv(columns, summaryRows), summaryCsvFilename: "frequency_results.csv" };
}

export function computeTabFrequency(i: Record<string, string>): ProduceResult {
  return tabFreq(i, "absolute");
}
export function computeTabRelativeFrequency(i: Record<string, string>): ProduceResult {
  return tabFreq(i, "relative");
}
export function computeTabCumulativeFrequency(i: Record<string, string>): ProduceResult {
  return tabFreq(i, "cumulative");
}

/* ------------------------------------------------------------------ */
/* Proportion table (categorical, per column)                          */
/* ------------------------------------------------------------------ */
export function computeTabProportion(i: Record<string, string>): ProduceResult {
  const groups = (i.groups ?? "").split(";").map((g) => rawList(g)).filter((g) => g.length > 0);
  if (groups.length === 0) throw new Error("Select at least one variable.");
  const steps: ProduceResult["steps"] = [];
  const summaryRows: (string | number)[][] = [];

  groups.forEach((labels, gi) => {
    const order: string[] = [];
    const counts = new Map<string, number>();
    for (const l of labels) {
      if (!counts.has(l)) {
        counts.set(l, 0);
        order.push(l);
      }
      counts.set(l, counts.get(l)! + 1);
    }
    order.sort((a, b) => counts.get(b)! - counts.get(a)!);
    const total = labels.length;
    let cum = 0;
    const rows: (string | number)[][] = order.map((l) => {
      const c = counts.get(l)!;
      const prop = c / total;
      cum += prop * 100;
      return [l, c, Number(prop.toFixed(4)), Number((prop * 100).toFixed(1)), Number(cum.toFixed(1))];
    });
    rows.push(["Total", total, 1, 100, 100]);
    steps.push({ num: gi + 1, title: `Proportion table — variable ${gi + 1}`, table: { columns: ["Category", "Count", "Proportion", "Percentage", "Cumulative %"], data: rows } });
    summaryRows.push([`Variable ${gi + 1}`, total, order.length]);
  });

  const columns = ["Variable", "N", "Categories"];
  return { steps, summary: { columns, data: summaryRows }, summaryCsv: toCsv(columns, summaryRows), summaryCsvFilename: "proportion_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Distribution summary (histogram + shape stats)                      */
/* ------------------------------------------------------------------ */
export function computeTabDistributionSummary(i: Record<string, string>): ProduceResult {
  const groups = (i.groups ?? "").split(";").map((g) => rawList(g)).filter((g) => g.length > 0);
  if (groups.length === 0) throw new Error("Select at least one variable.");
  const nbins = Math.max(2, Math.min(50, Number(i.nbins ?? 10) || 10));
  const steps: ProduceResult["steps"] = [];
  const summaryRows: (string | number)[][] = [];

  groups.forEach((g, gi) => {
    const x = g.map(Number).filter((v) => Number.isFinite(v));
    const n = x.length;
    if (n === 0) return;
    const m = mean(x);
    const s = sd(x);
    const m2 = x.reduce((a, v) => a + (v - m) ** 2, 0) / n;
    const m3 = x.reduce((a, v) => a + (v - m) ** 3, 0) / n;
    const m4 = x.reduce((a, v) => a + (v - m) ** 4, 0) / n;
    const skew = n > 2 ? (m3 / m2 ** 1.5) * Math.sqrt((n * (n - 1)) / (n - 2)) : NaN;
    const kurt = n > 4 ? (((n + 1) * (m4 / m2 ** 2 - 3) + 6) * (n - 1)) / ((n - 2) * (n - 3)) : NaN;
    const seSkew = n > 2 ? Math.sqrt((6 * n * (n - 1)) / ((n - 2) * (n + 1) * (n + 3))) : NaN;
    const seKurt = n > 4 ? Math.sqrt((24 * n * (n - 1) ** 2) / ((n - 3) * (n - 2) * (n + 3) * (n + 5))) : NaN;

    const { counts, edges } = histogram(x, nbins);
    const cum = counts.map((_, a) => counts.slice(0, a + 1).reduce((t, c) => t + c, 0));
    const rows: (string | number)[][] = counts.map((c, a) => [
      `${pyG(edges[a])} – ${pyG(edges[a + 1])}`, c, Number((c / n).toFixed(4)), cum[a], Number(((cum[a] / n) * 100).toFixed(1)),
    ]);
    const shapeRows: (string | number)[][] = [
      ["N", n], ["Mean", Number(m.toFixed(4))], ["Std Dev", Number(s.toFixed(4))],
      ["Skewness", Number.isNaN(skew) ? "—" : Number(skew.toFixed(4))],
      ["SE Skewness", Number.isNaN(seSkew) ? "—" : Number(seSkew.toFixed(4))],
      ["Kurtosis", Number.isNaN(kurt) ? "—" : Number(kurt.toFixed(4))],
      ["SE Kurtosis", Number.isNaN(seKurt) ? "—" : Number(seKurt.toFixed(4))],
    ];
    steps.push({ num: gi + 1, title: `Distribution summary — variable ${gi + 1}`, table: { columns: ["Interval", "Freq", "Rel freq", "Cum freq", "Cum %"], data: rows } });
    steps.push({ num: gi + 1, title: `Shape statistics — variable ${gi + 1}`, table: { columns: ["Statistic", "Value"], data: shapeRows } });
    summaryRows.push([`Variable ${gi + 1}`, n, Number(m.toFixed(4)), Number(s.toFixed(4)), Number.isNaN(skew) ? "—" : Number(skew.toFixed(4))]);
  });

  const columns = ["Variable", "N", "Mean", "SD", "Skewness"];
  return { steps, summary: { columns, data: summaryRows }, summaryCsv: toCsv(columns, summaryRows), summaryCsvFilename: "distribution_summary.csv" };
}

/* ------------------------------------------------------------------ */
/* 2×2 contingency table (first two levels, Yates chi-square)          */
/* ------------------------------------------------------------------ */
export function computeTabCrosstab2x2(i: Record<string, string>): ProduceResult {
  const { rows, cols, t } = crosstab(rawList(i.r1 ?? ""), rawList(i.r2 ?? ""));
  if (rows.length < 2 || cols.length < 2) throw new Error("Both variables must have at least 2 levels.");
  const tab = t.slice(0, 2).map((r) => r.slice(0, 2));
  const [rl, cl] = [rows.slice(0, 2), cols.slice(0, 2)];
  const n = tab.flat().reduce((a, b) => a + b, 0);
  const { chi2, df, expected } = chiSquare(tab, true);
  const pChi = 1 - chi2CDF(chi2, df);
  const cramersV = Math.sqrt(chi2 / (n * 1));
  const [[a, b], [c, d]] = tab;
  const orVal = b > 0 && c > 0 ? (a * d) / (b * c) : Infinity;
  const fisherP = fisherTwoSided(a, b, c, d);

  const steps = [
    { num: 1, title: "Observed 2×2 table", table: { columns: ["", ...cl, "Total"], data: [[rl[0], a, b, a + b], [rl[1], c, d, c + d], ["Total", a + c, b + d, n]] } },
    { num: 2, title: "Expected frequencies", table: { columns: ["", ...cl], data: [[rl[0], ...expected[0].map((v) => Number(v.toFixed(2)))], [rl[1], ...expected[1].map((v) => Number(v.toFixed(2)))]] } },
    { num: 3, title: "Pearson χ² (Yates corrected)", formula: `$$\\chi^2 = \\sum \\frac{(|O-E|-0.5)^2}{E} = ${fmt(chi2)}, \\quad df = ${df}$$` },
    { num: 4, title: "p-value", formula: `$$p = ${fmt6(pChi)}$$` },
    { num: 5, title: "Effect sizes", formula: `$$\\text{Cramér's } V = ${fmt(cramersV)}, \\quad OR = ${Number.isFinite(orVal) ? fmt(orVal) : "\\infty"}$$` },
    { num: 6, title: "Fisher's exact p", formula: `$$p_{Fisher} = ${fmt6(fisherP)}$$` },
  ];

  const columns = ["Statistic", "Value"];
  const data: (string | number)[][] = [
    ["χ²", fmt(chi2)], ["df", df], ["p-value", fmt6(pChi)],
    ["Cramér's V", fmt(cramersV)],
    ["Odds ratio", Number.isFinite(orVal) ? fmt(orVal) : "∞"],
    ["Fisher p", fmt6(fisherP)], ["N", n],
  ];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "crosstab_2x2_results.csv" };
}

/* ------------------------------------------------------------------ */
/* R×C contingency table                                               */
/* ------------------------------------------------------------------ */
export function computeTabCrosstabRxc(i: Record<string, string>): ProduceResult {
  const { rows, cols, t } = crosstab(rawList(i.r1 ?? ""), rawList(i.r2 ?? ""));
  if (rows.length < 2 || cols.length < 2) throw new Error("Both variables must have at least 2 levels.");
  const r = rows.length;
  const c = cols.length;
  const n = t.flat().reduce((a, b) => a + b, 0);
  const { chi2, df, expected } = chiSquare(t, true);
  const pChi = 1 - chi2CDF(chi2, df);
  const minDim = Math.min(r, c);
  const cramersV = n > 0 && minDim > 1 ? Math.sqrt(chi2 / (n * (minDim - 1))) : 0;

  const steps = [
    { num: 1, title: "Observed R×C table", table: { columns: ["", ...cols, "Total"], data: rows.map((rl, a) => [rl, ...t[a], t[a].reduce((x, y) => x + y, 0)]) } },
    { num: 2, title: "Expected frequencies", table: { columns: ["", ...cols], data: rows.map((rl, a) => [rl, ...expected[a].map((v) => Number(v.toFixed(2)))]) } },
    { num: 3, title: "Pearson χ²", formula: `$$\\chi^2 = ${fmt(chi2)}, \\quad df = ${df}$$` },
    { num: 4, title: "p-value", formula: `$$p = ${fmt6(pChi)}$$` },
    { num: 5, title: "Cramér's V", formula: `$$V = ${fmt(cramersV)}$$` },
  ];

  const columns = ["Statistic", "Value"];
  const data: (string | number)[][] = [
    ["χ²", fmt(chi2)], ["df", df], ["p-value", fmt6(pChi)],
    ["Cramér's V", fmt(cramersV)], ["N", n], ["Dims", `${r} × ${c}`],
  ];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "crosstab_rxc_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Odds ratio & relative risk                                          */
/* ------------------------------------------------------------------ */
export function computeTabOddsRatio(i: Record<string, string>): ProduceResult {
  const exposure = rawList(i.r1 ?? "");
  const outcome = rawList(i.r2 ?? "");
  const l1 = [...new Set(exposure)].sort();
  const l2 = [...new Set(outcome)].sort();
  if (l1.length !== 2 || l2.length !== 2) throw new Error("Both variables must have exactly 2 levels.");
  const t = [
    [0, 0],
    [0, 0],
  ];
  const n = Math.min(exposure.length, outcome.length);
  for (let a = 0; a < n; a++) t[l1.indexOf(exposure[a])][l2.indexOf(outcome[a])]++;
  const a = t[1][1];
  const b = t[1][0];
  const c = t[0][1];
  const d = t[0][0];
  const total = a + b + c + d;
  const orVal = b > 0 && c > 0 ? (a * d) / (b * c) : Infinity;
  const orSe = Math.min(a, b, c, d) > 0 ? Math.sqrt(1 / a + 1 / b + 1 / c + 1 / d) : Infinity;
  const orLo = Number.isFinite(orSe) ? Math.exp(Math.log(orVal) - 1.96 * orSe) : NaN;
  const orHi = Number.isFinite(orSe) ? Math.exp(Math.log(orVal) + 1.96 * orSe) : NaN;
  const rr = a + b > 0 && c + d > 0 ? a / (a + b) / (c / (c + d)) : Infinity;
  const rrSe = Math.min(a, b, c, d) > 0 ? Math.sqrt(1 / a - 1 / (a + b) + 1 / c - 1 / (c + d)) : Infinity;
  const rrLo = Number.isFinite(rrSe) ? Math.exp(Math.log(rr) - 1.96 * rrSe) : NaN;
  const rrHi = Number.isFinite(rrSe) ? Math.exp(Math.log(rr) + 1.96 * rrSe) : NaN;
  const { chi2, df } = chiSquare([[a, b], [c, d]], true);
  const pVal = 1 - chi2CDF(chi2, df);

  const steps = [
    { num: 1, title: "2×2 table (exposure × outcome)", table: { columns: ["", ...l2], data: [[l1[0], c, d], [l1[1], a, b]] } },
    { num: 2, title: "Odds ratio", formula: `$$OR = \\frac{ad}{bc} = ${Number.isFinite(orVal) ? fmt(orVal) : "\\infty"}, \\quad \\text{95\\% CI } [${Number.isFinite(orLo) ? fmt(orLo) : "—"}, ${Number.isFinite(orHi) ? fmt(orHi) : "—"}]$$` },
    { num: 3, title: "Relative risk", formula: `$$RR = ${Number.isFinite(rr) ? fmt(rr) : "\\infty"}, \\quad \\text{95\\% CI } [${Number.isFinite(rrLo) ? fmt(rrLo) : "—"}, ${Number.isFinite(rrHi) ? fmt(rrHi) : "—"}]$$` },
    { num: 4, title: "Attributable risk and NNT", formula: `$$AR = ${(a / (a + b) - c / (c + d)).toFixed(4)}, \\quad NNT = ${a / (a + b) > c / (c + d) ? (1 / (a / (a + b) - c / (c + d))).toFixed(1) : "—"}$$` },
    { num: 5, title: "χ² test (Yates)", formula: `$$\\chi^2 = ${fmt(chi2)}, \\quad p = ${fmt6(pVal)}$$` },
  ];

  const columns = ["Measure", "Value"];
  const data: (string | number)[][] = [
    ["OR", Number.isFinite(orVal) ? fmt(orVal) : "∞"],
    ["OR 95% CI", Number.isFinite(orLo) ? `[${fmt(orLo)}, ${fmt(orHi)}]` : "—"],
    ["RR", Number.isFinite(rr) ? fmt(rr) : "∞"],
    ["RR 95% CI", Number.isFinite(rrLo) ? `[${fmt(rrLo)}, ${fmt(rrHi)}]` : "—"],
    ["χ²", fmt(chi2)], ["p-value", fmt6(pVal)], ["N", total],
  ];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "odds_ratio_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Effect sizes (two groups; first two sorted levels)                  */
/* ------------------------------------------------------------------ */
export function computeTabEffectSizes(i: Record<string, string>): ProduceResult {
  const mat = parseMatrix(i.rows ?? "");
  const gRaw = rawList(i.group ?? "");
  const nTotal = Math.min(mat.length, gRaw.length);
  const groups = [...new Set(gRaw.slice(0, nTotal))].sort((a, b) => (String(a) < String(b) ? -1 : 1));
  if (groups.length < 2) throw new Error("Grouping variable must have at least 2 levels.");
  const g1 = groups[0];
  const g2 = groups[1];
  const p = mat[0].length;
  const steps: ProduceResult["steps"] = [];
  const summaryRows: (string | number)[][] = [];

  for (let j = 0; j < p; j++) {
    const s1 = mat.slice(0, nTotal).filter((_, a) => gRaw[a] === g1).map((r) => r[j]);
    const s2 = mat.slice(0, nTotal).filter((_, a) => gRaw[a] === g2).map((r) => r[j]);
    if (s1.length < 2 || s2.length < 2) continue;
    const n1 = s1.length;
    const n2 = s2.length;
    const m1 = mean(s1);
    const m2 = mean(s2);
    const s1std = sd(s1);
    const s2std = sd(s2);
    const pooledSd = Math.sqrt(((n1 - 1) * s1std ** 2 + (n2 - 1) * s2std ** 2) / (n1 + n2 - 2));
    const cohensD = pooledSd > 0 ? (m1 - m2) / pooledSd : 0;
    const hedgesG = n1 + n2 > 2 ? cohensD * (1 - 3 / (4 * (n1 + n2) - 9)) : cohensD;
    const glassDelta = s2std > 0 ? (m1 - m2) / s2std : 0;
    const tStat = (m1 - m2) / (pooledSd * Math.sqrt(1 / n1 + 1 / n2));
    const tP = 2 * (1 - tCDF(Math.abs(tStat), n1 + n2 - 2));
    const cles = pooledSd > 0 ? normalCDF(cohensD / Math.SQRT2) : 0.5;

    const rows: (string | number)[][] = [
      ["Group 1", String(g1)], ["Group 2", String(g2)],
      ["N₁", n1], ["N₂", n2],
      ["Mean₁", Number(m1.toFixed(4))], ["Mean₂", Number(m2.toFixed(4))],
      ["SD₁", Number(s1std.toFixed(4))], ["SD₂", Number(s2std.toFixed(4))],
      ["Cohen's d", Number(cohensD.toFixed(4))],
      ["Hedges' g", Number(hedgesG.toFixed(4))],
      ["Glass's Δ", Number(glassDelta.toFixed(4))],
      ["CLES", Number(cles.toFixed(4))],
      ["t-statistic", Number(tStat.toFixed(3))],
      ["p-value", fmt6(tP)],
    ];
    steps.push({ num: j + 1, title: `Effect sizes — variable ${j + 1} (${g1} vs ${g2})`, table: { columns: ["Metric", "Value"], data: rows } });
    summaryRows.push([`Var ${j + 1}`, Number(cohensD.toFixed(4)), Number(hedgesG.toFixed(4)), Number(glassDelta.toFixed(4)), fmt6(tP)]);
  }

  const columns = ["Variable", "Cohen's d", "Hedges' g", "Glass's Δ", "p-value"];
  return { steps, summary: { columns, data: summaryRows }, summaryCsv: toCsv(columns, summaryRows), summaryCsvFilename: "effect_sizes.csv" };
}

/* ------------------------------------------------------------------ */
/* Outlier detection (IQR or z-score)                                  */
/* ------------------------------------------------------------------ */
export function computeTabOutliers(i: Record<string, string>): ProduceResult {
  const groups = (i.groups ?? "").split(";").map((g) => rawList(g)).filter((g) => g.length > 0);
  if (groups.length === 0) throw new Error("Select at least one variable.");
  const method = i.method || "iqr";
  const threshold = Number(i.threshold ?? 1.5) || 1.5;
  const steps: ProduceResult["steps"] = [];
  const summaryRows: (string | number)[][] = [];

  groups.forEach((g, gi) => {
    const x = g.map(Number).filter((v) => Number.isFinite(v));
    const n = x.length;
    if (n < 4) return;
    let mask: boolean[];
    let methodLabel: string;
    let q1 = 0;
    let q3 = 0;
    let iqr = 0;
    let lo = 0;
    let hi = 0;
    if (method === "zscore") {
      const m = mean(x);
      const s = Math.sqrt(x.reduce((a, v) => a + (v - m) ** 2, 0) / n);
      mask = x.map((v) => Math.abs((v - m) / s) > threshold);
      methodLabel = `Z-score > ${threshold}`;
    } else {
      const sorted = [...x].sort((a, b) => a - b);
      q1 = quantile(sorted, 0.25);
      q3 = quantile(sorted, 0.75);
      iqr = q3 - q1;
      lo = q1 - threshold * iqr;
      hi = q3 + threshold * iqr;
      mask = x.map((v) => v < lo || v > hi);
      methodLabel = `IQR × ${threshold}`;
    }
    const nOut = mask.filter(Boolean).length;
    const kept = x.filter((_, a) => !mask[a]);
    const rows: (string | number)[][] = [
      ["Variable", `Variable ${gi + 1}`], ["Method", methodLabel], ["N (valid)", n],
      ["Outliers found", nOut], ["Outlier %", `${((nOut / n) * 100).toFixed(1)}%`],
      ["Mean (excl. outliers)", nOut < n ? Number(mean(kept).toFixed(4)) : "—"],
      ["SD (excl. outliers)", nOut < n && kept.length > 1 ? Number(sd(kept).toFixed(4)) : "—"],
    ];
    if (method === "iqr") {
      rows.push(["Q1", Number(q1.toFixed(4))], ["Q3", Number(q3.toFixed(4))], ["IQR", Number(iqr.toFixed(4))], ["Lower fence", Number(lo.toFixed(4))], ["Upper fence", Number(hi.toFixed(4))]);
    }
    steps.push({ num: gi + 1, title: `Outlier summary — variable ${gi + 1}`, table: { columns: ["Metric", "Value"], data: rows } });
    summaryRows.push([`Variable ${gi + 1}`, methodLabel, n, nOut]);
  });

  const columns = ["Variable", "Method", "N", "Outliers"];
  return { steps, summary: { columns, data: summaryRows }, summaryCsv: toCsv(columns, summaryRows), summaryCsvFilename: "outliers.csv" };
}

/* ------------------------------------------------------------------ */
/* Regression coefficients (OLS)                                       */
/* ------------------------------------------------------------------ */
export function computeTabRegressionCoefficients(i: Record<string, string>): ProduceResult {
  const y = rawList(i.y ?? "").map(Number);
  const X = parseMatrix(i.rows ?? "");
  const n = Math.min(y.length, X.length);
  const k = X.length > 0 ? X[0].length : 0;
  if (k < 1) throw new Error("Select at least one predictor.");
  if (n < k + 2) throw new Error("Insufficient data for regression.");

  const includeIntercept = (i.include_intercept ?? "true") !== "false" && i.include_intercept !== "0";
  const p = includeIntercept ? k + 1 : k;
  const design: number[][] = [];
  for (let a = 0; a < n; a++) {
    const row = includeIntercept ? [1, ...X[a]] : X[a].slice();
    design.push(row);
  }
  const names = (includeIntercept ? ["Intercept"] : []).concat(Array.from({ length: k }, (_, j) => `X${j + 1}`));

  const XtX: number[][] = Array.from({ length: p }, () => Array(p).fill(0));
  const Xty: number[] = Array(p).fill(0);
  for (let a = 0; a < n; a++) {
    for (let r = 0; r < p; r++) {
      Xty[r] += design[a][r] * y[a];
      for (let c = 0; c < p; c++) XtX[r][c] += design[a][r] * design[a][c];
    }
  }
  const XtXinv = invert(XtX);
  const beta = Array(p).fill(0);
  for (let r = 0; r < p; r++) for (let c = 0; c < p; c++) beta[r] += XtXinv[r][c] * Xty[c];
  const yHat = design.map((row) => row.reduce((s, v, r) => s + v * beta[r], 0));
  const resid = y.slice(0, n).map((v, a) => v - yHat[a]);
  const dfResid = n - p;
  const sse = resid.reduce((s, r) => s + r * r, 0);
  const mse = dfResid > 0 ? sse / dfResid : 0;
  const se = XtXinv.map((row, r) => Math.sqrt(mse * row[r]));
  const tVals = beta.map((b, r) => b / se[r]);
  const pVals = tVals.map((t) => 2 * (1 - tCDF(Math.abs(t), dfResid)));
  const ciLo = beta.map((b, r) => b - 1.96 * se[r]);
  const ciHi = beta.map((b, r) => b + 1.96 * se[r]);

  const yMean = mean(y.slice(0, n));
  const sst = y.slice(0, n).reduce((s, v) => s + (v - yMean) ** 2, 0);
  const r2 = sst > 0 ? 1 - sse / sst : 0;
  const adjR2 = n > k + 1 ? 1 - ((1 - r2) * (n - 1)) / (n - k - 1) : r2;
  const fStat = dfResid > 0 && k > 0 ? (sst - sse) / k / (sse / dfResid) : 0;
  const fP = dfResid > 0 ? 1 - fCDF(fStat, k, dfResid) : NaN;

  const coefRows: (string | number)[][] = names.map((nm, r) => [
    nm, Number(beta[r].toFixed(4)), Number(se[r].toFixed(4)), Number(tVals[r].toFixed(3)),
    fmt6(pVals[r]), Number(ciLo[r].toFixed(4)), Number(ciHi[r].toFixed(4)),
  ]);

  const steps = [
    { num: 1, title: "OLS coefficients", table: { columns: ["Predictor", "β", "SE", "t", "p", "95% CI low", "95% CI high"], data: coefRows }, csv_data: toCsv(["Predictor", "β", "SE", "t", "p", "CI low", "CI high"], coefRows), csv_filename: "regression_coefficients.csv" },
    { num: 2, title: "Model fit", formula: `$$R^2 = ${fmt(r2)}, \\quad R^2_{adj} = ${fmt(adjR2)}$$` },
    { num: 3, title: "F-test", formula: `$$F(${k}, ${dfResid}) = ${fmt(fStat)}, \\quad p = ${fmt6(fP)}$$` },
    { num: 4, title: "Residual standard error", formula: `$$\\hat{\\sigma} = ${fmt(Math.sqrt(mse))}$$` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [
    ["R²", fmt(r2)], ["Adjusted R²", fmt(adjR2)], ["F", fmt(fStat)], ["F p-value", fmt6(fP)],
    ["Residual SE", fmt(Math.sqrt(mse))], ["N", n], ["Predictors", k],
  ];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "regression_coefficients_fit.csv" };
}

/* ------------------------------------------------------------------ */
/* Pivot table                                                         */
/* ------------------------------------------------------------------ */
export function computeTabPivot(i: Record<string, string>): ProduceResult {
  const r1 = rawList(i.r1 ?? "");
  const r2 = rawList(i.r2 ?? "");
  const vals = rawList(i.v ?? "").map(Number);
  const n = Math.min(r1.length, r2.length, vals.length);
  if (n === 0) throw new Error("No valid data.");
  const agg = i.aggfunc || "mean";
  const rowLabels = [...new Set(r1.slice(0, n))].sort();
  const colLabels = [...new Set(r2.slice(0, n))].sort();
  const cells: number[][][] = Array.from({ length: rowLabels.length }, () => Array.from({ length: colLabels.length }, () => []));
  for (let a = 0; a < n; a++) cells[rowLabels.indexOf(r1[a])][colLabels.indexOf(r2[a])].push(vals[a]);

  const aggregate = (arr: number[]): number | string => {
    if (arr.length === 0) return "";
    if (agg === "sum") return mean(arr) * arr.length;
    if (agg === "count") return arr.length;
    if (agg === "min") return Math.min(...arr);
    if (agg === "max") return Math.max(...arr);
    if (agg === "median") {
      const s = [...arr].sort((a, b) => a - b);
      const mid = Math.floor(s.length / 2);
      return s.length % 2 ? s[mid] : (s[mid - 1] + s[mid]) / 2;
    }
    if (agg === "std") {
      const m = mean(arr);
      return arr.length > 1 ? Math.sqrt(arr.reduce((q, v) => q + (v - m) ** 2, 0) / (arr.length - 1)) : 0;
    }
    return mean(arr);
  };

  const rows: (string | number)[][] = rowLabels.map((rl, a) => [rl, ...cells[a].map((c) => aggregate(c))]);
  const steps = [
    { num: 1, title: `Pivot: values by row × column (${agg})`, table: { columns: ["", ...colLabels], data: rows } },
  ];
  const columns = ["Row", ...colLabels];
  return { steps, summary: { columns, data: rows }, summaryCsv: toCsv(columns, rows), summaryCsvFilename: "pivot.csv" };
}

/* ------------------------------------------------------------------ */
/* Multiple testing correction                                         */
/* ------------------------------------------------------------------ */
export function computeTabMultipleTesting(i: Record<string, string>): ProduceResult {
  const mat = parseMatrix(i.rows ?? "");
  const gRaw = rawList(i.group ?? "");
  const n = Math.min(mat.length, gRaw.length);
  const groups = [...new Set(gRaw.slice(0, n))].sort();
  if (groups.length < 2) throw new Error("Grouping variable must have at least 2 levels.");
  const g1 = groups[0];
  const g2 = groups[1];
  const p = mat[0].length;
  const raw = i.corrections || "all";
  const requested = raw === "all" ? ["bonferroni", "holm", "bh"] : raw.split(";");

  const pvals: (number | null)[] = [];
  for (let j = 0; j < p; j++) {
    const s1 = mat.slice(0, n).filter((_, a) => gRaw[a] === g1).map((r) => r[j]);
    const s2 = mat.slice(0, n).filter((_, a) => gRaw[a] === g2).map((r) => r[j]);
    if (s1.length < 2 || s2.length < 2) {
      pvals.push(null);
      continue;
    }
    const m1 = mean(s1);
    const m2 = mean(s2);
    const v1 = s1.reduce((q, v) => q + (v - m1) ** 2, 0) / (s1.length - 1);
    const v2 = s2.reduce((q, v) => q + (v - m2) ** 2, 0) / (s2.length - 1);
    const sp = Math.sqrt(((s1.length - 1) * v1 + (s2.length - 1) * v2) / (s1.length + s2.length - 2));
    const t = (m1 - m2) / (sp * Math.sqrt(1 / s1.length + 1 / s2.length));
    pvals.push(2 * (1 - tCDF(Math.abs(t), s1.length + s2.length - 2)));
  }
  const valid = pvals.map((v, j) => (v == null ? -1 : j)).filter((j) => j >= 0);
  const m = valid.length;
  const validP = valid.map((j) => pvals[j]!);
  const order = validP.map((_, a) => a).sort((a, b) => validP[a] - validP[b]);

  const corrected: Record<string, (number | null)[]> = {};
  if (requested.includes("bonferroni")) corrected["Bonferroni"] = pvals.map((v) => (v == null ? null : Math.min(v * m, 1)));
  if (requested.includes("holm")) {
    const holm = Array(m).fill(0);
    order.forEach((vIdx, rank) => { holm[vIdx] = Math.min((m - rank) * validP[vIdx], 1); });
    for (let a = 1; a < order.length; a++) if (holm[order[a]] < holm[order[a - 1]]) holm[order[a]] = holm[order[a - 1]];
    const arr: (number | null)[] = pvals.map(() => null);
    valid.forEach((j, vIdx) => (arr[j] = holm[vIdx]));
    corrected["Holm"] = arr;
  }
  if (requested.includes("bh")) {
    const bh = Array(m).fill(0);
    order.forEach((vIdx, rank) => { bh[vIdx] = Math.min((validP[vIdx] * m) / (rank + 1), 1); });
    for (let a = order.length - 2; a >= 0; a--) if (bh[order[a]] > bh[order[a + 1]]) bh[order[a]] = bh[order[a + 1]];
    const arr: (number | null)[] = pvals.map(() => null);
    valid.forEach((j, vIdx) => (arr[j] = bh[vIdx]));
    corrected["Benjamini-Hochberg"] = arr;
  }

  const labels = Object.keys(corrected);
  const rows: (string | number)[][] = pvals.map((v, j) => [
    `Var ${j + 1}`,
    v == null ? "—" : fmt6(v),
    ...labels.map((lab) => (corrected[lab][j] == null ? "—" : fmt6(corrected[lab][j]!))),
  ]);
  const steps = [
    { num: 1, title: "Uncorrected p-values", table: { columns: ["Variable", "p-value"], data: pvals.map((v, j) => [`Var ${j + 1}`, v == null ? "—" : fmt6(v)]) } },
    { num: 2, title: "Corrected p-values", table: { columns: ["Variable", "p", ...labels], data: rows } },
  ];
  const columns = ["Variable", "p", ...labels];
  return { steps, summary: { columns, data: rows }, summaryCsv: toCsv(columns, rows), summaryCsvFilename: "multiple_testing.csv" };
}

/* ------------------------------------------------------------------ */
/* One-way ANOVA (table)                                               */
/* ------------------------------------------------------------------ */
export function computeTabAnova(i: Record<string, string>): ProduceResult {
  const yRaw = rawList(i.y ?? "");
  const gRaw = rawList(i.group ?? "");
  const n = Math.min(yRaw.length, gRaw.length);
  const labels = [...new Set(gRaw.slice(0, n))].sort();
  const groups = labels.map((l) => yRaw.slice(0, n).filter((_, a) => gRaw[a] === l).map(Number));
  const valid = groups.filter((g) => g.length > 0);
  if (valid.length < 2) throw new Error("Need at least 2 groups.");
  const nTotal = valid.reduce((s, g) => s + g.length, 0);
  const k = valid.length;
  const grand = mean(valid.flat());
  const ssBetween = valid.reduce((s, g) => s + g.length * (mean(g) - grand) ** 2, 0);
  const ssWithin = valid.reduce((s, g) => { const m = mean(g); return s + g.reduce((q, v) => q + (v - m) ** 2, 0); }, 0);
  const ssTotal = ssBetween + ssWithin;
  const dfB = k - 1;
  const dfW = nTotal - k;
  const msB = ssBetween / dfB;
  const msW = ssWithin / dfW;
  const fStat = msW > 0 ? msB / msW : 0;
  const pVal = 1 - fCDF(fStat, dfB, dfW);
  const etaSq = ssTotal > 0 ? ssBetween / ssTotal : 0;
  const alpha = 0.05;

  const rows: (string | number)[][] = [
    ["Between groups", Number(ssBetween.toFixed(4)), dfB, Number(msB.toFixed(4)), Number(fStat.toFixed(3)), fmt6(pVal), Number(etaSq.toFixed(4))],
    ["Within groups", Number(ssWithin.toFixed(4)), dfW, Number(msW.toFixed(4)), "", "", ""],
    ["Total", Number(ssTotal.toFixed(4)), nTotal - 1, "", "", "", ""],
  ];
  const groupRows: (string | number)[][] = valid.map((g, a) => [labels[a], g.length, Number(mean(g).toFixed(4)), Number((g.length > 1 ? Math.sqrt(g.reduce((q, v) => q + (v - mean(g)) ** 2, 0) / (g.length - 1)) : 0)).toFixed(4)]);

  const steps = [
    { num: 1, title: "ANOVA table", table: { columns: ["Source", "SS", "df", "MS", "F", "p", "η²"], data: rows } },
    { num: 2, title: "Group statistics", table: { columns: ["Group", "N", "Mean", "SD"], data: groupRows } },
    { num: 3, title: "Decision", formula: pVal < alpha ? `$F(${dfB}, ${dfW}) = ${fmt(fStat)}, p = ${fmt6(pVal)} < \\alpha \\rightarrow \\text{reject } H_0$.` : `$F(${dfB}, ${dfW}) = ${fmt(fStat)}, p = ${fmt6(pVal)} \\geq \\alpha \\rightarrow \\text{fail to reject } H_0$.` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [["F", fmt(fStat)], ["df1", dfB], ["df2", dfW], ["p-value", fmt6(pVal)], ["η²", fmt(etaSq)]];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "anova_table_results.csv" };
}
