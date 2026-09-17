import type { SummaryTable } from "./types";
import { parseNums } from "../math";
import { StepLibrary, f } from "./utils";
import type { ProduceResult } from "./types";
import { olsFit } from "./regression";
import { eig3Sym } from "./linalg";

// ---------------------------------------------------------------------------
// Multicollinearity diagnostics (2 predictors in the step-by-step form).
// VIF mirrors statsmodels variance_inflation_factor; condition index mirrors
// the engine's SVD of [1, x1, x2] (via Jacobi eig of the cross-product).
// ---------------------------------------------------------------------------

function parseTwo(rawA: string, rawB: string): { x1: number[]; x2: number[] } {
  const x1 = parseNums(rawA);
  const x2 = parseNums(rawB);
  if (x1.length !== x2.length) throw new Error("x1 and x2 must have the same number of values.");
  if (x1.length < 7) throw new Error("Need at least 7 complete observations.");
  return { x1, x2 };
}

function vifPair(x1: number[], x2: number[]): { vif1: number; vif2: number; r: number } {
  // statsmodels variance_inflation_factor regresses WITHOUT a constant.
  const m1 = olsFit(x1, x2.map((v) => [v]), false);
  const m2 = olsFit(x2, x1.map((v) => [v]), false);
  const n = x1.length;
  const b1 = x1.reduce((s, v) => s + v, 0) / n;
  const b2 = x2.reduce((s, v) => s + v, 0) / n;
  let num = 0, d1 = 0, d2 = 0;
  for (let i = 0; i < n; i++) {
    const a = x1[i] - b1;
    const c = x2[i] - b2;
    num += a * c;
    d1 += a * a;
    d2 += c * c;
  }
  const r = num / Math.sqrt(d1 * d2);
  return { vif1: m1.rsquared < 1 ? 1 / (1 - m1.rsquared) : Infinity, vif2: m2.rsquared < 1 ? 1 / (1 - m2.rsquared) : Infinity, r };
}

function severity(v: number): string {
  return v > 10 ? "Severe" : v > 5 ? "Moderate" : "None";
}

export function computeVif(rawX1: string, rawX2: string): ProduceResult {
  const { x1, x2 } = parseTwo(rawX1, rawX2);
  const { vif1, vif2, r } = vifPair(x1, x2);
  const sev1 = severity(vif1);
  const sev2 = severity(vif2);
  const lib = new StepLibrary();
  lib.step(
    "Regress each predictor on the other and compute R\u00B2",
    "R^2_j \\text{ from } x_j \\sim x_k; \\qquad r = \\sqrt{R^2}",
    `Correlation between the predictors: $r = ${f(r)}$.`
  );
  lib.step(
    "Form the variance inflation factors",
    "VIF_j = \\frac{1}{1 - R_j^2}, \\qquad \\text{Tolerance}_j = \\frac{1}{VIF_j}",
    `$VIF_1 = ${f(vif1)}$ (${sev1.toLowerCase()}), $VIF_2 = ${f(vif2)}$ (${sev2.toLowerCase()}). VIF > 5 moderate; VIF > 10 severe.`
  );
  const summary: SummaryTable = {
    columns: ["Predictor", "VIF", "Tolerance", "Collinearity"],
    data: [
      ["x1", f(vif1), f(1 / vif1), sev1],
      ["x2", f(vif2), f(1 / vif2), sev2],
    ],
  };
  return lib.build(summary, "vif.csv");
}

export function computeConditionIndex(rawX1: string, rawX2: string): ProduceResult {
  const { x1, x2 } = parseTwo(rawX1, rawX2);
  const n = x1.length;
  let c00 = n, c01 = 0, c02 = 0, c11 = 0, c12 = 0, c22 = 0;
  for (let i = 0; i < n; i++) {
    c01 += x1[i];
    c02 += x2[i];
    c11 += x1[i] * x1[i];
    c12 += x1[i] * x2[i];
    c22 += x2[i] * x2[i];
  }
  const eig = eig3Sym(c00, c01, c02, c11, c12, c22);
  const s = eig.map((v) => Math.sqrt(Math.max(0, v))).sort((a, b) => b - a);
  const indices = s.map((v) => s[0] / v);
  const condNumber = indices[indices.length - 1];
  const sev = condNumber > 100 ? "Severe" : condNumber > 30 ? "Moderate" : "None";
  const lib = new StepLibrary();
  lib.step(
    "Form the design matrix with a constant column",
    "X_{design} = [1, x_1, x_2]",
    `$n = ${n}$ observations, 3 columns.`
  );
  lib.step(
    "Compute the singular values (via the cross-product matrix)",
    "\\kappa_i = \\frac{s_{max}}{s_i}, \\qquad s = \\sqrt{\\lambda(X'X)}",
    undefined
  );
  lib.table(["Dimension", "Condition index"], indices.map((v, i) => [i + 1, f(v)]), "condition_indices.csv");
  lib.step(
    "Interpret the condition number",
    "\\kappa_{max} = \\frac{s_{max}}{s_{min}}",
    `Condition number $= ${f(condNumber)}$ — ${sev.toLowerCase()} multicollinearity (> 100 severe, > 30 moderate).`
  );
  const summary: SummaryTable = {
    columns: ["Metric", "Value"],
    data: [["Condition number", f(condNumber)], ["Interpretation", sev]],
  };
  return lib.build(summary, "condition_index.csv");
}

export function computeTolerance(rawX1: string, rawX2: string): ProduceResult {
  const { x1, x2 } = parseTwo(rawX1, rawX2);
  const { vif1, vif2 } = vifPair(x1, x2);
  const tol1 = vif1 > 0 ? 1 / vif1 : Infinity;
  const tol2 = vif2 > 0 ? 1 / vif2 : Infinity;
  const st1 = tol1 < 0.2 ? "Low" : "Acceptable";
  const st2 = tol2 < 0.2 ? "Low" : "Acceptable";
  const lib = new StepLibrary();
  lib.step(
    "Compute the VIF for each predictor",
    "VIF_j = \\frac{1}{1 - R_j^2}",
    `$VIF_1 = ${f(vif1)}$, $VIF_2 = ${f(vif2)}$.`
  );
  lib.step(
    "Invert to obtain the tolerances",
    "\\text{Tolerance}_j = \\frac{1}{VIF_j}",
    `$Tol_1 = ${f(tol1)}$ (${st1.toLowerCase()}), $Tol_2 = ${f(tol2)}$ (${st2.toLowerCase()}). Tolerance < 0.2 (VIF > 5) indicates potential multicollinearity.`
  );
  const summary: SummaryTable = {
    columns: ["Predictor", "Tolerance", "VIF", "Status"],
    data: [
      ["x1", f(tol1), f(vif1), st1],
      ["x2", f(tol2), f(vif2), st2],
    ],
  };
  return lib.build(summary, "tolerance.csv");
}
