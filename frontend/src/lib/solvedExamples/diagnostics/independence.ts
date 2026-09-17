import type { SummaryTable } from "./types";
import { parseNums, normalCDF, regIncGamma, fCDF } from "../math";
import { StepLibrary, mean, f } from "./utils";
import type { ProduceResult } from "./types";
import { olsFit } from "./regression";

// ---------------------------------------------------------------------------
// Independence / autocorrelation diagnostics. Algorithms mirror the engine
// (statsmodels 0.14.6 where applicable), verified numerically.
// ---------------------------------------------------------------------------

function chi2Survival(x: number, df: number): number {
  if (x <= 0) return 1;
  return 1 - regIncGamma(df / 2, x / 2);
}

function parsePair(rawY: string, rawX: string): { y: number[]; x: number[] } {
  const y = parseNums(rawY);
  const x = parseNums(rawX);
  if (x.length !== y.length) throw new Error("x and y must have the same number of values.");
  if (x.length < 6) throw new Error("Need at least 6 complete observations.");
  return { y, x };
}

// --- Durbin-Watson ---------------------------------------------------------------

export function computeDurbinWatson(rawY: string, rawX: string): ProduceResult {
  const { y, x } = parsePair(rawY, rawX);
  const n = y.length;
  const model = olsFit(y, x.map((v) => [v]));
  const e = model.resid;
  let num = 0;
  let den = 0;
  for (let t = 0; t < n; t++) {
    den += e[t] * e[t];
    if (t > 0) {
      const d = e[t] - e[t - 1];
      num += d * d;
    }
  }
  const dw = num / den;
  const autocorr = dw < 1.5 ? "Positive" : dw > 2.5 ? "Negative" : "No significant";
  const lib = new StepLibrary();
  lib.step(
    "Fit the linear model and extract the residuals",
    "e_t = y_t - \\hat{y}_t, \\qquad \\hat{y} = \\hat{\\beta}_0 + \\hat{\\beta}_1 x",
    `$\\hat{\\beta}_0 = ${f(model.beta[0])}$, $\\hat{\\beta}_1 = ${f(model.beta[1])}$.`
  );
  lib.step(
    "Compute the Durbin-Watson statistic",
    "d = \\frac{\\sum_{t=2}^{n} (e_t - e_{t-1})^2}{\\sum_{t=1}^{n} e_t^2}",
    `$d = ${f(dw)}$ — ${autocorr.toLowerCase()} autocorrelation (d \u2248 2 means no autocorrelation).`
  );
  const summary: SummaryTable = {
    columns: ["Metric", "Value"],
    data: [["d", f(dw)], ["Interpretation", autocorr], ["n", n], ["Predictors", 1]],
  };
  return lib.build(summary, "durbin_watson.csv");
}

// --- Ljung-Box ----------------------------------------------------------------------

function sampleAcf(x: number[], lag: number): number {
  const n = x.length;
  const xbar = mean(x);
  let c0 = 0;
  for (let t = 0; t < n; t++) c0 += (x[t] - xbar) * (x[t] - xbar);
  let ck = 0;
  for (let t = lag; t < n; t++) ck += (x[t] - xbar) * (x[t - lag] - xbar);
  return c0 > 0 ? ck / c0 : 0;
}

export function computeLjungBox(raw: string, lagsRaw: string): ProduceResult {
  const x = parseNums(raw);
  if (x.length < 10) throw new Error("Need at least 10 observations.");
  const m = Math.round(parseFloat(lagsRaw) || 10);
  if (m < 1 || m > x.length - 2) throw new Error("Lags must be between 1 and n - 2.");
  const n = x.length;
  const lib = new StepLibrary();
  let q = 0;
  const rows: (string | number)[][] = [];
  for (let k = 1; k <= m; k++) {
    const rho = sampleAcf(x, k);
    const term = (n * (n + 2) * rho * rho) / (n - k);
    q += term;
    rows.push([k, f(rho), f(term)]);
  }
  const p = chi2Survival(q, m);
  lib.step(
    "Compute the sample autocorrelations",
    "\\hat{\\rho}_k = \\frac{\\sum_{t=k+1}^{n} (x_t - \\bar{x})(x_{t-k} - \\bar{x})}{\\sum_{t=1}^{n} (x_t - \\bar{x})^2}",
    undefined
  );
  lib.table(["Lag", "rho-hat", "Term"], rows, "ljung_box_acf.csv");
  lib.step(
    "Combine into the Ljung-Box statistic",
    "Q = n(n+2) \\sum_{k=1}^{m} \\frac{\\hat{\\rho}_k^2}{n-k} \\sim \\chi^2_m",
    `$Q = ${f(q)}$, $p = ${f(p)}$ ($\\chi^2$ with ${m} df). ${
      p < 0.05 ? `Autocorrelation present up to lag ${m}.` : `No autocorrelation up to lag ${m}.`
    }`
  );
  const summary: SummaryTable = {
    columns: ["Metric", "Value"],
    data: [["Q", f(q)], ["p-value", f(p)], ["Lags", m], ["n", n]],
  };
  return lib.build(summary, "ljung_box.csv");
}

