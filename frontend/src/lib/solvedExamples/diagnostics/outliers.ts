import type { SummaryTable } from "./types";
import { parseNums, tCDF, tPPF, chi2CDF, chi2PPF } from "../math";
import { StepLibrary, mean, sdev, f } from "./utils";
import type { ProduceResult } from "./types";
import { inv2, percentile } from "./linalg";

// ---------------------------------------------------------------------------
// Outlier diagnostics. Algorithms mirror the engine exactly (scipy-based):
// Grubbs (single), Rosner/ESD (multiple), IQR fences, Mahalanobis (2 vars).
// ---------------------------------------------------------------------------

// --- Grubbs' Test ------------------------------------------------------------------

export function computeGrubbs(raw: string): ProduceResult {
  const x = parseNums(raw);
  const n = x.length;
  if (n < 4) throw new Error("Grubbs' test needs at least 4 observations.");
  const alpha = 0.05;
  const xbar = mean(x);
  const s = sdev(x);
  let idx = 0;
  let maxDev = 0;
  for (let i = 0; i < n; i++) {
    const d = Math.abs(x[i] - xbar);
    if (d > maxDev) {
      maxDev = d;
      idx = i;
    }
  }
  const gStat = maxDev / s;
  const tCrit = tPPF(1 - alpha / (2 * n), n - 2);
  const gCrit = ((n - 1) / Math.sqrt(n)) * Math.sqrt((tCrit * tCrit) / (n - 2 + tCrit * tCrit));
  const inside = (n - 2) * gStat * gStat / (n - 1 - gStat * gStat);
  const pVal = 2 * (1 - tCDF(Math.sqrt(Math.max(0, inside)), n - 2));
  const isOutlier = gStat > gCrit;
  const lib = new StepLibrary();
  lib.step(
    "Find the most extreme deviation from the mean",
    "G = \\frac{\\max_i |x_i - \\bar{x}|}{s}, \\qquad s^2 = \\frac{\\sum (x_i - \\bar{x})^2}{n-1}",
    `Suspect value $x = ${f(x[idx])}$ (row ${idx + 1}); $G = ${f(gStat)}$.`
  );
  lib.step(
    "Compute the critical value",
    "G_{crit} = \\frac{n-1}{\\sqrt{n}} \\sqrt{\\frac{t^2}{n - 2 + t^2}}, \\quad t = t_{1-\\alpha/(2n),\\, n-2}",
    `With $\\alpha = ${alpha}$: $G_{crit} = ${f(gCrit)}$.`
  );
  lib.step(
    "Compare G with the critical value (and p-value)",
    "p = 2\\left(1 - T_{n-2}\\left(\\sqrt{\\frac{(n-2)G^2}{n - 1 - G^2}}\\right)\\right)",
    `$p = ${f(pVal)}$. ${isOutlier ? `Outlier detected at row ${idx + 1} (G > critical).` : "No outlier detected (G \u2264 critical)."} Grubbs' test detects a single outlier; use Rosner's test for multiple.`
  );
  const summary: SummaryTable = {
    columns: ["Metric", "Value"],
    data: [
      ["G", f(gStat)],
      ["Critical value", f(gCrit)],
      ["p-value", f(pVal)],
      ["Suspect value", `${f(x[idx])} (row ${idx + 1})`],
    ],
  };
  return lib.build(summary, "grubbs.csv");
}

// --- Rosner's Test (Generalized ESD) --------------------------------------------------

