// Fifth batch: regression family (MLR, logistic, Poisson, negative binomial,
// ordinal/multinomial logistic) and Bland-Altman agreement.
import {
  parseNums,
  fmt,
  fmt6,
  f,
  toCsv,
  tCDF,
  fCDF,
  normalCDF,
} from "../math";
import type { ProduceResult } from "./types";
import { requireSample, requireEqualLength } from "./util";

/* ------------------------------------------------------------------ */
/* Multiple linear regression (y, x1, x2)                              */
/* ------------------------------------------------------------------ */
export function computeMLR(i: Record<string, string>): ProduceResult {
  const y = parseNums(i.y ?? "");
  const x1 = parseNums(i.x1 ?? "");
  const x2 = parseNums(i.x2 ?? "");
  requireSample(y, 4, "Outcome");
  requireEqualLength(y, x1);
  requireEqualLength(y, x2);
  const n = y.length;
  const X: number[][] = y.map((_, k) => [1, x1[k], x2[k]]);
  const p = 3;
  const XtX: number[][] = Array.from({ length: p }, () => Array(p).fill(0));
  const Xty: number[] = Array(p).fill(0);
  for (let k = 0; k < n; k++) {
    for (let j = 0; j < p; j++) {
      Xty[j] += X[k][j] * y[k];
      for (let m = 0; m < p; m++) XtX[j][m] += X[k][j] * X[k][m];
    }
  }
  const det3 = (m: number[][]) =>
    m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1]) -
    m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0]) +
    m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]);
  const inv3 = (m: number[][]): number[][] => {
    const d = det3(m);
    return [
      [(m[1][1] * m[2][2] - m[1][2] * m[2][1]) / d, (m[0][2] * m[2][1] - m[0][1] * m[2][2]) / d, (m[0][1] * m[1][2] - m[0][2] * m[1][1]) / d],
      [(m[1][2] * m[2][0] - m[1][0] * m[2][2]) / d, (m[0][0] * m[2][2] - m[0][2] * m[2][0]) / d, (m[0][2] * m[1][0] - m[0][0] * m[1][2]) / d],
      [(m[1][0] * m[2][1] - m[1][1] * m[2][0]) / d, (m[0][1] * m[2][0] - m[0][0] * m[2][1]) / d, (m[0][0] * m[1][1] - m[0][1] * m[1][0]) / d],
    ];
  };
  const XtXinv = inv3(XtX);
  const b: number[] = Array(p).fill(0);
  for (let j = 0; j < p; j++) for (let m = 0; m < p; m++) b[j] += XtXinv[j][m] * Xty[m];
  const yMean = y.reduce((a, c) => a + c, 0) / n;
  let SSE = 0;
  let SST = 0;
  for (let k = 0; k < n; k++) {
    let yi = 0;
    for (let j = 0; j < p; j++) yi += b[j] * X[k][j];
    SSE += (y[k] - yi) ** 2;
    SST += (y[k] - yMean) ** 2;
  }
  const R2 = 1 - SSE / SST;
  const adjR2 = 1 - ((1 - R2) * (n - 1)) / (n - p);
  const MSE = SSE / (n - p);
  const MSR = (SST - SSE) / (p - 1);
  const F_stat = MSR / MSE;
  const F_p = 1 - fCDF(F_stat, p - 1, n - p);
  const se_b = Array(p).fill(0);
  const t_stats: number[] = [];
  const t_ps: number[] = [];
  for (let j = 0; j < p; j++) {
    se_b[j] = Math.sqrt(XtXinv[j][j] * MSE);
    t_stats.push(b[j] / se_b[j]);
    t_ps.push(2 * (1 - tCDF(Math.abs(b[j] / se_b[j]), n - p)));
  }
  const alpha = 0.05;

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\beta_1 = \\beta_2 = 0 \\quad \\text{vs} \\quad H_1: \\text{At least one } \\beta_j \\neq 0$$` },
    { num: 2, title: "Data", table: { columns: ["i", "y", "x₁", "x₂"], data: y.map((_, k) => [k + 1, f(y[k], 2), f(x1[k], 2), f(x2[k], 2)]) } },
    { num: 3, title: "Coefficients", formula: `$$b_0 = ${fmt(b[0])}, \\quad b_1 = ${fmt(b[1])}, \\quad b_2 = ${fmt(b[2])}$$` },
    { num: 4, title: "Regression equation", formula: `$$\\hat{y} = ${fmt(b[0])} + ${fmt(b[1])} x_1 + ${fmt(b[2])} x_2$$` },
    { num: 5, title: "R² and adjusted R²", formula: `$$R^2 = ${fmt(R2)}, \\quad R^2_{adj} = ${fmt(adjR2)}$$` },
    { num: 6, title: "ANOVA F-test", formula: `$$F = ${fmt(F_stat)}, \\quad p = ${fmt6(F_p)}$$` },
    {
      num: 7, title: "Coefficient tests",
      table: {
        columns: ["Coefficient", "Estimate", "SE", "t", "p-value"],
        data: [
          ["β₀", fmt(b[0]), fmt(se_b[0]), fmt(t_stats[0]), fmt6(t_ps[0])],
          ["β₁", fmt(b[1]), fmt(se_b[1]), fmt(t_stats[1]), fmt6(t_ps[1])],
          ["β₂", fmt(b[2]), fmt(se_b[2]), fmt(t_stats[2]), fmt6(t_ps[2])],
        ],
      },
    },
    { num: 8, title: "Decision", formula: F_p < alpha ? `$p = ${fmt6(F_p)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The model is significant.` : `$p = ${fmt6(F_p)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. The model is not significant.` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [
    ["n", n], ["p", p], ["R²", fmt(R2)], ["Adj R²", fmt(adjR2)],
    ["F", fmt(F_stat)], ["df₁", p - 1], ["df₂", n - p], ["F p-value", fmt6(F_p)],
  ];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "mlr_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Logistic regression (y = 0/1, x)                                    */
/* ------------------------------------------------------------------ */
export function computeLogistic(i: Record<string, string>): ProduceResult {
  const yArr = parseNums(i.y ?? "");
  const xArr = parseNums(i.x ?? "");
  requireSample(yArr, 3, "Outcome");
  requireEqualLength(yArr, xArr);
  const n = yArr.length;
  let b0 = 0;
  let b1 = 0;
  for (let iter = 0; iter < 30; iter++) {
    let sum_w = 0;
    let sum_wx = 0;
    let sum_wxx = 0;
    let sum_wz = 0;
    let sum_wxz = 0;
    for (let k = 0; k < n; k++) {
      const eta = b0 + b1 * xArr[k];
      const p = 1 / (1 + Math.exp(-eta));
      const w = Math.max(p * (1 - p), 1e-10);
      const z = (yArr[k] - p) / w + eta;
      sum_w += w;
      sum_wx += w * xArr[k];
      sum_wxx += w * xArr[k] * xArr[k];
      sum_wz += w * z;
      sum_wxz += w * xArr[k] * z;
    }
    const det = sum_w * sum_wxx - sum_wx * sum_wx;
    if (Math.abs(det) < 1e-15) break;
    const nb0 = (sum_wxx * sum_wz - sum_wx * sum_wxz) / det;
    const nb1 = (sum_w * sum_wxz - sum_wx * sum_wz) / det;
    if (Math.abs(nb0 - b0) < 1e-10 && Math.abs(nb1 - b1) < 1e-10) break;
    b0 = nb0;
    b1 = nb1;
  }
  const se_b1 = Math.sqrt(1 / Math.max(xArr.reduce((s, x) => {
    const p = 1 / (1 + Math.exp(-(b0 + b1 * x)));
    return s + (x - xArr.reduce((a, v) => a + v, 0) / n) ** 2 * p * (1 - p);
  }, 1e-10), 1e-10));
  const z_stat = b1 / se_b1;
  const p_value = 2 * (1 - normalCDF(Math.abs(z_stat)));
  const OR = Math.exp(b1);
  const alpha = 0.05;

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\beta_1 = 0 \\quad \\text{vs} \\quad H_1: \\beta_1 \\neq 0$$` },
    { num: 2, title: "Data", table: { columns: ["i", "y", "x"], data: yArr.map((yv, k) => [k + 1, yv, f(xArr[k], 2)]) } },
    { num: 3, title: "Fitted model", formula: `$$\\text{logit}(\\hat{p}) = ${fmt(b0)} + ${fmt(b1)} \\, x$$` },
    { num: 4, title: "Odds ratio", formula: `$$\\text{OR} = e^{\\beta_1} = e^{${fmt(b1)}} = ${fmt(OR)}$$` },
    { num: 5, title: "Wald test", formula: `$$z = ${fmt(z_stat)}$$` },
    { num: 6, title: "p-value", formula: `$$p = 2 \\times P(Z > |${fmt(z_stat)}|) = ${fmt6(p_value)}$$` },
    { num: 7, title: "Decision", formula: p_value < alpha ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The predictor is significant.` : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. The predictor is not significant.` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [["n", n], ["b₀", fmt(b0)], ["b₁", fmt(b1)], ["OR", fmt(OR)], ["z", fmt(z_stat)], ["p-value", fmt6(p_value)]];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "logistic_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Poisson regression (y = count, x)                                   */
/* ------------------------------------------------------------------ */
export function computePoisson(i: Record<string, string>): ProduceResult {
  const yArr = parseNums(i.y ?? "");
  const xArr = parseNums(i.x ?? "");
  requireSample(yArr, 3, "Outcome");
  requireEqualLength(yArr, xArr);
  const n = yArr.length;
  let b0 = 0;
  let b1 = 0;
  const iterTable: (string | number)[][] = [];
  for (let iter = 0; iter < 30; iter++) {
    let sum_w = 0;
    let sum_wx = 0;
    let sum_wxx = 0;
    let sum_wz = 0;
    let sum_wxz = 0;
    for (let k = 0; k < n; k++) {
      const eta = b0 + b1 * xArr[k];
      const mu = Math.exp(eta);
      const w = Math.max(mu, 1e-10);
      const z = (yArr[k] - mu) / mu + eta;
      sum_w += w;
      sum_wx += w * xArr[k];
      sum_wxx += w * xArr[k] * xArr[k];
      sum_wz += w * z;
      sum_wxz += w * xArr[k] * z;
    }
    const det = sum_w * sum_wxx - sum_wx * sum_wx;
    if (Math.abs(det) < 1e-15) break;
    const nb0 = (sum_wxx * sum_wz - sum_wx * sum_wxz) / det;
    const nb1 = (sum_w * sum_wxz - sum_wx * sum_wz) / det;
    iterTable.push([iter + 1, fmt(nb0), fmt(nb1)]);
    if (Math.abs(nb0 - b0) < 1e-10 && Math.abs(nb1 - b1) < 1e-10) break;
    b0 = nb0;
    b1 = nb1;
  }
  const muHat = xArr.map((x) => Math.exp(b0 + b1 * x));
  const IRR = Math.exp(b1);
  const se_b1 = Math.sqrt(1 / Math.max(xArr.reduce((s, x, k) => s + muHat[k] * x * x, 1e-10), 1e-10));
  const z_stat = b1 / se_b1;
  const p_value = 2 * (1 - normalCDF(Math.abs(z_stat)));
  let deviance = 0;
  for (let k = 0; k < n; k++) {
    if (yArr[k] > 0) deviance += 2 * (yArr[k] * Math.log(yArr[k] / muHat[k]) - (yArr[k] - muHat[k]));
  }
  const alpha = 0.05;

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\beta_1 = 0 \\quad \\text{vs} \\quad H_1: \\beta_1 \\neq 0$$` },
    { num: 2, title: "Data", table: { columns: ["i", "y", "x"], data: yArr.map((yv, k) => [k + 1, yv, f(xArr[k], 2)]) } },
    { num: 3, title: "Model", formula: `$$\\log(\\mu) = \\beta_0 + \\beta_1 x$$` },
    { num: 4, title: "IRLS iterations", table: { columns: ["Iteration", "b₀", "b₁"], data: iterTable }, csv_data: toCsv(["Iteration", "b₀", "b₁"], iterTable), csv_filename: "poisson_iterations.csv" },
    { num: 5, title: "Fitted coefficients", formula: `$$\\hat{\\beta}_0 = ${fmt(b0)}, \\quad \\hat{\\beta}_1 = ${fmt(b1)}$$` },
    { num: 6, title: "Incidence Rate Ratio", formula: `$$IRR = e^{\\hat{\\beta}_1} = ${fmt(IRR)}$$` },
    { num: 7, title: "Wald z-statistic", formula: `$$z = ${fmt(z_stat)}$$` },
    { num: 8, title: "p-value", formula: `$$p = 2 \\times P(Z > |${fmt(z_stat)}|) = ${fmt6(p_value)}$$` },
    { num: 9, title: "Deviance", formula: `$$D = ${fmt(deviance)}$$` },
    { num: 10, title: "Decision", formula: p_value < alpha ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. The predictor is significant.` : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. The predictor is not significant.` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [
    ["n", n], ["b₀", fmt(b0)], ["b₁", fmt(b1)], ["IRR", fmt(IRR)],
    ["SE(b₁)", fmt(se_b1)], ["z", fmt(z_stat)], ["p-value", fmt6(p_value)], ["Deviance", fmt(deviance)],
  ];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "poisson_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Negative binomial regression (y = count, x)                         */
/* ------------------------------------------------------------------ */
export function computeNegBinomial(i: Record<string, string>): ProduceResult {
  const yArr = parseNums(i.y ?? "");
  const xArr = parseNums(i.x ?? "");
  requireSample(yArr, 3, "Outcome");
  requireEqualLength(yArr, xArr);
  const n = yArr.length;
  const yMean = yArr.reduce((a, b) => a + b, 0) / n;
  const yVar = yArr.reduce((s, y) => s + (y - yMean) ** 2, 0) / (n - 1);
  const r_hat = yMean ** 2 / Math.max(yVar - yMean, 0.01);
  let b0 = 0;
  let b1 = 0;
  for (let iter = 0; iter < 50; iter++) {
    let sw = 0;
    let swx = 0;
    let swxx = 0;
    let swz = 0;
    let swxz = 0;
    for (let k = 0; k < n; k++) {
      const eta = b0 + b1 * xArr[k];
      const mu = Math.exp(eta);
      const w = (mu * r_hat) / (r_hat + mu);
      const z = (yArr[k] - mu) / mu + eta;
      sw += w;
      swx += w * xArr[k];
      swxx += w * xArr[k] ** 2;
      swz += w * z;
      swxz += w * xArr[k] * z;
    }
    const det = sw * swxx - swx * swx;
    if (Math.abs(det) < 1e-15) break;
    const nb0 = (swxx * swz - swx * swxz) / det;
    const nb1 = (sw * swxz - swx * swz) / det;
    if (Math.abs(nb0 - b0) < 1e-10 && Math.abs(nb1 - b1) < 1e-10) break;
    b0 = nb0;
    b1 = nb1;
  }
  const IRR = Math.exp(b1);
  const se_b1 = Math.sqrt(1 / Math.max(xArr.reduce((s, x) => {
    const mu = Math.exp(b0 + b1 * x);
    return s + (mu * x * x) / (1 + mu / r_hat);
  }, 1e-10), 1e-10));
  const z_stat = b1 / se_b1;
  const p_value = 2 * (1 - normalCDF(Math.abs(z_stat)));
  let deviance = 0;
  for (let k = 0; k < n; k++) {
    const mu = Math.exp(b0 + b1 * xArr[k]);
    deviance += 2 * (yArr[k] * Math.log(Math.max(yArr[k], 1) / mu) - (yArr[k] + r_hat) * Math.log((yArr[k] + r_hat) / (mu + r_hat)));
  }
  const alpha = 0.05;

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\beta_1 = 0 \\quad \\text{vs} \\quad H_1: \\beta_1 \\neq 0$$` },
    { num: 2, title: "Dispersion estimate", formula: `$$\\hat{r} = ${fmt(r_hat)}$$` },
    { num: 3, title: "Fitted coefficients", formula: `$$\\hat{\\beta}_0 = ${fmt(b0)}, \\quad \\hat{\\beta}_1 = ${fmt(b1)}$$` },
    { num: 4, title: "IRR", formula: `$$IRR = e^{\\hat{\\beta}_1} = ${fmt(IRR)}$$` },
    { num: 5, title: "Wald test", formula: `$$z = ${fmt(z_stat)}$$` },
    { num: 6, title: "p-value", formula: `$$p = 2 \\times P(Z > |${fmt(z_stat)}|) = ${fmt6(p_value)}$$` },
    { num: 7, title: "Deviance", formula: `$$D = ${fmt(deviance)}$$` },
    { num: 8, title: "Decision", formula: p_value < alpha ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$.` : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$.` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [
    ["n", n], ["b₀", fmt(b0)], ["b₁", fmt(b1)], ["IRR", fmt(IRR)],
    ["r̂", fmt(r_hat)], ["z", fmt(z_stat)], ["p-value", fmt6(p_value)], ["Deviance", fmt(deviance)],
  ];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "neg_binomial_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Ordinal logistic regression (y = ordinal, x)                        */
/* ------------------------------------------------------------------ */
export function computeOLogistic(i: Record<string, string>): ProduceResult {
  const yArr = parseNums(i.y ?? "");
  const xArr = parseNums(i.x ?? "");
  requireSample(yArr, 5, "Outcome");
  requireEqualLength(yArr, xArr);
  const n = yArr.length;
  const cats = [...new Set(yArr)].sort((a, b) => a - b);
  const K = cats.length;
  const cutpoints: number[] = [];
  const betas: number[] = [0];
  for (let c = 0; c < K - 1; c++) {
    const yBin = yArr.map((y) => (y <= cats[c] ? 1 : 0));
    const prop = yBin.reduce<number>((a, b) => a + b, 0) / n;
    const logitInit = prop > 0 && prop < 1 ? Math.log(prop / (1 - prop)) : 0;
    let bc = logitInit;
    let bb = 0;
    for (let iter = 0; iter < 30; iter++) {
      let sw = 0;
      let swx = 0;
      let swxx = 0;
      let swz = 0;
      let swxz = 0;
      for (let k = 0; k < n; k++) {
        const eta = bc + bb * xArr[k];
        const p = 1 / (1 + Math.exp(-eta));
        const w = Math.max(p * (1 - p), 1e-10);
        const z = (yBin[k] - p) / w + eta;
        sw += w;
        swx += w * xArr[k];
        swxx += w * xArr[k] ** 2;
        swz += w * z;
        swxz += w * xArr[k] * z;
      }
      const det = sw * swxx - swx * swx;
      if (Math.abs(det) < 1e-15) break;
      const nc = (swxx * swz - swx * swxz) / det;
      const nb = (sw * swxz - swx * swz) / det;
      if (Math.abs(nc - bc) < 1e-10 && Math.abs(nb - bb) < 1e-10) break;
      bc = nc;
      bb = nb;
    }
    cutpoints.push(bc);
    betas.push(bb);
  }
  const commonBeta = betas.length > 1 ? betas.slice(1).reduce((a, b) => a + b, 0) / (betas.length - 1) : 0;

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{Proportional odds model holds}$$` },
    { num: 2, title: "Data summary", subresult: `${n} observations, ${K} ordered categories: [${cats.join(", ")}]` },
    { num: 3, title: "Cutpoints (intercepts)", formula: cutpoints.map((c, j) => `$$\\alpha_{${j + 1}} = ${fmt(c)}$$`).join("") },
    { num: 4, title: "Common slope estimate", formula: `$$\\hat{\\beta} = ${fmt(commonBeta)}$$` },
    { num: 5, title: "Model", formula: `$$\\text{logit}(P(Y \\leq j | x)) = \\alpha_j - \\hat{\\beta} x$$` },
    { num: 6, title: "Decision", subresult: `The ordinal logistic model fits with ${K - 1} cutpoints and common slope.` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [
    ["n", n], ["K", K], ["β̂", fmt(commonBeta)],
    ...cutpoints.map((c, j) => [`α_${j + 1}`, fmt(c)] as [string, string]),
  ];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "ordinal_logistic_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Multinomial logistic regression (y = nominal, x)                    */
/* ------------------------------------------------------------------ */
export function computeMLogistic(i: Record<string, string>): ProduceResult {
  const yArr = parseNums(i.y ?? "");
  const xArr = parseNums(i.x ?? "");
  requireSample(yArr, 5, "Outcome");
  requireEqualLength(yArr, xArr);
  const n = yArr.length;
  const cats = [...new Set(yArr)].sort((a, b) => a - b);
  const K = cats.length;
  const baseline = cats[0];
  const coeffs: { cat: number; b0: number; b1: number }[] = [];
  for (let c = 1; c < K; c++) {
    const yBin = yArr.map((y) => (y === cats[c] ? 1 : 0));
    const pos = yBin.reduce<number>((a, b) => a + b, 0);
    let b0 = Math.log(Math.max(pos / Math.max(n - pos, 1), 0.01));
    let b1 = 0;
    for (let iter = 0; iter < 30; iter++) {
      let sw = 0;
      let swx = 0;
      let swxx = 0;
      let swz = 0;
      let swxz = 0;
      for (let k = 0; k < n; k++) {
        const eta = b0 + b1 * xArr[k];
        const p = 1 / (1 + Math.exp(-eta));
        const w = Math.max(p * (1 - p), 1e-10);
        const z = (yBin[k] - p) / w + eta;
        sw += w;
        swx += w * xArr[k];
        swxx += w * xArr[k] ** 2;
        swz += w * z;
        swxz += w * xArr[k] * z;
      }
      const det = sw * swxx - swx * swx;
      if (Math.abs(det) < 1e-15) break;
      const nb0 = (swxx * swz - swx * swxz) / det;
      const nb1 = (sw * swxz - swx * swz) / det;
      if (Math.abs(nb0 - b0) < 1e-10 && Math.abs(nb1 - b1) < 1e-10) break;
      b0 = nb0;
      b1 = nb1;
    }
    coeffs.push({ cat: cats[c], b0, b1 });
  }

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{No association between x and category}$$` },
    { num: 2, title: "Data summary", subresult: `${n} observations, ${K} categories: [${cats.join(", ")}], baseline = ${baseline}` },
    { num: 3, title: "Coefficients", table: { columns: ["Category vs Baseline", "β₀", "β₁"], data: coeffs.map((c) => [`${c.cat} vs ${baseline}`, fmt(c.b0), fmt(c.b1)]) } },
    ...coeffs.map((c, j) => ({
      num: 4 + j,
      title: `Logit for category ${c.cat}`,
      formula: `$$\\text{log}\\left(\\frac{P(Y=${c.cat})}{P(Y=${baseline})}\\right) = ${fmt(c.b0)} + ${fmt(c.b1)} x$$`,
    })),
    { num: 4 + coeffs.length, title: "Interpretation", subresult: `For each unit increase in x, the log-odds of the non-baseline categories vs ${baseline} changes by the respective β₁.` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [
    ["n", n], ["K", K], ["Baseline", baseline],
    ...coeffs.flatMap((c) => [
      [`${c.cat} vs ${baseline}: β₀`, fmt(c.b0)] as [string, string],
      [`${c.cat} vs ${baseline}: β₁`, fmt(c.b1)] as [string, string],
    ]),
  ];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "multinomial_logistic_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Bland-Altman (x1 = method 1, x2 = method 2)                         */
/* ------------------------------------------------------------------ */
export function computeBlandAltman(i: Record<string, string>): ProduceResult {
  const v1 = parseNums(i.x1 ?? "");
  const v2 = parseNums(i.x2 ?? "");
  requireSample(v1, 2, "Method 1");
  requireEqualLength(v1, v2);
  const n = v1.length;
  const means = v1.map((x, k) => (x + v2[k]) / 2);
  const diffs = v1.map((x, k) => x - v2[k]);
  const meanDiff = diffs.reduce((a, b) => a + b, 0) / n;
  const sdDiff = Math.sqrt(diffs.reduce((s, d) => s + (d - meanDiff) ** 2, 0) / (n - 1));
  const upperLoA = meanDiff + 1.96 * sdDiff;
  const lowerLoA = meanDiff - 1.96 * sdDiff;

  const dataTable: (string | number)[][] = v1.map((x, k) => [k + 1, f(x, 2), f(v2[k], 2), f(means[k], 2), f(diffs[k], 2)]);

  const steps = [
    { num: 1, title: "Objective", subresult: "Assess agreement between two measurement methods." },
    { num: 2, title: "Data table", table: { columns: ["i", "Method 1", "Method 2", "Mean", "Diff"], data: dataTable.slice(0, 15) }, csv_data: toCsv(["i", "Method 1", "Method 2", "Mean", "Diff"], dataTable), csv_filename: "bland_altman_data.csv" },
    { num: 3, title: "Mean difference", formula: `$$\\bar{d} = ${fmt(meanDiff)}$$` },
    { num: 4, title: "SD of differences", formula: `$$s_d = ${fmt(sdDiff)}$$` },
    { num: 5, title: "Upper Limit of Agreement", formula: `$$\\bar{d} + 1.96 s_d = ${fmt(upperLoA)}$$` },
    { num: 6, title: "Lower Limit of Agreement", formula: `$$\\bar{d} - 1.96 s_d = ${fmt(lowerLoA)}$$` },
    { num: 7, title: "Interpretation", subresult: `95% of differences lie between ${fmt(lowerLoA)} and ${fmt(upperLoA)}.` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [
    ["n", n], ["Mean difference", fmt(meanDiff)], ["SD difference", fmt(sdDiff)],
    ["Lower LoA", fmt(lowerLoA)], ["Upper LoA", fmt(upperLoA)],
  ];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "bland_altman_results.csv" };
}
