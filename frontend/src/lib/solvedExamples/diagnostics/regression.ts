import type { SummaryTable } from "./types";
import { parseNums, regIncGamma, fCDF } from "../math";
import { StepLibrary, mean, f } from "./utils";
import type { ProduceResult } from "./types";

// ---------------------------------------------------------------------------
// Regression diagnostics. Algorithms mirror the engine (statsmodels 0.14.6):
//   rainbow      — engine's custom center-subset F test (n//3 trimming)
//   reset        — statsmodels linear_reset(power=3, use_f=True, "fitted")
//   breusch_pagan— statsmodels het_breuschpagan(robust=True)
//   white        — statsmodels het_white
// All verified numerically against the engine venv.
// ---------------------------------------------------------------------------

function chi2Survival(x: number, df: number): number {
  if (x <= 0) return 1;
  return 1 - regIncGamma(df / 2, x / 2);
}

function fSurvival(x: number, d1: number, d2: number): number {
  return 1 - fCDF(x, d1, d2);
}

// Solve A x = b (Gaussian elimination with partial pivoting).
function solve(A: number[][], b: number[]): number[] {
  const n = b.length;
  const M = A.map((row, i) => [...row, b[i]]);
  for (let col = 0; col < n; col++) {
    let pivot = col;
    for (let r = col + 1; r < n; r++) {
      if (Math.abs(M[r][col]) > Math.abs(M[pivot][col])) pivot = r;
    }
    [M[col], M[pivot]] = [M[pivot], M[col]];
    const pv = M[col][col];
    for (let c = col; c <= n; c++) M[col][c] /= pv;
    for (let r = 0; r < n; r++) {
      if (r === col) continue;
      const factor = M[r][col];
      for (let c = col; c <= n; c++) M[r][c] -= factor * M[col][c];
    }
  }
  return M.map((row) => row[n]);
}

export interface OlsResult {
  beta: number[];
  fitted: number[];
  resid: number[];
  rss: number;
  ess: number;
  rsquared: number;
  fvalue: number; // regression F (excluding constant in df_model)
  k: number; // number of parameters (incl. constant)
}

// X: rows of regressors WITHOUT constant (constant is added unless withConst=false).
export function olsFit(y: number[], X: number[][], withConst = true): OlsResult {
  const n = y.length;
  const design = X.map((row) => (withConst ? [1, ...row] : [...row]));
  const cols = design[0].length;
  const XtX: number[][] = [];
  const Xty: number[] = new Array(cols).fill(0);
  for (let i = 0; i < cols; i++) {
    const row: number[] = [];
    for (let j = 0; j < cols; j++) {
      let s = 0;
      for (let r = 0; r < n; r++) s += design[r][i] * design[r][j];
      row.push(s);
    }
    XtX.push(row);
    let s = 0;
    for (let r = 0; r < n; r++) s += design[r][i] * y[r];
    Xty[i] = s;
  }
  const beta = solve(XtX, Xty);
  const fitted = design.map((row) => row.reduce((s, v, i) => s + v * beta[i], 0));
  const resid = y.map((v, i) => v - fitted[i]);
  let rss = 0;
  for (const e of resid) rss += e * e;
  // statsmodels convention: centered TSS with a constant, uncentered without.
  let tss = 0;
  if (withConst) {
    const ybar = mean(y);
    for (const v of y) tss += (v - ybar) * (v - ybar);
  } else {
    for (const v of y) tss += v * v;
  }
  const ess = tss - rss;
  const rsquared = tss > 0 ? ess / tss : 0;
  const dfModel = cols - 1;
  const dfResid = n - cols;
  const fvalue = dfResid > 0 && rss > 0 ? (ess / dfModel) / (rss / dfResid) : NaN;
  return { beta, fitted, resid, rss, ess, rsquared, fvalue, k: cols };
}

