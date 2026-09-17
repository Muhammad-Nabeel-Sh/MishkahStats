import type { SummaryTable } from "./types";
import { parseNums, normalCDF, chi2CDF, chi2PPF, regIncGamma } from "../math";
import { StepLibrary, mean, f } from "./utils";
import type { ProduceResult } from "./types";

// ---------------------------------------------------------------------------
// Variance / multivariate normality / sphericity diagnostics. Algorithms
// mirror the engine exactly (verified against scipy/engine ports).
// ---------------------------------------------------------------------------

function chi2Survival(x: number, df: number): number {
  if (x <= 0) return 1;
  return 1 - regIncGamma(df / 2, x / 2);
}

// --- chi-squared test for a population variance -----------------------------------

export function computeChi2Variance(raw: string, sigma0Raw: string): ProduceResult {
  const x = parseNums(raw);
  const n = x.length;
  if (n < 3) throw new Error("Need at least 3 observations.");
  const sigma0 = parseFloat(sigma0Raw) || 1;
  if (sigma0 <= 0) throw new Error("Hypothesized SD must be positive.");
  const alpha = 0.05;
  const xbar = mean(x);
  let ss = 0;
  for (const v of x) ss += (v - xbar) * (v - xbar);
  const s2 = ss / (n - 1);
  const stat = ((n - 1) * s2) / (sigma0 * sigma0);
  const cdf = chi2CDF(stat, n - 1);
  const p = 2 * Math.min(cdf, 1 - cdf);
  const ciLo = ((n - 1) * s2) / chi2PPF(1 - alpha / 2, n - 1);
  const ciHi = ((n - 1) * s2) / chi2PPF(alpha / 2, n - 1);
  const lib = new StepLibrary();
  lib.step(
    "Compute the sample variance",
    "s^2 = \\frac{\\sum (x_i - \\bar{x})^2}{n - 1}",
    `$s^2 = ${f(s2)}$; hypothesized $\\sigma_0^2 = ${f(sigma0 * sigma0)}$.`
  );
  lib.step(
    "Form the chi-square statistic",
    "\\chi^2 = \\frac{(n-1)s^2}{\\sigma_0^2} \\sim \\chi^2_{n-1}",
    `$\\chi^2 = ${f(stat)}$ with ${n - 1} df.`
  );
  lib.step(
    "Compute the two-sided p-value and the confidence interval",
    "p = 2\\min\\left(F_{\\chi^2}(\\chi^2), 1 - F_{\\chi^2}(\\chi^2)\\right), \\quad CI = \\left[\\frac{(n-1)s^2}{\\chi^2_{1-\\alpha/2}}, \\frac{(n-1)s^2}{\\chi^2_{\\alpha/2}}\\right]",
    `$p = ${f(p)}$; 95% CI for $\\sigma^2$: [${f(ciLo)}, ${f(ciHi)}]. ${p < alpha ? `The variance differs from ${f(sigma0 * sigma0)}.` : `The variance is consistent with ${f(sigma0 * sigma0)}.`}`
  );
  const summary: SummaryTable = {
    columns: ["Metric", "Value"],
    data: [
      ["Sample variance (s2)", f(s2)],
      ["Hypothesized sigma0^2", f(sigma0 * sigma0)],
      ["chi2", f(stat)],
      ["df", n - 1],
      ["p-value", f(p)],
      ["95% CI for sigma^2", `[${f(ciLo)}, ${f(ciHi)}]`],
    ],
  };
  return lib.build(summary, "chi2_variance.csv");
}

// --- Mardia's multivariate normality (2 variables) -----------------------------------

