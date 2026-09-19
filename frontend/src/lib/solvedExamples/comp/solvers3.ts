// Third batch: Mann-Kendall trend and simple linear regression.
import {
  parseNums,
  fmt,
  fmt6,
  f,
  toCsv,
  tCDF,
  normalCDF,
} from "../math";
import type { ProduceResult } from "./types";
import { mean, requireSample, requireEqualLength } from "./util";

/* ------------------------------------------------------------------ */
/* Mann-Kendall trend test                                             */
/* ------------------------------------------------------------------ */
export function computeMannKendall(i: Record<string, string>): ProduceResult {
  const vals = parseNums(i.x ?? "");
  requireSample(vals, 3, "Series");
  const n = vals.length;
  let S = 0;
  const pairsTable: (string | number)[][] = [];
  for (let a = 0; a < n; a++) {
    for (let b = a + 1; b < n; b++) {
      const d = Math.sign(vals[b] - vals[a]);
      S += d;
      if (a < 5 && b < 8) pairsTable.push([`${a + 1},${b + 1}`, f(vals[a], 2), f(vals[b], 2), d > 0 ? "+" : d < 0 ? "−" : "0"]);
    }
  }
  const tieCounts: Record<number, number> = {};
  for (const v of vals) tieCounts[v] = (tieCounts[v] || 0) + 1;
  let tieCorrection = 0;
  for (const t of Object.values(tieCounts)) {
    if (t > 1) tieCorrection += t * (t - 1) * (2 * t + 5);
  }
  const varS = (n * (n - 1) * (2 * n + 5) - tieCorrection) / 18;
  const Z = S > 0 ? (S - 1) / Math.sqrt(varS) : S < 0 ? (S + 1) / Math.sqrt(varS) : 0;
  const p_value = 2 * (1 - normalCDF(Math.abs(Z)));
  const slopes: number[] = [];
  for (let a = 0; a < n; a++) {
    for (let b = a + 1; b < n; b++) {
      slopes.push((vals[b] - vals[a]) / (b - a));
    }
  }
  slopes.sort((x, y) => x - y);
  const theilSen = slopes[Math.floor(slopes.length / 2)];
  const alpha = 0.05;

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{No monotonic trend} \\quad \\text{vs} \\quad H_1: \\text{Monotonic trend exists}$$` },
    { num: 2, title: "Pairwise signs (sample)", table: { columns: ["(i,j)", "x_i", "x_j", "sign(x_j − x_i)"], data: pairsTable } },
    { num: 3, title: "S statistic", formula: `$$S = \\sum_{i<j} \\text{sign}(x_j - x_i) = ${S}$$` },
    { num: 4, title: "Tie correction", formula: `$$\\text{Tie correction term} = ${tieCorrection}$$` },
    { num: 5, title: "Variance of S", formula: `$$\\text{Var}(S) = \\frac{${n} \\times ${n - 1} \\times ${2 * n + 5} - ${tieCorrection}}{18} = ${fmt(varS)}$$` },
    { num: 6, title: "Z-statistic", formula: `$$Z = ${fmt(Z)}$$` },
    { num: 7, title: "p-value", formula: `$$p = 2 \\times P(Z > |${fmt(Z)}|) = ${fmt6(p_value)}$$` },
    { num: 8, title: "Theil-Sen slope", formula: `$$\\hat{\\beta} = \\text{median}\\left(\\frac{x_j - x_i}{j - i}\\right) = ${fmt(theilSen)}$$` },
    {
      num: 9, title: "Decision",
      formula: p_value < alpha
        ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. A significant trend exists.`
        : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. No significant trend.`,
    },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [
    ["n", n], ["S", S], ["Var(S)", fmt(varS)],
    ["Z", fmt(Z)], ["p-value", fmt6(p_value)], ["Theil-Sen slope", fmt(theilSen)],
  ];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "mann_kendall_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Simple linear regression (x1 = predictor X, x2 = outcome Y)         */
/* ------------------------------------------------------------------ */
export function computeSLR(i: Record<string, string>): ProduceResult {
  const xs = parseNums(i.x1 ?? "");
  const ys = parseNums(i.x2 ?? "");
  requireSample(xs, 3, "Predictor");
  requireEqualLength(xs, ys);
  const n = xs.length;
  const xMean = mean(xs);
  const yMean = mean(ys);
  let Sxy = 0;
  let Sxx = 0;
  for (let k = 0; k < n; k++) {
    Sxy += (xs[k] - xMean) * (ys[k] - yMean);
    Sxx += (xs[k] - xMean) ** 2;
  }
  const b1 = Sxy / Sxx;
  const b0 = yMean - b1 * xMean;
  let SSE = 0;
  let SST = 0;
  for (let k = 0; k < n; k++) {
    SSE += (ys[k] - (b0 + b1 * xs[k])) ** 2;
    SST += (ys[k] - yMean) ** 2;
  }
  const R2 = 1 - SSE / SST;
  const se_b1 = Math.sqrt(SSE / ((n - 2) * Sxx));
  const t_stat = b1 / se_b1;
  const df = n - 2;
  const p_value = 2 * (1 - tCDF(Math.abs(t_stat), df));
  const alpha = 0.05;

  const rows: (string | number)[][] = [];
  for (let k = 0; k < n; k++) {
    const yhat = b0 + b1 * xs[k];
    rows.push([k + 1, f(xs[k], 2), f(ys[k], 2), f(xs[k] - xMean, 4), f(ys[k] - yMean, 4), f(yhat, 4), f(ys[k] - yhat, 4)]);
  }

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\beta_1 = 0 \\quad \\text{vs} \\quad H_1: \\beta_1 \\neq 0$$` },
    { num: 2, title: "Data and deviations", table: { columns: ["i", "x_i", "y_i", "x_i−x̄", "y_i−ȳ", "ŷ_i", "e_i"], data: rows.slice(0, 15) }, csv_data: toCsv(["i", "x_i", "y_i", "x_i−x̄", "y_i−ȳ", "ŷ_i", "e_i"], rows), csv_filename: "slr_data.csv" },
    { num: 3, title: "Means", formula: `$$\\bar{x} = ${fmt(xMean)}, \\quad \\bar{y} = ${fmt(yMean)}$$` },
    { num: 4, title: "Slope", formula: `$$b_1 = \\frac{${f(Sxy, 4)}}{${f(Sxx, 4)}} = ${fmt(b1)}$$` },
    { num: 5, title: "Intercept", formula: `$$b_0 = \\bar{y} - b_1 \\bar{x} = ${fmt(b0)}$$` },
    { num: 6, title: "Regression equation", formula: `$$\\hat{y} = ${fmt(b0)} + ${fmt(b1)} \\, x$$` },
    { num: 7, title: "R²", formula: `$$R^2 = 1 - \\frac{${fmt(SSE)}}{${fmt(SST)}} = ${fmt(R2)}$$` },
    { num: 8, title: "SE of slope", formula: `$$SE_{b_1} = ${fmt(se_b1)}$$` },
    { num: 9, title: "t-statistic", formula: `$$t = \\frac{${fmt(b1)}}{${fmt(se_b1)}} = ${fmt(t_stat)}$$` },
    { num: 10, title: "Degrees of freedom", formula: `$$df = n - 2 = ${df}$$` },
    { num: 11, title: "p-value", formula: `$$p = 2 \\times P(T_{${df}} > |${fmt(t_stat)}|) = ${fmt6(p_value)}$$` },
    {
      num: 12, title: "Decision",
      formula: p_value < alpha
        ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. There is a significant linear relationship.`
        : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. No significant linear relationship.`,
    },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [
    ["n", n], ["b₀", fmt(b0)], ["b₁", fmt(b1)],
    ["R²", fmt(R2)], ["t", fmt(t_stat)], ["df", df], ["p-value", fmt6(p_value)],
  ];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "slr_results.csv" };
}
