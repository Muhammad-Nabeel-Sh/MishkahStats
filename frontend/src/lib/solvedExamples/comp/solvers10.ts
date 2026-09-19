// Tenth batch: test-retest reliability, SEM/MDC, prediction intervals and
// non-inferiority. Logic matched to the engine (agreement.py, parametric.py).
import { parseNums, fmt, fmt6, f, toCsv, tCDF, tPPF } from "../math";
import type { ProduceResult } from "./types";
import { mean, sd } from "./util";

function rawList(raw: string): string[] {
  if (!raw.trim()) return [];
  return raw
    .split(",")
    .map((s) => s.trim())
    .filter((s) => s.length > 0);
}

/* ------------------------------------------------------------------ */
/* Intra-rater (test-retest) reliability — x1 = test, x2 = retest      */
/* ------------------------------------------------------------------ */
export function computeIntraRater(i: Record<string, string>): ProduceResult {
  const x = parseNums(i.x1 ?? "");
  const y = parseNums(i.x2 ?? "");
  const n = Math.min(x.length, y.length);
  if (n < 5) throw new Error("Need at least 5 paired observations.");

  const diff = x.slice(0, n).map((xi, a) => xi - y[a]);
  const meanDiff = mean(diff);
  const sdDiff = sd(diff);
  const seDiff = sdDiff / Math.sqrt(n);
  const meanAbs = diff.reduce((s, d) => s + Math.abs(d), 0) / n;

  const xm = mean(x.slice(0, n));
  const ym = mean(y.slice(0, n));
  let sxy = 0;
  let sxx = 0;
  let syy = 0;
  for (let a = 0; a < n; a++) {
    sxy += (x[a] - xm) * (y[a] - ym);
    sxx += (x[a] - xm) ** 2;
    syy += (y[a] - ym) ** 2;
  }
  const r = sxy / Math.sqrt(sxx * syy);
  const tR = r * Math.sqrt((n - 2) / (1 - r * r));
  const pR = 2 * (1 - tCDF(Math.abs(tR), n - 2));

  const loaUpper = meanDiff + 1.96 * sdDiff;
  const loaLower = meanDiff - 1.96 * sdDiff;
  const outside = diff.filter((d) => d > loaUpper || d < loaLower).length;

  const tPaired = meanDiff / seDiff;
  const pPaired = 2 * (1 - tCDF(Math.abs(tPaired), n - 1));
  const alpha = 0.05;

  const steps = [
    { num: 1, title: "Test-retest statistics", subresult: `n = ${n} paired observations.` },
    { num: 2, title: "Pearson correlation", formula: `$$r = ${fmt(r)}, \\quad p = ${fmt6(pR)}$$` },
    { num: 3, title: "Bias (mean difference)", formula: `$$\\bar{d} = ${fmt(meanDiff)}, \\quad s_d = ${fmt(sdDiff)}, \\quad \\text{MAD} = ${fmt(meanAbs)}$$` },
    { num: 4, title: "Bland-Altman limits of agreement", formula: `$$[${fmt(loaLower)}, \\ ${fmt(loaUpper)}], \\quad ${outside}/${n} \\text{ outside}$$` },
    { num: 5, title: "Paired t-test (systematic bias)", formula: `$$t = ${fmt(tPaired)}, \\quad p = ${fmt6(pPaired)}$$` },
    { num: 6, title: "Interpretation", subresult: Math.abs(meanDiff) > 0 && pPaired < alpha ? "Systematic bias detected." : r > 0.75 ? `Good test-retest reliability (r = ${fmt(r)}).` : `Moderate test-retest reliability (r = ${fmt(r)}).` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [
    ["n", n], ["Pearson r", fmt(r)], ["p-value (r ≠ 0)", fmt6(pR)],
    ["Mean difference", fmt(meanDiff)], ["SD of differences", fmt(sdDiff)],
    ["Mean absolute difference", fmt(meanAbs)], ["Paired t p-value", fmt6(pPaired)],
    ["Upper LoA", fmt(loaUpper)], ["Lower LoA", fmt(loaLower)],
    ["Outside LoA", `${outside} / ${n}`],
  ];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "intra_rater_results.csv" };
}

/* ------------------------------------------------------------------ */
/* SEM & MDC (rows = subjects × measurements)                          */
/* ------------------------------------------------------------------ */
export function computeSemMdc(i: Record<string, string>): ProduceResult {
  const rows = (i.rows ?? "")
    .split(";")
    .map((r) => parseNums(r))
    .filter((r) => r.length > 0);
  if (rows.length < 2 || rows[0].length < 2) {
    throw new Error("SEM/MDC requires at least 2 measurements.");
  }
  const nSubj = rows.length;
  const nObs = rows[0].length;
  const flat = rows.flat();
  const grand = mean(flat);
  const rowMeans = rows.map((r) => mean(r));
  const ssSubj = nObs * rowMeans.reduce((s, m) => s + (m - grand) ** 2, 0);
  const ssTotal = flat.reduce((s, v) => s + (v - grand) ** 2, 0);
  const ssWithin = ssTotal - ssSubj;
  const msWithin = nSubj > 1 && nObs > 1 ? ssWithin / (nSubj * (nObs - 1)) : 0;
  const sdPooled = Math.sqrt(rows.reduce((s, r) => s + sd(r) ** 2, 0) / nObs);
  const msSubj = ssSubj / (nSubj - 1);
  let icc = msWithin > 0 ? (msSubj - msWithin) / (msSubj + (nObs - 1) * msWithin) : 0;
  icc = Math.max(-1, Math.min(1, icc));
  const semAbs = icc < 1 ? sdPooled * Math.sqrt(1 - icc) : 0;
  const zCrit = 1.959963984540054; // norm.ppf(0.975)
  const mdcAbs = zCrit * Math.sqrt(2) * semAbs;
  const semRel = Math.abs(grand) > 1e-12 ? (semAbs / Math.abs(grand)) * 100 : Infinity;
  const mdcRel = Math.abs(grand) > 1e-12 ? (mdcAbs / Math.abs(grand)) * 100 : Infinity;
  const mdcPct = sdPooled > 1e-12 ? (mdcAbs / sdPooled) * 100 : Infinity;

  const steps = [
    { num: 1, title: "Measurement error model", subresult: `${nSubj} subjects × ${nObs} measurements.` },
    { num: 2, title: "ICC and pooled SD", formula: `$$ICC = ${fmt(icc)}, \\quad SD_{pooled} = ${fmt(sdPooled)}$$` },
    { num: 3, title: "Standard error of measurement", formula: `$$SEM = SD_{pooled}\\sqrt{1-ICC} = ${fmt(semAbs)}$$` },
    { num: 4, title: "Minimal detectable change", formula: `$$MDC = 1.96\\sqrt{2}\\,SEM = ${fmt(mdcAbs)}$$` },
    { num: 5, title: "Relative measures", formula: `$$SEM\\% = ${fmt(semRel)}\\%, \\quad MDC\\% = ${fmt(mdcRel)}\\%, \\quad MDC(\\%\\ SD) = ${fmt(mdcPct)}\\%)$$` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [
    ["ICC", fmt(icc)], ["Pooled SD", fmt(sdPooled)],
    ["SEM (absolute)", fmt(semAbs)], ["SEM (relative %)", fmt(semRel) + "%"],
    ["MDC (absolute)", fmt(mdcAbs)], ["MDC (relative %)", fmt(mdcRel) + "%"],
    ["MDC (% of SD)", fmt(mdcPct) + "%"],
  ];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "sem_mdc_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Prediction interval (y = dv, x = predictor)                         */
/* ------------------------------------------------------------------ */
export function computePredictionIntervalC(i: Record<string, string>): ProduceResult {
  const y = parseNums(i.y ?? "");
  const x = parseNums(i.x ?? "");
  const n = Math.min(x.length, y.length);
  if (n < 4) throw new Error("Need at least 4 complete observations.");
  const xs = x.slice(0, n);
  const ys = y.slice(0, n);
  const xMean = mean(xs);
  const yMean = mean(ys);
  let sxx = 0;
  let sxy = 0;
  for (let a = 0; a < n; a++) {
    sxx += (xs[a] - xMean) ** 2;
    sxy += (xs[a] - xMean) * (ys[a] - yMean);
  }
  const b1 = sxy / sxx;
  const b0 = yMean - b1 * xMean;
  const yPred = xs.map((xv) => b0 + b1 * xv);
  let ssRes = 0;
  let ssTot = 0;
  for (let a = 0; a < n; a++) {
    ssRes += (ys[a] - yPred[a]) ** 2;
    ssTot += (ys[a] - yMean) ** 2;
  }
  const mse = ssRes / (n - 2);
  const r2 = ssTot > 0 ? 1 - ssRes / ssTot : 0;
  const tCrit = tPPF(0.975, n - 2);
  const piLow = xs.map((xv, a) => yPred[a] - tCrit * Math.sqrt(mse * (1 + 1 / n + (xv - xMean) ** 2 / sxx)));
  const piHigh = xs.map((xv, a) => yPred[a] + tCrit * Math.sqrt(mse * (1 + 1 / n + (xv - xMean) ** 2 / sxx)));
  const meanWidth = piHigh.reduce((s, h, a) => s + (h - piLow[a]), 0) / n;

  const rows: (string | number)[][] = xs.slice(0, 20).map((xv, a) => [a + 1, f(xv, 3), f(yPred[a], 3), f(piLow[a], 3), f(piHigh[a], 3)]);

  const steps = [
    { num: 1, title: "Fitted regression", formula: `$$\\hat{y} = ${fmt(b0)} + ${fmt(b1)} x$$` },
    { num: 2, title: "Residual standard error", formula: `$$RMSE = \\sqrt{MSE} = ${fmt(Math.sqrt(mse))}$$` },
    { num: 3, title: "Prediction interval", formula: `$$\\hat{y} \\pm t_{${n - 2}}^{*}\\sqrt{MSE\\left(1 + \\tfrac{1}{n} + \\tfrac{(x-\\bar{x})^2}{\\sum (x_i-\\bar{x})^2}\\right)}$$` },
    { num: 4, title: "Prediction intervals (first 20)", table: { columns: ["Row", "x", "Predicted", "PI lower", "PI upper"], data: rows }, csv_data: toCsv(["Row", "x", "Predicted", "PI lower", "PI upper"], rows), csv_filename: "prediction_intervals.csv" },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [
    ["n", n], ["R²", fmt(r2)], ["RMSE", fmt(Math.sqrt(mse))],
    ["Mean PI width", fmt(meanWidth)],
  ];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "prediction_interval_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Non-inferiority test (y = dv, group labels)                         */
/* ------------------------------------------------------------------ */
export function computeNonInferiorityC(i: Record<string, string>): ProduceResult {
  const y = parseNums(i.y ?? "");
  const gRaw = rawList(i.group ?? "");
  const nAll = Math.min(y.length, gRaw.length);
  if (nAll < 4) throw new Error("Need at least 4 complete observations.");
  const groupsIn = [...new Set(gRaw.slice(0, nAll))];
  const g1 = i.group1 && groupsIn.includes(i.group1) ? i.group1 : groupsIn[0];
  const g2 = i.group2 && groupsIn.includes(i.group2) && i.group2 !== g1 ? i.group2 : groupsIn.find((l) => l !== g1);
  if (!g1 || !g2) throw new Error("Grouping variable has fewer than 2 distinct levels.");
  const margin = Number(i.margin ?? 1);
  if (!(margin > 0)) throw new Error("Non-inferiority margin must be positive.");

  const a1: number[] = [];
  const a2: number[] = [];
  for (let a = 0; a < nAll; a++) {
    if (gRaw[a] === g1) a1.push(y[a]);
    else if (gRaw[a] === g2) a2.push(y[a]);
  }
  const n1 = a1.length;
  const n2 = a2.length;
  if (n1 < 2 || n2 < 2) throw new Error("Each group needs at least 2 observations.");
  const m1 = mean(a1);
  const m2 = mean(a2);
  const s1 = sd(a1);
  const s2 = sd(a2);
  const sp = Math.sqrt(((n1 - 1) * s1 ** 2 + (n2 - 1) * s2 ** 2) / (n1 + n2 - 2));
  const se = sp * Math.sqrt(1 / n1 + 1 / n2);
  const diff = m1 - m2;
  const dfT = n1 + n2 - 2;
  const tStat = (diff + margin) / se;
  const pNi = 1 - tCDF(tStat, dfT);
  const tCrit = tPPF(1 - 0.05, dfT);
  const ciLow = diff - tCrit * se;
  const ciHigh = diff + tCrit * se;
  const isNi = ciLow > -margin;
  const tRef = diff / se;
  const pRef = 2 * (1 - tCDF(Math.abs(tRef), dfT));

  const steps = [
    { num: 1, title: "Group statistics", table: { columns: ["Group", "n", "Mean", "SD"], data: [[String(g1), n1, f(m1, 3), f(s1, 3)], [String(g2), n2, f(m2, 3), f(s2, 3)]] } },
    { num: 2, title: "Mean difference and SE", formula: `$$\\Delta = ${fmt(diff)}, \\quad SE = ${fmt(se)}$$` },
    { num: 3, title: "Non-inferiority test", formula: `$$H_0: \\Delta \\leq -\\delta, \\quad t = \\frac{\\Delta + \\delta}{SE} = ${fmt(tStat)}, \\quad p = ${fmt6(pNi)}$$` },
    { num: 4, title: "One-sided CI", formula: `$$[${fmt(ciLow)}, \\ ${fmt(ciHigh)}]$$` },
    { num: 5, title: "Conclusion", subresult: isNi ? `Lower bound ${fmt(ciLow)} > −δ = ${-margin}. Non-inferiority concluded.` : `Lower bound ${fmt(ciLow)} does not exceed −δ = ${-margin}. Cannot conclude non-inferiority.` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [
    ["Mean difference", fmt(diff)], ["SE", fmt(se)], ["δ", margin],
    ["t", fmt(tStat)], ["p-value", fmt6(pNi)], ["CI lower", fmt(ciLow)], ["CI upper", fmt(ciHigh)],
    ["Non-inferior?", isNi ? "Yes" : "No"], ["Reference t-test p", fmt6(pRef)],
  ];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "non_inferiority_results.csv" };
}