// --- Breusch-Godfrey -----------------------------------------------------------------

export function computeBreuschGodfrey(rawY: string, rawX: string, lagsRaw: string): ProduceResult {
  const { y, x } = parsePair(rawY, rawX);
  const nlags = Math.round(parseFloat(lagsRaw) || 2);
  if (nlags < 1 || nlags > 5) throw new Error("Lags must be between 1 and 5.");
  const n = y.length;
  if (nlags >= n - 2) throw new Error("Not enough observations for the requested lags.");
  const model = olsFit(y, x.map((v) => [v]));
  const e = model.resid;
  const auxRows: number[][] = [];
  for (let t = 0; t < n; t++) {
    const row: number[] = [x[t]];
    for (let k = 1; k <= nlags; k++) row.push(t - k >= 0 ? e[t - k] : 0);
    auxRows.push(row);
  }
  const aux = olsFit(e, auxRows);
  const lm = n * aux.rsquared;
  const lmP = chi2Survival(lm, nlags);
  const restricted = olsFit(e, x.map((v) => [v]));
  const df1 = nlags;
  const df2 = n - aux.k;
  const fStat = ((restricted.rss - aux.rss) / df1) / (aux.rss / df2);
  const fP = 1 - fCDF(fStat, df1, df2);
  const lib = new StepLibrary();
  lib.step(
    "Fit the model and extract the residuals",
    "e_t = y_t - \\hat{\\beta}_0 - \\hat{\\beta}_1 x_t",
    `$RSS = ${f(model.rss)}$ over $n = ${n}$.`
  );
  lib.step(
    "Auxiliary regression of residuals on lagged residuals",
    `e_t = \\alpha_0 + \\alpha_1 x_t + \\gamma_1 e_{t-1} + \\dots + \\gamma_${nlags} e_{t-${nlags}} + u_t`,
    `Auxiliary $R^2 = ${f(aux.rsquared)}$.`
  );
  lib.step(
    "Form the LM and F statistics",
    "LM = n \\cdot R^2_{aux} \\sim \\chi^2_m",
    `$LM = ${f(lm)}$, $p = ${f(lmP)}$; $F = ${f(fStat)}$, $p_F = ${f(fP)}$ (df ${df1}, ${df2}). ${
      lmP < 0.05 ? `Serial correlation present up to lag ${nlags}.` : `No serial correlation up to lag ${nlags}.`
    }`
  );
  const summary: SummaryTable = {
    columns: ["Metric", "Value"],
    data: [
      ["LM", f(lm)],
      ["LM p-value", f(lmP)],
      ["F", f(fStat)],
      ["F p-value", f(fP)],
      ["Lags", nlags],
    ],
  };
  return lib.build(summary, "breusch_godfrey.csv");
}

// --- von Neumann ratio ----------------------------------------------------------------

export function computeVonNeumann(raw: string): ProduceResult {
  const x = parseNums(raw);
  if (x.length < 8) throw new Error("Need at least 8 observations.");
  const n = x.length;
  let diffSq = 0;
  for (let t = 1; t < n; t++) {
    const d = x[t] - x[t - 1];
    diffSq += d * d;
  }
  const xbar = mean(x);
  let devSq = 0;
  for (const v of x) devSq += (v - xbar) * (v - xbar);
  const v = diffSq / devSq;
  const varV = (4 * (n - 2)) / (n * n - 1);
  const z = (v - 2) / Math.sqrt(varV);
  const p = 2 * (1 - normalCDF(Math.abs(z)));
  const lib = new StepLibrary();
  lib.step(
    "Compute the ratio of successive differences to deviations",
    "V = \\frac{\\sum_{t=2}^{n}(x_t - x_{t-1})^2}{\\sum_{t=1}^{n}(x_t - \\bar{x})^2}",
    `$V = ${f(v)}$. $V \\approx 2$ indicates a random sequence.`
  );
  lib.step(
    "Standardize and obtain the two-sided p-value",
    "z = \\frac{V - 2}{\\sqrt{4(n-2)/(n^2-1)}}, \\qquad p = 2(1 - \\Phi(|z|))",
    `$z = ${f(z)}$, $p = ${f(p)}$. ${p < 0.05 ? "The sequence is not random." : "The sequence is consistent with randomness."}`
  );
  const summary: SummaryTable = {
    columns: ["Metric", "Value"],
    data: [["V", f(v)], ["z", f(z)], ["p-value", f(p)], ["n", n]],
  };
  return lib.build(summary, "von_neumann.csv");
}
