import type { SummaryTable } from "./types";
import { parseNums, normalCDF, normalInvCDF, regIncGamma } from "../math";
import { StepLibrary, mean, fmt, f } from "./utils";
import type { ProduceResult } from "./types";

// ---------------------------------------------------------------------------
// Normality diagnostics. Algorithms mirror scipy 1.18 (verified numerically)
// so numbers match the engine output exactly.
// ---------------------------------------------------------------------------

function chi2Survival(x: number, df: number): number {
  if (x <= 0) return 1;
  return 1 - regIncGamma(df / 2, x / 2);
}

function phi(z: number): number {
  return normalCDF(z);
}

function poly(cc: number[], x: number): number {
  let ret = cc[0];
  if (cc.length > 1) {
    let p = x * cc[cc.length - 1];
    for (let j = cc.length - 2; j > 0; j--) p = (p + cc[j]) * x;
    ret += p;
  }
  return ret;
}

// --- Shapiro-Wilk (Algorithm AS R94, exact port of R's swilk.c) ---------------

const SW_C1 = [0, 0.221157, -0.147981, -2.07119, 4.434685, -2.706056];
const SW_C2 = [0, 0.042981, -0.293762, -1.752461, 5.682633, -3.582633];
const SW_C3 = [0.544, -0.39978, 0.025054, -6.714e-4];
const SW_C4 = [1.3822, -0.77857, 0.062767, -0.0020322];
const SW_C5 = [-1.5861, -0.31082, -0.083751, 0.0038915];
const SW_C6 = [-0.4803, -0.082676, 0.0030302];

export function shapiroWilkRaw(x: number[]): { W: number; p: number } {
  const n = x.length;
  if (n < 3) throw new Error("n < 3");
  const nn2 = Math.floor(n / 2);
  const a = new Array<number>(nn2 + 1).fill(0); // a[1..nn2]
  if (n === 3) {
    a[1] = 0.70710678;
  } else {
    const an25 = n + 0.25;
    const m = new Array<number>(nn2 + 1).fill(0);
    let summ2 = 0;
    for (let i = 1; i <= nn2; i++) {
      m[i] = normalInvCDF((i - 0.375) / an25);
      summ2 += m[i] * m[i];
    }
    summ2 *= 2;
    const ssumm2 = Math.sqrt(summ2);
    const rsn = 1 / Math.sqrt(n);
    const a1 = poly(SW_C1, rsn) - m[1] / ssumm2;
    let fac: number;
    let i1: number;
    if (n > 5) {
      const a2 = -m[2] / ssumm2 + poly(SW_C2, rsn);
      fac = Math.sqrt(
        (summ2 - 2 * m[1] * m[1] - 2 * m[2] * m[2]) / (1 - 2 * a1 * a1 - 2 * a2 * a2)
      );
      a[2] = a2;
      i1 = 3;
    } else {
      fac = Math.sqrt((summ2 - 2 * m[1] * m[1]) / (1 - 2 * a1 * a1));
      i1 = 2;
    }
    a[1] = a1;
    for (let i = i1; i <= nn2; i++) a[i] = m[i] / -fac;
  }
  // W = squared correlation between the antisymmetric coefficient vector and x.
  let num = 0;
  let denC = 0;
  let denX = 0;
  const xbar = mean(x);
  for (let i = 0; i < n; i++) {
    const j = n - 1 - i;
    let ci: number;
    if (i === j) ci = 0;
    else {
      const v = a[Math.min(i, j) + 1];
      ci = i < j ? -v : v;
    }
    const xc = x[i] - xbar;
    num += ci * xc;
    denC += ci * ci;
    denX += xc * xc;
  }
  const W = (num * num) / (denC * denX);

  // p-value
  let p: number;
  if (n === 3) {
    const pi6 = 1.90985931710274;
    const stqr = 1.0471975511966;
    p = pi6 * (Math.asin(Math.sqrt(W)) - stqr);
    if (p < 0) p = 0;
  } else {
    const w1 = 1 - W;
    const y = Math.log(w1);
    if (n <= 11) {
      const gamma = poly([-2.273, 0.459], n);
      if (y >= gamma) {
        p = 1e-99;
      } else {
        const yy = -Math.log(gamma - y);
        const mu = poly(SW_C3, n);
        const sigma = Math.exp(poly(SW_C4, n));
        p = 1 - phi((yy - mu) / sigma);
      }
    } else {
      const xx = Math.log(n);
      const mu = poly(SW_C5, xx);
      const sigma = Math.exp(poly(SW_C6, xx));
      p = 1 - phi((y - mu) / sigma);
    }
  }
  return { W, p };
}