function parsePair(rawY: string, rawX: string): { y: number[]; x: number[] } {
  const y = parseNums(rawY);
  const x = parseNums(rawX);
  if (x.length !== y.length) throw new Error("x and y must have the same number of values.");
  if (x.length < 6) throw new Error("Need at least 6 complete observations.");
  return { y, x };
}

// --- Rainbow Test (linearity) --------------------------------------------------

export function computeRainbow(rawY: string, rawX: string): ProduceResult {
  const { y, x } = parsePair(rawY, rawX);
  const n = y.length;
  const full = olsFit(y, x.map((v) => [v]));
  const k = full.k;
  const order = x.map((_, i) => i).sort((a, b) => x[a] - x[b]);
  const nCenter = Math.max(Math.floor(n / 3), k + 1);
  const centerIdx = nCenter * 2 < n ? order.slice(nCenter, n - nCenter) : order;
  const yC = centerIdx.map((i) => y[i]);
  const xC = centerIdx.map((i) => [x[i]]);
  const center = olsFit(yC, xC);
  const df1 = n - centerIdx.length;
  const df2 = centerIdx.length - 2 * k;
  let fStat = NaN;
  let p = NaN;
  if (df2 > 0 && center.rss > 0) {
    fStat = ((full.rss - center.rss) / df1) / (center.rss / df2);
    p = fSurvival(fStat, df1, df2);
  }
  const lib = new StepLibrary();
  lib.step(
    "Fit the linear model on the full sample",
    "\\hat{y} = \\hat{\\beta}_0 + \\hat{\\beta}_1 x, \\qquad RSS_{full} = \\sum (y_i - \\hat{y}_i)^2",
    `$\\hat{\\beta}_0 = ${f(full.beta[0])}$, $\\hat{\\beta}_1 = ${f(full.beta[1])}$, $RSS_{full} = ${f(full.rss)}$.`
  );
  lib.step(
    "Fit the model on the central observations only",
    "\\text{sort by } x; \\; drop \\; n_c = \\max(n/3, k+1) \\text{ from each end}",
    `$n_c = ${nCenter}$; the central subset has ${centerIdx.length} observations; $RSS_{center} = ${f(center.rss)}$.`
  );
  lib.step(
    "Compare the fits with an F test",
    "F = \\frac{(RSS_{full} - RSS_{center}) / df_1}{RSS_{center} / df_2}, \\quad df_1 = n - m, \\; df_2 = m - 2k",
    Number.isFinite(fStat)
      ? `$F = ${f(fStat)}$, $p = ${f(p)}$ ($F$ with ${df1}, ${df2} df). ${
          p < 0.05 ? "The relationship may be non-linear." : "The linear model appears adequate."
        }`
      : "Not enough central observations to compute the F statistic."
  );
  const summary: SummaryTable = {
    columns: ["Metric", "Value"],
    data: [
      ["F", Number.isFinite(fStat) ? f(fStat) : "N/A"],
      ["p-value", Number.isFinite(p) ? f(p) : "N/A"],
      ["RSS full", f(full.rss)],
      ["RSS center", f(center.rss)],
    ],
  };
  return lib.build(summary, "rainbow.csv");
}

// --- Ramsey RESET ---------------------------------------------------------------