export function computeMardia(rawX1: string, rawX2: string): ProduceResult {
  const x1 = parseNums(rawX1);
  const x2 = parseNums(rawX2);
  if (x1.length !== x2.length) throw new Error("x1 and x2 must have the same number of values.");
  const n = x1.length;
  if (n < 20) throw new Error("Need at least 20 complete observations.");
  const p = 2;
  const c1 = mean(x1);
  const c2 = mean(x2);
  let v11 = 0, v12 = 0, v22 = 0;
  for (let i = 0; i < n; i++) {
    const d1 = x1[i] - c1;
    const d2 = x2[i] - c2;
    v11 += d1 * d1;
    v12 += d1 * d2;
    v22 += d2 * d2;
  }
  v11 /= n - 1;
  v12 /= n - 1;
  v22 /= n - 1;
  const det = v11 * v22 - v12 * v12;
  const i11 = v22 / det;
  const i12 = -v12 / det;
  const i22 = v11 / det;
  let b1p = 0;
  let b2p = 0;
  for (let i = 0; i < n; i++) {
    const d1 = x1[i] - c1;
    const d2 = x2[i] - c2;
    const gii = d1 * (i11 * d1 + i12 * d2) + d2 * (i12 * d1 + i22 * d2);
    b2p += gii * gii;
    for (let j = 0; j < n; j++) {
      const e1 = x1[j] - c1;
      const e2 = x2[j] - c2;
      const gij = d1 * (i11 * e1 + i12 * e2) + d2 * (i12 * e1 + i22 * e2);
      b1p += gij * gij * gij;
    }
  }
  b1p /= n * n;
  b2p /= n;
  const df1 = (p * (p + 1) * (p + 2)) / 6;
  const pSkew = 1 - chi2CDF((n * b1p) / 6, df1);
  const zKurt = (b2p - p * (p + 2)) / Math.sqrt((8 * p * (p + 2)) / n);
  const pKurt = 2 * (1 - normalCDF(Math.abs(zKurt)));
  const lib = new StepLibrary();
  lib.step(
    "Compute the covariance matrix and its inverse",
    "S = \\frac{1}{n-1}\\sum (x_i - \\bar{x})(x_i - \\bar{x})'",
    undefined
  );
  lib.step(
    "Form the Mahalanobis-based g matrix and the skewness measure",
    "g = (X - \\bar{X}) S^{-1} (X - \\bar{X})', \\qquad b_{1,p} = \\frac{\\sum_{i,j} g_{ij}^3}{n^2}",
    `$b_{1,p} = ${f(b1p)}$; $n\\cdot b_{1,p}/6 \\sim \\chi^2_{${df1}}$, $p = ${f(pSkew)}$.`
  );
  lib.step(
    "Compute the kurtosis measure and its z-score",
    "b_{2,p} = \\frac{\\sum_i g_{ii}^2}{n}, \\qquad z = \\frac{b_{2,p} - p(p+2)}{\\sqrt{8p(p+2)/n}}",
    `$b_{2,p} = ${f(b2p)}$, $z = ${f(zKurt)}$, $p = ${f(pKurt)}$. ${
      pSkew < 0.05 || pKurt < 0.05 ? "Evidence against multivariate normality." : "No departure from multivariate normality detected."
    }`
  );
  const summary: SummaryTable = {
    columns: ["Metric", "Value"],
    data: [
      ["Skewness (b1,p)", f(b1p)],
      ["Skewness p-value", f(pSkew)],
      ["Kurtosis (b2,p)", f(b2p)],
      ["Kurtosis z", f(zKurt)],
      ["Kurtosis p-value", f(pKurt)],
      ["n", n],
      ["Variables", p],
    ],
  };
  return lib.build(summary, "mardia.csv");
}

// --- Bartlett's test of sphericity (2 variables) -------------------------------------

export function computeBartlettSphericity(rawX1: string, rawX2: string): ProduceResult {
  const x1 = parseNums(rawX1);
  const x2 = parseNums(rawX2);
  if (x1.length !== x2.length) throw new Error("x1 and x2 must have the same number of values.");
  const n = x1.length;
  if (n < 5) throw new Error("Need at least 5 complete observations.");
  const p = 2;
  const c1 = mean(x1);
  const c2 = mean(x2);
  let num = 0, d1s = 0, d2s = 0;
  for (let i = 0; i < n; i++) {
    const a = x1[i] - c1;
    const b = x2[i] - c2;
    num += a * b;
    d1s += a * a;
    d2s += b * b;
  }
  const r = num / Math.sqrt(d1s * d2s);
  const logdet = Math.log(1 - r * r);
  if (!Number.isFinite(logdet)) throw new Error("Correlation matrix is singular; remove duplicate variables.");
  const stat = -(n - 1 - (2 * p + 5) / 6) * logdet;
  const dfB = (p * (p - 1)) / 2;
  const pVal = chi2Survival(stat, dfB);
  const lib = new StepLibrary();
  lib.step(
    "Compute the correlation matrix",
    "R = \\begin{bmatrix} 1 & r \\\\ r & 1 \\end{bmatrix}, \\qquad r = \\frac{\\sum (x_{1i}-\\bar{x}_1)(x_{2i}-\\bar{x}_2)}{\\sqrt{\\sum (x_{1i}-\\bar{x}_1)^2 \\sum (x_{2i}-\\bar{x}_2)^2}}",
    `$r = ${f(r)}$; $\\ln|R| = ${f(logdet)}$.`
  );
  lib.step(
    "Form the chi-square statistic",
    "\\chi^2 = -\\left(n - 1 - \\frac{2p+5}{6}\\right) \\ln|R| \\sim \\chi^2_{p(p-1)/2}",
    `$\\chi^2 = ${f(stat)}$, df = ${dfB}, $p = ${f(pVal)}$. ${pVal < 0.05 ? "The variables are correlated; factor analysis is appropriate." : "The correlation matrix is not different from identity."}`
  );
  const summary: SummaryTable = {
    columns: ["Metric", "Value"],
    data: [["chi2", f(stat)], ["df", dfB], ["p-value", f(pVal)], ["n", n]],
  };
  return lib.build(summary, "bartlett_sphericity.csv");
}