export function computeShapiroWilk(raw: string): ProduceResult {
  const x = parseNums(raw);
  if (x.length < 8) throw new Error("Shapiro-Wilk needs at least 8 observations.");
  if (x.length > 5000) throw new Error("Shapiro-Wilk is limited to 5000 observations; use Anderson-Darling.");
  const sorted = [...x].sort((a, b) => a - b);
  const { W, p } = shapiroWilkRaw(sorted);
  const n = x.length;
  const lib = new StepLibrary();
  lib.step(
    "Order the sample and compute the expected order statistics",
    "m_i = \\Phi^{-1}\\left(\\frac{i - 0.375}{n + 0.25}\\right), \\quad i = 1, \\dots, \\lfloor n/2 \\rfloor",
    `The $m_i$ are Blom's expected values of normal order statistics; together with the covariance approximation they define the coefficient vector $a$ (Algorithm AS R94).`
  );
  lib.step(
    "Compute the Shapiro-Wilk statistic",
    "W = \\frac{(\\sum_{i=1}^{n} a_i x_{(i)})^2}{\\sum_{i=1}^{n}(x_i - \\bar{x})^2} = r^2(a, x)",
    `With $n=${n}$, $W = ${f(W)}$.`
  );
  lib.step(
    "Obtain the significance level",
    "p = 1 - \\Phi\\left(\\frac{y - \\mu}{\\sigma}\\right), \\quad y = \\ln(1 - W)",
    `$p = ${f(p)}$.`
  );
  const summary: SummaryTable = {
    columns: ["Metric", "Value"],
    data: [["W", f(W)], ["p-value", f(p)], ["n", n]],
  };
  return lib.build(summary, "shapiro_wilk.csv");
}

// --- Kolmogorov-Smirnov (Lilliefors) ----------------------------------------

function kolmogorovP(z: number): number {
  if (z <= 0) return 1;
  let sum = 0;
  for (let i = 1; i <= 100; i++) {
    const term = Math.exp(-2 * i * i * z * z);
    sum += (i % 2 === 1 ? 1 : -1) * term;
    if (term < 1e-15) break;
  }
  return 2 * sum;
}

export function computeKSNormality(raw: string): ProduceResult {
  const x = parseNums(raw);
  if (x.length < 3) throw new Error("Need at least 3 values.");
  const n = x.length;
  const mu = mean(x);
  const sigma = Math.sqrt(x.reduce((s, v) => s + (v - mu) * (v - mu), 0) / (n - 1));
  const sorted = [...x].sort((a, b) => a - b);
  let dMax = 0;
  for (let i = 0; i < n; i++) {
    const fObs = (i + 1) / n;
    const fTheo = phi((sorted[i] - mu) / sigma);
    const fPrev = i === 0 ? 0 : i / n;
    dMax = Math.max(dMax, Math.abs(fTheo - fPrev), Math.abs(fObs - fTheo));
  }
  const p = kolmogorovP((Math.sqrt(n) + 0.12 + 0.11 / Math.sqrt(n)) * dMax);
  const lib = new StepLibrary();
  lib.step(
    "Compute the empirical and theoretical cumulative distributions",
    "D = \\max_i \\left| F_n(x_{(i)}) - \\Phi\\left(\\frac{x_{(i)}-\\hat{\\mu}}{\\hat{\\sigma}}\\right) \\right|",
    `With $\\hat{\\mu} = ${f(mu)}$ and $\\hat{\\sigma} = ${f(sigma)}$ (estimated from the data), the largest gap is $D = ${f(dMax)}$.`
  );
  lib.step(
    "Approximate the p-value from the Kolmogorov distribution",
    "p = 2\\sum_{i=1}^{\\infty} (-1)^{i-1} e^{-2i^2 n D^2}",
    `$p = ${f(p)}$. Note: parameters are estimated from the data, so this test is conservative; prefer Shapiro-Wilk or Anderson-Darling.`
  );
  const summary: SummaryTable = {
    columns: ["Metric", "Value"],
    data: [["D", f(dMax)], ["p-value", f(p)], ["n", n], ["mu-hat", f(mu)], ["sigma-hat", f(sigma)]],
  };
  return lib.build(summary, "ks_normality.csv");
}