export function computeRosner(raw: string, maxOutRaw: string): ProduceResult {
  const x = parseNums(raw);
  const n = x.length;
  if (n < 5) throw new Error("Rosner's test needs at least 5 observations.");
  const maxOutliers = Math.round(parseFloat(maxOutRaw) || 3);
  const alpha = 0.05;
  let work = [...x];
  let nWork = work.length;
  const rows: (string | number)[][] = [];
  let nSig = 0;
  const iters = Math.min(maxOutliers, n - 1);
  const lib = new StepLibrary();
  for (let i = 0; i < iters; i++) {
    const xbar = mean(work);
    const s = sdev(work);
    let maxIdx = 0;
    let maxDev = 0;
    for (let j = 0; j < work.length; j++) {
      const d = Math.abs(work[j] - xbar);
      if (d > maxDev) {
        maxDev = d;
        maxIdx = j;
      }
    }
    const rI = maxDev / s;
    const ni = nWork;
    const tA = tPPF(1 - alpha / (ni - i), ni - i - 1);
    const lambdaI = ((ni - i - 1) * tA) / Math.sqrt((ni - i - 1 + tA * tA) * (ni - i));
    const sig = rI > lambdaI;
    if (sig) nSig += 1;
    rows.push([i + 1, f(rI), f(lambdaI), f(work[maxIdx]), sig ? "Yes" : "No"]);
    work = work.filter((_, j) => j !== maxIdx);
    nWork -= 1;
  }
  lib.step(
    "Iteratively standardize the most extreme remaining value",
    "R_i = \\frac{\\max_j |x_j - \\bar{x}^{(i)}|}{s^{(i)}}",
    undefined
  );
  lib.table(["Iteration", "R_i", "lambda_i", "Suspect value", "Significant"], rows, "rosner_iterations.csv");
  lib.step(
    "Compare each R_i against its critical value",
    "\\lambda_i = \\frac{(n_i - i - 1)\\, t}{\\sqrt{(n_i - i - 1 + t^2)(n_i - i)}}, \\quad t = t_{1 - \\alpha/(n_i - i),\\, n_i - i - 1}",
    `${nSig > 0 ? `${nSig} outlier(s) detected out of ${rows.length} iterations.` : `No outliers detected in ${rows.length} iterations.`}`
  );
  const summary: SummaryTable = {
    columns: ["Metric", "Value"],
    data: [["Outliers detected", nSig], ["Iterations", rows.length], ["alpha", alpha]],
  };
  return lib.build(summary, "rosner.csv");
}

// --- IQR Outlier Detection ---------------------------------------------------------------

export function computeIqrOutliers(raw: string): ProduceResult {
  const x = parseNums(raw);
  const n = x.length;
  if (n < 5) throw new Error("IQR detection needs at least 5 observations.");
  const q1 = percentile(x, 25);
  const q3 = percentile(x, 75);
  const iqr = q3 - q1;
  const lo = q1 - 1.5 * iqr;
  const hi = q3 + 1.5 * iqr;
  const elo = q1 - 3.0 * iqr;
  const ehi = q3 + 3.0 * iqr;
  let nMild = 0;
  let nExtreme = 0;
  const flagged: (string | number)[][] = [];
  for (let i = 0; i < n; i++) {
    const mild = x[i] < lo || x[i] > hi;
    const extreme = x[i] < elo || x[i] > ehi;
    if (mild) {
      nMild += 1;
      if (extreme) nExtreme += 1;
      if (flagged.length < 20) flagged.push([i + 1, f(x[i]), extreme ? "Extreme" : "Mild"]);
    }
  }
  const lib = new StepLibrary();
  lib.step(
    "Compute the quartiles and the interquartile range",
    "Q_1 = P_{25}, \\quad Q_3 = P_{75}, \\quad IQR = Q_3 - Q_1",
    `$Q_1 = ${f(q1)}$, $Q_3 = ${f(q3)}$, $IQR = ${f(iqr)}$.`
  );
  lib.step(
    "Form the fences",
    "\\text{lower} = Q_1 - 1.5\\,IQR, \\qquad \\text{upper} = Q_3 + 1.5\\,IQR",
    `Fences: ${f(lo)} to ${f(hi)} (mild); ${f(elo)} to ${f(ehi)} (extreme, 3\u00D7IQR).`
  );
  lib.table(["Row", "Value", "Severity"], flagged, "iqr_flagged.csv");
  lib.step(
    "Count observations outside the fences",
    undefined,
    `${nMild > 0 ? `${nMild} observation(s) outside the 1.5\u00D7IQR fences (${nExtreme} extreme).` : "No outliers detected by the IQR rule."}`
  );
  const summary: SummaryTable = {
    columns: ["Metric", "Value"],
    data: [
      ["Q1", f(q1)],
      ["Q3", f(q3)],
      ["IQR", f(iqr)],
      ["Lower fence", f(lo)],
      ["Upper fence", f(hi)],
      ["Mild outliers", nMild],
      ["Extreme outliers", nExtreme],
    ],
  };
  return lib.build(summary, "iqr_outliers.csv");
}