// --- Mauchly's test of sphericity (3 repeated measures) --------------------------------

function det3(
  a11: number, a12: number, a13: number,
  a22: number, a23: number,
  a33: number
): number {
  return (
    a11 * (a22 * a33 - a23 * a23) -
    a12 * (a12 * a33 - a23 * a13) +
    a13 * (a12 * a23 - a22 * a13)
  );
}

export function computeMauchly(rawX1: string, rawX2: string, rawX3: string): ProduceResult {
  const x1 = parseNums(rawX1);
  const x2 = parseNums(rawX2);
  const x3 = parseNums(rawX3);
  if (x1.length !== x2.length || x1.length !== x3.length) {
    throw new Error("x1, x2 and x3 must have the same number of values.");
  }
  const n = x1.length;
  if (n < 2) throw new Error("Need at least 2 subjects.");
  const p = 3;
  // center each subject by its own mean
  const rows: number[][] = [];
  for (let i = 0; i < n; i++) {
    const m = (x1[i] + x2[i] + x3[i]) / 3;
    rows.push([x1[i] - m, x2[i] - m, x3[i] - m]);
  }
  let s11 = 0, s12 = 0, s13 = 0, s22 = 0, s23 = 0, s33 = 0;
  // np.cov centers the columns (of the already subject-centered data) again.
  const ma = rows.reduce((s, r) => s + r[0], 0) / n;
  const mb = rows.reduce((s, r) => s + r[1], 0) / n;
  const mc = rows.reduce((s, r) => s + r[2], 0) / n;
  for (const [a, b, c] of rows) {
    const A = a - ma;
    const B = b - mb;
    const C = c - mc;
    s11 += A * A;
    s12 += A * B;
    s13 += A * C;
    s22 += B * B;
    s23 += B * C;
    s33 += C * C;
  }
  const d = n - 1;
  s11 /= d; s12 /= d; s13 /= d; s22 /= d; s23 /= d; s33 /= d;
  const det = det3(s11, s12, s13, s22, s23, s33);
  const trace = s11 + s22 + s33;
  const W = det / Math.pow(trace / p, p);
  const chi2 = -(n - 1) * (p * Math.log(trace / p) - Math.log(Math.max(det, 1e-300)));
  const dfM = (p * (p - 1) * (p + 1)) / 6 - 1;
  const pM = dfM > 0 ? chi2Survival(chi2, dfM) : 1;
  const epsLower = 0.5 * (Math.sqrt((p - 1) * (p - 1) + 4) - (p - 1));
  const traceS2 = s11 * s11 + 2 * (s12 * s12 + s13 * s13 + s23 * s23) + s22 * s22 + s33 * s33;
  let epsGG = traceS2 > 0 ? (trace * trace) / (p * traceS2) : 1;
  epsGG = Math.min(1, Math.max(epsLower, epsGG));
  const lib = new StepLibrary();
  lib.step(
    "Center each subject by its own mean and form the covariance matrix",
    "S = \\frac{1}{n-1} \\sum_i (x_i - \\bar{x}_{i\\cdot})(x_i - \\bar{x}_{i\\cdot})'",
    undefined
  );
  lib.step(
    "Compute Mauchly's W",
    "W = \\frac{|S|}{(\\text{trace}(S)/p)^p}",
    `$W = ${f(W)}$. $W = 1$ means perfect sphericity.`
  );
  lib.step(
    "Form the chi-square statistic and the correction factor",
    "\\chi^2 = -(n-1)\\left(p \\ln \\frac{\\text{trace}(S)}{p} - \\ln|S|\\right), \\qquad \\varepsilon = \\frac{\\text{trace}(S)^2}{p\\,\\text{trace}(S^2)}",
    `$\\chi^2 = ${f(chi2)}$ (df ${dfM}), $p = ${f(pM)}$; Greenhouse-Geisser $\\varepsilon = ${f(epsGG)}$. ${
      pM < 0.05 ? "Sphericity violated — use Greenhouse-Geisser or Huynh-Feldt corrected df." : "Sphericity assumed; no correction needed."
    }`
  );
  const summary: SummaryTable = {
    columns: ["Metric", "Value"],
    data: [
      ["W (sphericity)", f(W)],
      ["chi2", f(chi2)],
      ["df", dfM],
      ["p-value", f(pM)],
      ["Greenhouse-Geisser eps", f(epsGG)],
    ],
  };
  return lib.build(summary, "mauchly.csv");
}
