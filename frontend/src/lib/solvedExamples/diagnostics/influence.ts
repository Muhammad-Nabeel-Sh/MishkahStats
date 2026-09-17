import type { SummaryTable } from "./types";
import { parseNums } from "../math";
import { StepLibrary, f } from "./utils";
import type { ProduceResult } from "./types";
import { olsFit } from "./regression";

// ---------------------------------------------------------------------------
// Influence diagnostics for y ~ 1 + x. Algorithms mirror statsmodels
// OLSInfluence exactly (hat matrix, internal/external studentization), and
// are verified numerically against statsmodels 0.14.6.
// ---------------------------------------------------------------------------

interface Influence {
  h: number[];
  cooks: number[];
  dffits: number[];
  dfbIntercept: number[];
  dfbSlope: number[];
  thresholdCooks: number;
  thresholdDffits: number;
  thresholdLev: number;
  thresholdDfb: number;
}

export function influenceOf(rawY: string, rawX: string): { model: ReturnType<typeof olsFit>; infl: Influence; x: number[]; y: number[] } {  const y = parseNums(rawY);
  const x = parseNums(rawX);
  if (x.length !== y.length) throw new Error("x and y must have the same number of values.");
  const n = y.length;
  if (n < 6) throw new Error("Need at least 6 complete observations.");
  const model = olsFit(y, x.map((v) => [v]));
  const k = 2;
  // (X'X)^-1 for design [1, x]
  let s0 = n, s1 = 0, s2 = 0;
  for (const v of x) {
    s1 += v;
    s2 += v * v;
  }
  const det = s0 * s2 - s1 * s1;
  const c00 = s2 / det;
  const c01 = -s1 / det;
  const c11 = s0 / det;
  const h = x.map((v) => c00 + 2 * c01 * v + c11 * v * v);
  const mse = model.rss / (n - k);
  const cooks = h.map((hi, i) => {
    const e = model.resid[i];
    return ((e * e) / (k * mse)) * (hi / ((1 - hi) * (1 - hi)));
  });
  const dffits = h.map((hi, i) => {
    const e = model.resid[i];
    const sigma2i = (model.rss - (e * e) / (1 - hi)) / (n - k - 1);
    return (e * Math.sqrt(hi)) / (Math.sqrt(sigma2i) * (1 - hi));
  });
  const dfbIntercept: number[] = [];
  const dfbSlope: number[] = [];
  for (let i = 0; i < n; i++) {
    const yi = y.filter((_, j) => j !== i);
    const xi = x.filter((_, j) => j !== i);
    const fit = olsFit(yi, xi.map((v) => [v]));
    const hi = h[i];
    const e = model.resid[i];
    const sigma2i = (model.rss - (e * e) / (1 - hi)) / (n - k - 1);
    const s = Math.sqrt(sigma2i);
    dfbIntercept.push((model.beta[0] - fit.beta[0]) / (s * Math.sqrt(c00)));
    dfbSlope.push((model.beta[1] - fit.beta[1]) / (s * Math.sqrt(c11)));
  }
  return {
    model,
    x,
    y,
    infl: {
      h,
      cooks,
      dffits,
      dfbIntercept,
      dfbSlope,
      thresholdCooks: 4 / n,
      thresholdDffits: 2 * Math.sqrt(k / n),
      thresholdLev: (2 * k) / n,
      thresholdDfb: 2 / Math.sqrt(n),
    },
  };
}

function top10(values: number[], byAbs = false): { idx: number; v: number }[] {
  return values
    .map((v, i) => ({ idx: i, v }))
    .sort((a, b) => (byAbs ? Math.abs(b.v) - Math.abs(a.v) : b.v - a.v))
    .slice(0, 10);
}

export function computeCooksDistance(rawY: string, rawX: string): ProduceResult {
  const { infl } = influenceOf(rawY, rawX);
  const n = infl.h.length;
  const flags = infl.cooks.map((d) => d > infl.thresholdCooks);
  const lib = new StepLibrary();
  lib.step(
    "Fit the model and compute the hat values",
    "h_i = x_i' (X'X)^{-1} x_i, \\qquad MSE = \\frac{RSS}{n-k}",
    "The hat values measure how far each observation is from the center of the predictors."
  );
  lib.step(
    "Compute Cook's distance for each observation",
    "D_i = \\frac{e_i^2}{k \\cdot MSE} \\cdot \\frac{h_i}{(1 - h_i)^2}",
    undefined
  );
  lib.table(
    ["Row", "Cook's D", "Influential"],
    top10(infl.cooks).map((t) => [t.idx + 1, f(t.v), flags[t.idx] ? "Yes" : "No"]),
    "cooks_top.csv"
  );
  const nInf = flags.filter(Boolean).length;
  lib.step(
    "Compare against the threshold",
    "\\text{threshold} = \\frac{4}{n}",
    `${nInf > 0 ? `${nInf} influential observation(s) detected (D > ${f(infl.thresholdCooks)}).` : "No influential observations detected."}`
  );
  const summary: SummaryTable = {
    columns: ["Metric", "Value"],
    data: [["Threshold (4/n)", f(infl.thresholdCooks)], ["Influential rows", `${nInf} / ${n}`]],
  };
  return lib.build(summary, "cooks.csv");
}