// --- Mahalanobis Distance (2 variables) -----------------------------------------------------

export function computeMahalanobis(rawX1: string, rawX2: string): ProduceResult {
  const x1 = parseNums(rawX1);
  const x2 = parseNums(rawX2);
  if (x1.length !== x2.length) throw new Error("x1 and x2 must have the same number of values.");
  const n = x1.length;
  if (n < 7) throw new Error("Need at least 7 complete observations.");
  const alpha = 0.05;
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
  const inv = inv2(v11, v12, v12, v22);
  const md2: number[] = [];
  const pMd: number[] = [];
  const alphaBonf = alpha / n;
  const chi2Crit = chi2PPF(1 - alphaBonf, p);
  let sigCount = 0;
  for (let i = 0; i < n; i++) {
    const d1 = x1[i] - c1;
    const d2 = x2[i] - c2;
    const m = d1 * (inv[0][0] * d1 + inv[0][1] * d2) + d2 * (inv[1][0] * d1 + inv[1][1] * d2);
    md2.push(m);
    const pm = 1 - chi2CDF(m, p);
    pMd.push(pm);
    if (pm < alphaBonf) sigCount += 1;
  }
  const top = md2.map((v, i) => i).sort((a, b) => md2[b] - md2[a]).slice(0, 20);
  const lib = new StepLibrary();
  lib.step(
    "Compute the centroid and covariance matrix",
    "\\bar{x} = \\frac{1}{n}\\sum x_i, \\qquad S = \\frac{1}{n-1}\\sum (x_i - \\bar{x})(x_i - \\bar{x})'",
    `Centroid $(${f(c1)}, ${f(c2)})$; $S = \\begin{bmatrix} ${f(v11)} & ${f(v12)} \\\\ ${f(v12)} & ${f(v22)} \\end{bmatrix}$.`
  );
  lib.step(
    "Compute the squared Mahalanobis distance for each observation",
    "D_i^2 = (x_i - \\bar{x})' S^{-1} (x_i - \\bar{x}) \\sim \\chi^2_p",
    undefined
  );
  lib.table(
    ["Row", "D2", "p-value", "Outlier"],
    top.map((i) => [i + 1, f(md2[i]), f(pMd[i]), pMd[i] < alphaBonf ? "Yes" : "No"]),
    "mahalanobis_top.csv"
  );
  lib.step(
    "Flag observations below the Bonferroni threshold",
    `p_i = 1 - \\chi^2_{p}(D_i^2) < \\alpha / n = ${f(alphaBonf)}; \\quad \\chi^2 \\text{ critical} = ${f(chi2Crit)}`,
    `${sigCount > 0 ? `${sigCount} multivariate outlier(s) detected out of ${n}.` : "No multivariate outliers detected."}`
  );
  const summary: SummaryTable = {
    columns: ["Metric", "Value"],
    data: [
      ["Outliers detected", `${sigCount} / ${n}`],
      ["Threshold alpha (Bonferroni)", f(alphaBonf)],
      ["chi2 critical (2 df)", f(chi2Crit)],
    ],
  };
  return lib.build(summary, "mahalanobis.csv");
}
