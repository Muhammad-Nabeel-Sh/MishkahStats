// Sign test (one-sample), chi-square 2×2 and Stuart-Maxwell. Tabulation solvers
// moved to `steps/tabulation.ts`.
import { comb, fmt, fmt6, toCsv, chi2CDF } from "../math";
import type { ProduceResult } from "./types";

function rawList(raw: string): string[] {
  if (!raw.trim()) return [];
  return raw
    .split(",")
    .map((s) => s.trim())
    .filter((s) => s.length > 0);
}

function binomTestTwoSided(k: number, n: number, p: number): number {
  const pmf = (i: number) => comb(n, i) * p ** i * (1 - p) ** (n - i);
  const pk = pmf(k);
  let total = 0;
  for (let i = 0; i <= n; i++) if (pmf(i) <= pk + 1e-12) total += pmf(i);
  return Math.min(total, 1);
}

function invert(M: number[][]): number[][] {
  const n = M.length;
  const A = M.map((r, i) => [...r, ...Array.from({ length: n }, (_, j) => (i === j ? 1 : 0))]);
  for (let col = 0; col < n; col++) {
    let pivot = col;
    for (let r = col + 1; r < n; r++) if (Math.abs(A[r][col]) > Math.abs(A[pivot][col])) pivot = r;
    if (Math.abs(A[pivot][col]) < 1e-12) throw new Error("Singular matrix.");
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

export function computeSignTestOneSample(i: Record<string, string>): ProduceResult {
  const x = rawList(i.x ?? "").map(Number);
  if (x.length < 2) throw new Error("Need at least 2 observations.");
  const theta = Number(i.theta ?? 0);
  const diffs = x.map((v) => v - theta);
  const nPos = diffs.filter((d) => d > 0).length;
  const nNeg = diffs.filter((d) => d < 0).length;
  const nTotal = nPos + nNeg;
  const pSig = nTotal > 0 ? binomTestTwoSided(Math.max(nPos, nNeg), nTotal, 0.5) : 1;
  const alpha = 0.05;

  const steps = [
    { num: 1, title: "Count signs", formula: `$$\\theta_0 = ${theta}, \\quad n_{total} = ${nTotal}, \\quad +: ${nPos}, \\quad -: ${nNeg}$$` },
    { num: 2, title: "Test statistic", formula: `$$S = \\max(S^+, S^-) = ${Math.max(nPos, nNeg)}$$` },
    { num: 3, title: "Exact p-value (binomial, p = 0.5)", formula: `$$p = ${fmt6(pSig)}$$` },
    { num: 4, title: "Decision", formula: pSig < alpha ? `$p = ${fmt6(pSig)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. Median differs from ${theta}.` : `$p = ${fmt6(pSig)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$.` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [
    ["n (non-zero)", nTotal], ["Positive", nPos], ["Negative", nNeg],
    ["p-value", fmt6(pSig)], ["Proportion positive", nTotal ? fmt(nPos / nTotal, 3) : "—"],
  ];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "sign_test_results.csv" };
}

export function computeChiSquare2x2C(i: Record<string, string>): ProduceResult {
  const l1 = [...new Set(rawList(i.r1 ?? ""))].sort();
  const l2 = [...new Set(rawList(i.r2 ?? ""))].sort();
  if (l1.length !== 2 || l2.length !== 2) throw new Error("Requires two binary variables (2×2 table).");
  const { t } = crosstab(rawList(i.r1 ?? ""), rawList(i.r2 ?? ""));
  const n = t.flat().reduce((a, b) => a + b, 0);
  const rowT = t.map((r) => r.reduce((a, b) => a + b, 0));
  const colT = [0, 1].map((c) => t.reduce((s, r) => s + r[c], 0));
  const expected = t.map((r, a) => r.map((_, c) => (rowT[a] * colT[c]) / n));
  let chi2 = 0;
  for (let a = 0; a < 2; a++) for (let c = 0; c < 2; c++) {
    const diff = Math.max(0, Math.abs(t[a][c] - expected[a][c]) - 0.5);
    chi2 += (diff * diff) / expected[a][c];
  }
  const p = 1 - chi2CDF(chi2, 1);
  const phi = n > 0 ? Math.sqrt(chi2 / n) : 0;
  const alpha = 0.05;

  const steps = [
    { num: 1, title: "Contingency table", table: { columns: ["", ...l2], data: [[l1[0], t[0][0], t[0][1]], [l1[1], t[1][0], t[1][1]]] } },
    { num: 2, title: "Pearson χ² (Yates corrected)", formula: `$$\\chi^2 = \\sum \\frac{(|O-E|-0.5)^2}{E} = ${fmt(chi2)}, \\quad df = 1$$` },
    { num: 3, title: "p-value", formula: `$$p = ${fmt6(p)}$$` },
    { num: 4, title: "Effect size φ", formula: `$$\\phi = \\sqrt{\\chi^2/n} = ${fmt(phi)}$$` },
    { num: 5, title: "Decision", formula: p < alpha ? `$p = ${fmt6(p)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. Association is significant.` : `$p = ${fmt6(p)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$.` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [["χ²", fmt(chi2)], ["df", 1], ["p-value", fmt6(p)], ["φ", fmt(phi)], ["N", n]];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "chi_square_2x2_results.csv" };
}

export function computeStuartMaxwellC(i: Record<string, string>): ProduceResult {
  const { rows, cols, t } = crosstab(rawList(i.r1 ?? ""), rawList(i.r2 ?? ""));
  const k = t.length;
  if (rows.length !== cols.length || k < 3) throw new Error("Stuart-Maxwell needs ≥3 shared categories.");
  const rowM = t.map((r) => r.reduce((a, b) => a + b, 0));
  const colM = Array.from({ length: k }, (_, c) => t.reduce((s, r) => s + r[c], 0));
  const d = rowM.map((v, a) => v - colM[a]);
  const V: number[][] = Array.from({ length: k }, () => Array(k).fill(0));
  for (let a = 0; a < k; a++) {
    for (let b = 0; b < k; b++) {
      V[a][b] = a === b ? rowM[a] + colM[a] - 2 * t[a][a] : -(t[a][b] + t[b][a]);
    }
  }
  const Vr = V.slice(0, k - 1).map((r) => r.slice(0, k - 1));
  const dr = d.slice(0, k - 1);
  const Vrinv = invert(Vr);
  const chi2 = dr.reduce((s, _, a) => s + dr[a] * Vrinv[a].reduce((q, v, b) => q + v * dr[b], 0), 0);
  const df = k - 1;
  const p = chi2 > 0 ? 1 - chi2CDF(chi2, df) : 1;
  const n = t.flat().reduce((a, b) => a + b, 0);
  const alpha = 0.05;

  const steps = [
    { num: 1, title: "Paired contingency table", table: { columns: ["", ...cols], data: rows.map((rl, a) => [rl, ...t[a]]) } },
    { num: 2, title: "Stuart-Maxwell statistic", formula: `$$\\chi^2 = d^\\top V^{-1} d = ${fmt(chi2)}, \\quad df = ${df}$$` },
    { num: 3, title: "p-value", formula: `$$p = ${fmt6(p)}$$` },
    { num: 4, title: "Decision", formula: p < alpha ? `$p = ${fmt6(p)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. Marginal distributions differ.` : `$p = ${fmt6(p)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$.` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [["χ²", fmt(chi2)], ["df", df], ["p-value", fmt6(p)], ["Categories", k], ["N", n]];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "stuart_maxwell_results.csv" };
}
