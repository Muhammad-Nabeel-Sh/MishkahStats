// Eleventh batch: Cox proportional hazards, Hotelling's T² and PCA.
// Matched to the engine (regression.py, parametric.py, misc.py).
import { fmt, fmt6, f, toCsv, chi2CDF, fCDF } from "../math";
import type { ProduceResult } from "./types";
import { mean } from "./util";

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

/* ------------------------------------------------------------------ */
/* Cox proportional hazards (single covariate, Breslow partial lik.)   */
/* ------------------------------------------------------------------ */
export function computeCox(i: Record<string, string>): ProduceResult {
  const t = rawList(i.time ?? "").map(Number);
  const e = rawList(i.event ?? "").map(Number);
  const x = rawList(i.x ?? "").map(Number);
  const n = Math.min(t.length, e.length, x.length);
  if (n < 15) throw new Error("Need at least 15 complete observations.");
  if (t.slice(0, n).some((v) => v < 0) || e.slice(0, n).some((v) => v !== 0 && v !== 1)) {
    throw new Error("Time must be non-negative and event must be 0/1.");
  }
  const tt = t.slice(0, n);
  const ee = e.slice(0, n);
  const xx = x.slice(0, n);

  const negPll = (beta: number): number => {
    const order = tt.map((_, a) => a).sort((a, b) => tt[a] - tt[b]);
    const risk = order.map((a) => Math.exp(beta * xx[a]));
    const totalRisk = risk.slice();
    for (let a = totalRisk.length - 2; a >= 0; a--) totalRisk[a] += totalRisk[a + 1];
    let sum = 0;
    for (let k = 0; k < order.length; k++) {
      const a = order[k];
      if (ee[a]) sum += beta * xx[a] - Math.log(Math.max(totalRisk[k], 1e-12));
    }
    return -sum;
  };

  // Golden-section minimisation on [-5, 5] (mirrors minimize_scalar bounded).
  const phi = (Math.sqrt(5) - 1) / 2;
  let lo = -5;
  let hi = 5;
  let c = hi - phi * (hi - lo);
  let d = lo + phi * (hi - lo);
  let fc = negPll(c);
  let fd = negPll(d);
  for (let iter = 0; iter < 200 && hi - lo > 1e-9; iter++) {
    if (fc < fd) {
      hi = d;
      d = c;
      fd = fc;
      c = hi - phi * (hi - lo);
      fc = negPll(c);
    } else {
      lo = c;
      c = d;
      fc = fd;
      d = lo + phi * (hi - lo);
      fd = negPll(d);
    }
  }
  const beta = (lo + hi) / 2;
  const hr = Math.exp(beta);
  const lrStat = 2 * (negPll(0) - negPll(beta));
  const p_value = 1 - chi2CDF(lrStat, 1);
  const events = ee.reduce((a, b) => a + b, 0);
  const alpha = 0.05;

  const steps = [
    { num: 1, title: "Model", formula: `$$h(t) = h_0(t)\\exp(\\beta x)$$` },
    { num: 2, title: "Partial-likelihood fit", formula: `$$\\hat{\\beta} = ${fmt(beta)}, \\quad \\text{HR} = e^{\\hat{\\beta}} = ${fmt(hr)}$$` },
    { num: 3, title: "Likelihood-ratio statistic", formula: `$$LR = 2(\\ell(\\hat{\\beta}) - \\ell(0)) = ${fmt(lrStat)}$$` },
    { num: 4, title: "p-value", formula: `$$p = P(\\chi^2_1 > ${fmt(lrStat)}) = ${fmt6(p_value)}$$` },
    { num: 5, title: "Decision", formula: p_value < alpha ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. Significant effect on survival.` : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$.` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [
    ["N", n], ["Events", events], ["β", fmt(beta)], ["HR", fmt(hr)],
    ["LR χ²", fmt(lrStat)], ["p-value", fmt6(p_value)],
  ];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "cox_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Hotelling's T² (two groups, p dependent variables)                  */
/* ------------------------------------------------------------------ */
function invert(M: number[][]): number[][] {
  const n = M.length;
  const A = M.map((r, i) => [...r, ...Array.from({ length: n }, (_, j) => (i === j ? 1 : 0))]);
  for (let col = 0; col < n; col++) {
    let pivot = col;
    for (let r = col + 1; r < n; r++) if (Math.abs(A[r][col]) > Math.abs(A[pivot][col])) pivot = r;
    if (Math.abs(A[pivot][col]) < 1e-12) throw new Error("Pooled covariance matrix is singular; try fewer variables or more rows.");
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

export function computeHotellingC(i: Record<string, string>): ProduceResult {
  const mat = parseMatrix(i.rows ?? "");
  const gRaw = rawList(i.group ?? "");
  const nAll = Math.min(mat.length, gRaw.length);
  if (nAll < 2) throw new Error("Need complete observations.");
  const p = mat[0].length;
  if (p < 2) throw new Error("Hotelling's T² needs at least 2 dependent variables.");
  const groupsIn = [...new Set(gRaw.slice(0, nAll))];
  const g1 = i.group1 && groupsIn.includes(i.group1) ? i.group1 : groupsIn[0];
  const g2 = i.group2 && groupsIn.includes(i.group2) && i.group2 !== g1 ? i.group2 : groupsIn.find((l) => l !== g1);
  if (!g1 || !g2) throw new Error("Grouping variable has fewer than 2 distinct levels.");

  const rows1: number[][] = [];
  const rows2: number[][] = [];
  for (let a = 0; a < nAll; a++) {
    if (gRaw[a] === g1) rows1.push(mat[a]);
    else if (gRaw[a] === g2) rows2.push(mat[a]);
  }
  const n1 = rows1.length;
  const n2 = rows2.length;
  if (n1 < 3 || n2 < 3) throw new Error("Each group needs at least 3 complete observations.");

  const cov = (rows: number[][], m: number[]) => {
    const S: number[][] = Array.from({ length: p }, () => Array(p).fill(0));
    for (const row of rows) {
      for (let a = 0; a < p; a++) for (let b = 0; b < p; b++) S[a][b] += (row[a] - m[a]) * (row[b] - m[b]);
    }
    for (let a = 0; a < p; a++) for (let b = 0; b < p; b++) S[a][b] /= rows.length - 1;
    return S;
  };
  const colMean = (rows: number[][]) => Array.from({ length: p }, (_, j) => mean(rows.map((r) => r[j])));
  const mean1 = colMean(rows1);
  const mean2 = colMean(rows2);
  const diff = mean1.map((v, j) => v - mean2[j]);
  const S1 = cov(rows1, mean1);
  const S2 = cov(rows2, mean2);
  const Sp = S1.map((r, a) => r.map((_, b) => ((n1 - 1) * S1[a][b] + (n2 - 1) * S2[a][b]) / (n1 + n2 - 2)));
  const SpInv = invert(Sp);
  const quad = diff.reduce((s, _, a) => s + diff[a] * SpInv[a].reduce((t, v, b) => t + v * diff[b], 0), 0);
  const T2 = ((n1 * n2) / (n1 + n2)) * quad;
  const fStat = ((n1 + n2 - p - 1) / (p * (n1 + n2 - 2))) * T2;
  const p_value = 1 - fCDF(fStat, p, n1 + n2 - p - 1);
  const alpha = 0.05;

  const steps = [
    { num: 1, title: "Group means", table: { columns: ["Variable", String(g1), String(g2)], data: Array.from({ length: p }, (_, j) => [`V${j + 1}`, f(mean1[j], 3), f(mean2[j], 3)]) } },
    { num: 2, title: "Pooled covariance and T²", formula: `$$T^2 = \\frac{n_1 n_2}{n_1+n_2}\\,\\bar{d}^{\\top} S_p^{-1}\\bar{d} = ${fmt(T2)}$$` },
    { num: 3, title: "F approximation", formula: `$$F = \\frac{n_1+n_2-p-1}{p(n_1+n_2-2)}T^2 = ${fmt(fStat)}, \\quad df = (${p}, ${n1 + n2 - p - 1})$$` },
    { num: 4, title: "p-value", formula: `$$p = ${fmt6(p_value)}$$` },
    { num: 5, title: "Decision", formula: p_value < alpha ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. Mean vectors differ.` : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$.` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [["T²", fmt(T2)], ["F", fmt(fStat)], ["df1", p], ["df2", n1 + n2 - p - 1], ["p-value", fmt6(p_value)]];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "hotelling_results.csv" };
}

/* ------------------------------------------------------------------ */
/* PCA (standardized; Jacobi eigen-decomposition)                      */
/* ------------------------------------------------------------------ */
function jacobiEigen(Ain: number[][]): { values: number[]; vectors: number[][] } {
  const n = Ain.length;
  const A = Ain.map((r) => r.slice());
  const V: number[][] = Array.from({ length: n }, (_, a) => Array.from({ length: n }, (_, b) => (a === b ? 1 : 0)));
  for (let iter = 0; iter < 100; iter++) {
    let p = 0;
    let q = 1;
    let max = 0;
    for (let a = 0; a < n; a++) {
      for (let b = a + 1; b < n; b++) {
        if (Math.abs(A[a][b]) > max) {
          max = Math.abs(A[a][b]);
          p = a;
          q = b;
        }
      }
    }
    if (max < 1e-12) break;
    const theta = (A[q][q] - A[p][p]) / (2 * A[p][q]);
    const t = Math.sign(theta || 1) / (Math.abs(theta) + Math.sqrt(theta * theta + 1));
    const c = 1 / Math.sqrt(t * t + 1);
    const s = t * c;
    for (let k = 0; k < n; k++) {
      const akp = A[k][p];
      const akq = A[k][q];
      A[k][p] = c * akp - s * akq;
      A[k][q] = s * akp + c * akq;
    }
    for (let k = 0; k < n; k++) {
      const apk = A[p][k];
      const aqk = A[q][k];
      A[p][k] = c * apk - s * aqk;
      A[q][k] = s * apk + c * aqk;
    }
    for (let k = 0; k < n; k++) {
      const vkp = V[k][p];
      const vkq = V[k][q];
      V[k][p] = c * vkp - s * vkq;
      V[k][q] = s * vkp + c * vkq;
    }
  }
  const pairs = A.map((r, a) => ({ value: r[a], vec: V.map((row) => row[a]) }));
  pairs.sort((x, y) => y.value - x.value);
  return { values: pairs.map((x) => x.value), vectors: pairs.map((x) => x.vec) };
}

export function computePCAC(i: Record<string, string>): ProduceResult {
  const X = parseMatrix(i.rows ?? "");
  const n = X.length;
  const p = n > 0 ? X[0].length : 0;
  if (p < 2) throw new Error("Need at least 2 variables.");
  if (n < 3) throw new Error("Need at least 3 complete observations.");

  const means = Array.from({ length: p }, (_, j) => mean(X.map((r) => r[j])));
  const stds = Array.from({ length: p }, (_, j) =>
    Math.sqrt(X.reduce((s, r) => s + (r[j] - means[j]) ** 2, 0) / n),
  );
  const Z = X.map((r) => r.map((v, j) => (v - means[j]) / stds[j]));
  const M: number[][] = Array.from({ length: p }, () => Array(p).fill(0));
  for (const z of Z) for (let a = 0; a < p; a++) for (let b = 0; b < p; b++) M[a][b] += z[a] * z[b];
  for (let a = 0; a < p; a++) for (let b = 0; b < p; b++) M[a][b] /= n - 1;

  const { values, vectors } = jacobiEigen(M);
  const total = values.reduce((a, b) => a + b, 0);
  const ratios = values.map((v) => v / total);
  const cum = ratios.map((_, a) => ratios.slice(0, a + 1).reduce((s, r) => s + r, 0));
  const nKeep = values.filter((v) => v > 1).length || 1;

  const eigRows: (string | number)[][] = values.map((v, a) => [`PC${a + 1}`, fmt(v), `${(ratios[a] * 100).toFixed(1)}%`, `${(cum[a] * 100).toFixed(1)}%`]);
  const loadRows: (string | number)[][] = Array.from({ length: p }, (_, j) => [
    `V${j + 1}`,
    ...values.map((v, a) => fmt(vectors[a][j] * Math.sqrt(v))),
  ]);

  const steps = [
    { num: 1, title: "Standardized PCA", subresult: `${n} observations, ${p} variables.` },
    { num: 2, title: "Eigenvalues & variance explained", table: { columns: ["Component", "Eigenvalue", "Variance %", "Cumulative %"], data: eigRows } },
    { num: 3, title: "Component loadings", table: { columns: ["Variable", ...values.map((_, a) => `PC${a + 1}`)], data: loadRows } },
    { num: 4, title: "Kaiser criterion", subresult: `${nKeep} component(s) have eigenvalue > 1; total variance explained ${(cum[cum.length - 1] * 100).toFixed(1)}%.` },
  ];

  const columns = ["Component", "Eigenvalue", "Variance %", "Cumulative %"];
  const data: (string | number)[][] = values.map((v, a) => [`PC${a + 1}`, fmt(v), `${(ratios[a] * 100).toFixed(1)}%`, `${(cum[a] * 100).toFixed(1)}%`]);
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "pca_results.csv" };
}