export function computeDffits(rawY: string, rawX: string): ProduceResult {
  const { infl } = influenceOf(rawY, rawX);
  const n = infl.h.length;
  const flags = infl.dffits.map((d) => Math.abs(d) > infl.thresholdDffits);
  const lib = new StepLibrary();
  lib.step(
    "Compute the externally studentized fit differences",
    "DFFITS_i = \\frac{e_i \\sqrt{h_i}}{s_{(i)} (1 - h_i)}, \\qquad s^2_{(i)} = \\frac{RSS - e_i^2/(1-h_i)}{n - k - 1}",
    undefined
  );
  lib.table(
    ["Row", "DFFITS", "Influential"],
    top10(infl.dffits, true).map((t) => [t.idx + 1, f(t.v), flags[t.idx] ? "Yes" : "No"]),
    "dffits_top.csv"
  );
  const nInf = flags.filter(Boolean).length;
  lib.step(
    "Compare against the threshold",
    "\\text{threshold} = 2\\sqrt{\\frac{k}{n}}",
    `${nInf > 0 ? `${nInf} influential observation(s) detected (|DFFITS| > ${f(infl.thresholdDffits)}).` : "No influential observations detected."}`
  );
  const summary: SummaryTable = {
    columns: ["Metric", "Value"],
    data: [["Threshold (2 sqrt(k/n))", f(infl.thresholdDffits)], ["Influential rows", `${nInf} / ${n}`]],
  };
  return lib.build(summary, "dffits.csv");
}

export function computeLeverage(rawY: string, rawX: string): ProduceResult {
  const { infl } = influenceOf(rawY, rawX);
  const n = infl.h.length;
  const flags = infl.h.map((h) => h > infl.thresholdLev);
  const lib = new StepLibrary();
  lib.step(
    "Compute the hat matrix diagonal (leverage values)",
    "h_i = x_i' (X'X)^{-1} x_i",
    `Average leverage is $k/n$; values above $2k/n$ are considered high.`
  );
  lib.table(
    ["Row", "Hat value", "High leverage"],
    top10(infl.h).map((t) => [t.idx + 1, f(t.v), flags[t.idx] ? "Yes" : "No"]),
    "leverage_top.csv"
  );
  const nHigh = flags.filter(Boolean).length;
  lib.step(
    "Compare against the threshold",
    "\\text{threshold} = \\frac{2k}{n}",
    `${nHigh > 0 ? `${nHigh} high-leverage observation(s) detected (h > ${f(infl.thresholdLev)}).` : "No high-leverage observations detected."}`
  );
  const summary: SummaryTable = {
    columns: ["Metric", "Value"],
    data: [["Threshold (2k/n)", f(infl.thresholdLev)], ["High-leverage rows", `${nHigh} / ${n}`]],
  };
  return lib.build(summary, "leverage.csv");
}

export function computeDfbetas(rawY: string, rawX: string): ProduceResult {
  const { infl } = influenceOf(rawY, rawX);
  const n = infl.h.length;
  const cols = [
    { name: "(Intercept)", vals: infl.dfbIntercept },
    { name: "x (slope)", vals: infl.dfbSlope },
  ];
  const lib = new StepLibrary();
  lib.step(
    "Refit the model deleting each observation in turn",
    "DFBETA_{j,i} = \\frac{\\hat{\\beta}_j - \\hat{\\beta}_{j(i)}}{s_{(i)} \\sqrt{c_{jj}}}",
    undefined
  );
  const rows: (string | number)[][] = [];
  for (const col of cols) {
    let maxIdx = 0;
    let maxAbs = 0;
    for (let i = 0; i < n; i++) {
      const a = Math.abs(col.vals[i]);
      if (a > maxAbs) {
        maxAbs = a;
        maxIdx = i;
      }
    }
    rows.push([col.name, f(col.vals[maxIdx]), `row ${maxIdx + 1}`]);
  }
  lib.table(["Predictor", "Max |DFBETA|", "At row"], rows, "dfbetas_top.csv");
  let nFlagged = 0;
  for (const col of cols) {
    for (const v of col.vals) if (Math.abs(v) > infl.thresholdDfb) nFlagged += 1;
  }
  lib.step(
    "Compare against the threshold",
    "\\text{threshold} = \\frac{2}{\\sqrt{n}}",
    `${nFlagged > 0 ? `${nFlagged} DFBETA value(s) exceed the threshold — check these observations.` : "No influential observations detected by DFBETA."}`
  );
  const summary: SummaryTable = {
    columns: ["Metric", "Value"],
    data: [["Threshold (2/sqrt(n))", f(infl.thresholdDfb)], ["Flagged observations", `${nFlagged} / ${n * 2}`]],
  };
  return lib.build(summary, "dfbetas.csv");
}