export function computeReset(rawY: string, rawX: string): ProduceResult {
  const { y, x } = parsePair(rawY, rawX);
  const n = y.length;
  const base = olsFit(y, x.map((v) => [v]));
  const fit = base.fitted;
  const augX = x.map((v, i) => [v, fit[i] * fit[i], fit[i] * fit[i] * fit[i]]);
  const aug = olsFit(y, augX);
  const q = 2;
  const df1 = q;
  const df2 = n - aug.k;
  const fStat = ((base.rss - aug.rss) / df1) / (aug.rss / df2);
  const p = fSurvival(fStat, df1, df2);
  const lib = new StepLibrary();
  lib.step(
    "Fit the original linear model and save the fitted values",
    "\\hat{y} = \\hat{\\beta}_0 + \\hat{\\beta}_1 x, \\qquad RSS_r = " + f(base.rss),
    `$\\hat{\\beta}_0 = ${f(base.beta[0])}$, $\\hat{\\beta}_1 = ${f(base.beta[1])}$.`
  );
  lib.step(
    "Augment with powers of the fitted values and re-fit",
    "y = \\beta_0 + \\beta_1 x + \\gamma_1 \\hat{y}^2 + \\gamma_2 \\hat{y}^3 + \\epsilon",
    `The augmented model has $RSS_u = ${f(aug.rss)}$.`
  );
  lib.step(
    "Test the added terms with an F test",
    "F = \\frac{(RSS_r - RSS_u)/2}{RSS_u / (n - k - 2)}",
    `$F = ${f(fStat)}$, $p = ${f(p)}$ ($F$ with ${df1}, ${df2} df). ${
      p < 0.05 ? "The model is misspecified (omitted non-linear terms)." : "The linear specification is adequate."
    }`
  );
  const summary: SummaryTable = {
    columns: ["Metric", "Value"],
    data: [["F", f(fStat)], ["p-value", f(p)], ["df", `${df1}, ${df2}`]],
  };
  return lib.build(summary, "reset.csv");
}

// --- Breusch-Pagan (robust / Koenker variant) ------------------------------------

function hetTest(rawY: string, rawX: string, white: boolean): ProduceResult {
  const { y, x } = parsePair(rawY, rawX);
  const n = y.length;
  const base = olsFit(y, x.map((v) => [v]));
  const resid2 = base.resid.map((e) => e * e);
  const auxX = white ? x.map((v) => [v, v * v]) : x.map((v) => [v]);
  const aux = olsFit(resid2, auxX);
  const lm = n * aux.rsquared;
  const dfModel = aux.k - 1;
  const lmP = chi2Survival(lm, dfModel);
  const name = white ? "White" : "Breusch-Pagan";
  const lib = new StepLibrary();
  lib.step(
    "Fit the linear model and square the residuals",
    "\\hat{y} = \\hat{\\beta}_0 + \\hat{\\beta}_1 x, \\qquad e_i = y_i - \\hat{y}_i",
    `$RSS = ${f(base.rss)}$ over $n = ${n}$ observations.`
  );
  lib.step(
    "Auxiliary regression of squared residuals on the predictors",
    white
      ? "e_i^2 = \\alpha_0 + \\alpha_1 x_i + \\alpha_2 x_i^2 + u_i"
      : "e_i^2 = \\alpha_0 + \\alpha_1 x_i + u_i",
    `Auxiliary $R^2 = ${f(aux.rsquared)}$.`
  );
  lib.step(
    "Form the LM statistic and the F variant",
    "LM = n \\cdot R^2_{aux} \\sim \\chi^2_{df}",
    `$LM = ${f(lm)}$, $p = ${f(lmP)}$ ($\\chi^2$ with ${dfModel} df); $F = ${f(aux.fvalue)}$, $p_F = ${f(1 - fCDF(aux.fvalue, dfModel, n - aux.k))}$. ${
      lmP < 0.05 ? "Heteroscedasticity present." : "Residuals appear homoscedastic."
    }`
  );
  const summary: SummaryTable = {
    columns: ["Metric", "Value"],
    data: [
      ["LM", f(lm)],
      ["LM p-value", f(lmP)],
      ["F", f(aux.fvalue)],
      ["F p-value", f(1 - fCDF(aux.fvalue, dfModel, n - aux.k))],
    ],
  };
  return lib.build(summary, (white ? "white" : "breusch_pagan") + ".csv");
}

export function computeBreuschPagan(rawY: string, rawX: string): ProduceResult {
  return hetTest(rawY, rawX, false);
}

export function computeWhite(rawY: string, rawX: string): ProduceResult {
  return hetTest(rawY, rawX, true);
}