// --- Anderson-Darling (case 3: mean and SD estimated) ------------------------
// scipy 1.18: statistic is unadjusted; critical values are the base table
// divided by the finite-sample correction, rounded to 3 decimals.

const AD_AVALS = [0.561, 0.631, 0.752, 0.873, 1.035];
const AD_SIG = [15, 10, 5, 2.5, 1];

function adCritical(n: number): number[] {
  const adj = 1 + 0.75 / n + 2.25 / (n * n);
  return AD_AVALS.map((v) => Math.round((v / adj) * 1000) / 1000);
}

export function andersonDarlingRaw(x: number[]): number {
  const n = x.length;
  const mu = mean(x);
  const sigma = Math.sqrt(x.reduce((s, v) => s + (v - mu) * (v - mu), 0) / (n - 1));
  const sorted = [...x].sort((a, b) => a - b);
  let s = 0;
  for (let i = 0; i < n; i++) {
    const yi = (sorted[i] - mu) / sigma;
    const f1 = phi(yi);
    const f2 = phi((sorted[n - 1 - i] - mu) / sigma);
    s += (2 * i + 1) * (Math.log(f1) + Math.log(1 - f2));
  }
  return -n - s / n;
}

export function computeAndersonDarling(raw: string): ProduceResult {
  const x = parseNums(raw);
  if (x.length < 3) throw new Error("Need at least 3 values.");
  const n = x.length;
  const a2 = andersonDarlingRaw(x);
  const lib = new StepLibrary();
  lib.step(
    "Compute the Anderson-Darling statistic",
    "A^2 = -n - \\frac{1}{n}\\sum_{i=1}^{n}(2i-1)\\left[\\ln F(y_i) + \\ln(1 - F(y_{n+1-i}))\\right]",
    `With $F = \\Phi$ (normal CDF, parameters estimated from the data), $A^2 = ${f(a2)}$.`
  );
  const crits = adCritical(n);
  const critRows: (string | number)[][] = AD_SIG.map((sig, i) => [sig + "%", f(crits[i]), a2 > crits[i] ? "Yes" : "No"]);
  lib.step("Compare against the size-adjusted critical values", undefined, undefined);
  lib.table(["Significance", "Critical value", "Significant"], critRows, "anderson_darling_crit.csv");
  const firstIdx = crits.findIndex((cv) => a2 > cv);
  const firstSig = firstIdx >= 0 ? AD_SIG[firstIdx] : null;
  const summary: SummaryTable = {
    columns: ["Metric", "Value"],
    data: [
      ["A2", f(a2)],
      ["n", n],
      ["Conclusion", firstSig !== null ? `Reject normality at alpha = ${firstSig}%` : "No departure from normality (alpha = 1%)"],
    ],
  };
  return lib.build(summary, "anderson_darling.csv");
}

// --- Jarque-Bera (scipy: biased skew and biased excess kurtosis) ---------------

export function computeJarqueBera(raw: string): ProduceResult {
  const x = parseNums(raw);
  if (x.length < 3) throw new Error("Need at least 3 values.");
  const n = x.length;
  const mu = mean(x);
  let m2 = 0, m3 = 0, m4 = 0;
  for (const v of x) {
    const d = v - mu;
    const d2 = d * d;
    m2 += d2;
    m3 += d2 * d;
    m4 += d2 * d2;
  }
  m2 /= n; m3 /= n; m4 /= n;
  const s = m3 / Math.pow(m2, 1.5);
  const k = m4 / (m2 * m2) - 3;
  const jb = (n / 6) * (s * s + (k * k) / 4);
  const p = chi2Survival(jb, 2);
  const lib = new StepLibrary();
  lib.step(
    "Compute sample skewness and excess kurtosis",
    "g_1 = \\frac{m_3}{m_2^{3/2}}, \\qquad g_2 = \\frac{m_4}{m_2^2} - 3",
    `Skewness $= ${f(s)}$, excess kurtosis $= ${f(k)}$.`
  );
  lib.step(
    "Combine into the Jarque-Bera statistic",
    "JB = \\frac{n}{6}\\left(g_1^2 + \\frac{g_2^2}{4}\\right) \\sim \\chi^2_2",
    `$JB = ${f(jb)}$, $p = ${f(p)}$.`
  );
  const summary: SummaryTable = {
    columns: ["Metric", "Value"],
    data: [["Skewness", f(s)], ["Excess kurtosis", f(k)], ["JB", f(jb)], ["p-value", f(p)], ["n", n]],
  };
  return lib.build(summary, "jarque_bera.csv");
}

// --- D'Agostino-Pearson (scipy.stats.normaltest) ------------------------------

export function skewTestZ(x: number[]): number {
  const n = x.length;
  const mu = mean(x);
  let m2 = 0, m3 = 0;
  for (const v of x) {
    const d = v - mu;
    m2 += d * d;
    m3 += d * d * d;
  }
  m2 /= n; m3 /= n;
  const b2 = m3 / Math.pow(m2, 1.5);
  if (b2 === 0) return 0;
  const y = b2 * Math.sqrt(((n + 1) * (n + 3)) / (6 * (n - 2)));
  const beta2 = (3 * (n * n + 27 * n - 70) * (n + 1) * (n + 3)) / ((n - 2) * (n + 5) * (n + 7) * (n + 9));
  const w2 = -1 + Math.sqrt(2 * (beta2 - 1));
  const delta = 1 / Math.sqrt(Math.log(Math.sqrt(w2)));
  const alpha = Math.sqrt(2 / (w2 - 1));
  const yOverA = y / alpha;
  if (Math.abs(yOverA) > 1e300) return Math.sign(yOverA) * Infinity;
  return delta * Math.log(yOverA + Math.sqrt(yOverA * yOverA + 1));
}

export function kurtTestZ(x: number[]): number {
  const n = x.length;
  const mu = mean(x);
  let m2 = 0, m4 = 0;
  for (const v of x) {
    const d = v - mu;
    const d2 = d * d;
    m2 += d2;
    m4 += d2 * d2;
  }
  m2 /= n; m4 /= n;
  const b2 = m4 / (m2 * m2);
  const E = (3 * (n - 1)) / (n + 1);
  const varb2 = (24 * n * (n - 2) * (n - 3)) / ((n + 1) * (n + 1) * (n + 3) * (n + 5));
  const xv = (b2 - E) / Math.sqrt(varb2);
  const sqrtBeta1 = ((6 * (n * n - 5 * n + 2)) / ((n + 7) * (n + 9))) * Math.sqrt((6 * (n + 3) * (n + 5)) / (n * (n - 2) * (n - 3)));
  const A = 6 + (8 / sqrtBeta1) * (2 / sqrtBeta1 + Math.sqrt(1 + 4 / (sqrtBeta1 * sqrtBeta1)));
  const term1 = 1 - 2 / (9 * A);
  const denom = 1 + xv * Math.sqrt(2 / (A - 4));
  if (denom === 0) return 0;
  const term2 = Math.sign(denom) * Math.pow((1 - 2 / A) / Math.abs(denom), 1 / 3);
  return (term1 - term2) / Math.sqrt(2 / (9 * A));
}

export function computeDAgostino(raw: string): ProduceResult {
  const x = parseNums(raw);
  if (x.length < 3) throw new Error("Need at least 3 values.");
  const n = x.length;
  const z1 = skewTestZ(x);
  const z2 = kurtTestZ(x);
  const k2 = z1 * z1 + z2 * z2;
  const p = chi2Survival(k2, 2);
  const lib = new StepLibrary();
  lib.step(
    "Standardize the skewness (D'Agostino transform)",
    "z_1 = \\delta \\ln\\left(\\frac{y}{\\alpha} + \\sqrt{\\left(\\frac{y}{\\alpha}\\right)^2 + 1}\\right)",
    `Skewness z-score $z_1 = ${f(z1)}$.`
  );
  lib.step(
    "Standardize the kurtosis (Anscombe-Glynn transform)",
    "z_2 = \\frac{(1 - \\frac{2}{9A}) - \\left(\\frac{1-\\frac{2}{A}}{1 + x\\sqrt{\\frac{2}{A-4}}}\\right)^{1/3}}{\\sqrt{\\frac{2}{9A}}}",
    `Kurtosis z-score $z_2 = ${f(z2)}$.`
  );
  lib.step(
    "Combine into the omnibus statistic",
    "K^2 = z_1^2 + z_2^2 \\sim \\chi^2_2",
    `$K^2 = ${f(k2)}$, $p = ${f(p)}$.`
  );
  const summary: SummaryTable = {
    columns: ["Metric", "Value"],
    data: [["K2", f(k2)], ["p-value", f(p)], ["n", n]],
  };
  return lib.build(summary, "dagostino.csv");
}
