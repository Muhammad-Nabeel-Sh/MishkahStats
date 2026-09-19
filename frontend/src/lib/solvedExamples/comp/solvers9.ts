// Ninth batch: likelihood ratio, Krippendorff's alpha, Fleiss' kappa,
// two-way ANOVA. Matched to the engine (misc.py, agreement.py, parametric.py).
import { fmt, fmt6, f, toCsv, fCDF, normalCDF } from "../math";
import type { ProduceResult } from "./types";
import { mean } from "./util";

function rawList(raw: string): string[] {
  if (!raw.trim()) return [];
  return raw
    .split(",")
    .map((s) => s.trim())
    .filter((s) => s.length > 0);
}

function sortedUnique(labels: string[]): string[] {
  return [...new Set(labels)].sort();
}

/* ------------------------------------------------------------------ */
/* Likelihood ratio analysis (2×2; rows = col1 actual, cols = col2)    */
/* ------------------------------------------------------------------ */
export function computeLRC(i: Record<string, string>): ProduceResult {
  const r1 = rawList(i.r1 ?? "");
  const r2 = rawList(i.r2 ?? "");
  const l1 = sortedUnique(r1);
  const l2 = sortedUnique(r2);
  if (l1.length !== 2 || l2.length !== 2) throw new Error("Requires two binary variables (2×2 table).");
  const counts = [
    [0, 0],
    [0, 0],
  ];
  const n = Math.min(r1.length, r2.length);
  for (let a = 0; a < n; a++) counts[l1.indexOf(r1[a])][l2.indexOf(r2[a])]++;
  const tp = counts[1][1];
  const fp = counts[0][1];
  const fn = counts[1][0];
  const tn = counts[0][0];
  const sens = tp + fn > 0 ? tp / (tp + fn) : 0;
  const spec = tn + fp > 0 ? tn / (tn + fp) : 0;
  const lrPos = spec < 1 ? sens / (1 - spec) : Infinity;
  const lrNeg = spec > 0 ? (1 - sens) / spec : Infinity;

  const steps = [
    { num: 1, title: "2×2 Confusion matrix", table: { columns: ["Actual ↓ / Predicted →", `Pred ${l2[1]} (+)`, `Pred ${l2[0]} (−)`], data: [[`Actual ${l1[1]} (+)`, tp, fn], [`Actual ${l1[0]} (−)`, fp, tn]] } },
    { num: 2, title: "Sensitivity", formula: `$$Se = \\frac{TP}{TP + FN} = ${fmt(sens)}$$` },
    { num: 3, title: "Specificity", formula: `$$Sp = \\frac{TN}{TN + FP} = ${fmt(spec)}$$` },
    { num: 4, title: "Positive likelihood ratio", formula: `$$LR^+ = \\frac{Se}{1 - Sp} = ${Number.isFinite(lrPos) ? fmt(lrPos) : "\\infty"}$$` },
    { num: 5, title: "Negative likelihood ratio", formula: `$$LR^- = \\frac{1 - Se}{Sp} = ${Number.isFinite(lrNeg) ? fmt(lrNeg) : "\\infty"}$$` },
    { num: 6, title: "Interpretation", subresult: lrPos > 10 && lrNeg < 0.1 ? "Strong test: rules the condition both in and out." : lrPos > 10 ? "LR+ > 10: strong evidence to rule the condition in." : lrNeg < 0.1 ? "LR− < 0.1: strong evidence to rule the condition out." : "Modest diagnostic value." },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [
    ["Sensitivity", fmt(sens)], ["Specificity", fmt(spec)],
    ["LR+", Number.isFinite(lrPos) ? fmt(lrPos) : "∞"],
    ["LR−", Number.isFinite(lrNeg) ? fmt(lrNeg) : "∞"],
  ];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "lr_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Rater-matrix helpers (appearance-order codes like pd.factorize)     */
/* ------------------------------------------------------------------ */
function parseMatrix(rowsRaw: string): string[][] {
  return (rowsRaw ?? "")
    .split(";")
    .map((r) => r.split(",").map((s) => s.trim()))
    .filter((r) => r.length > 0);
}

function appearanceCodes(matrix: string[][]): { codes: number[][]; nCat: number } {
  const map = new Map<string, number>();
  const nSubj = matrix.length;
  const nRat = matrix[0].length;
  const codes: number[][] = Array.from({ length: nSubj }, () => Array(nRat).fill(0));
  let next = 0;
  for (let r = 0; r < nRat; r++) {
    for (let s = 0; s < nSubj; s++) {
      const v = matrix[s][r];
      if (!map.has(v)) map.set(v, next++);
      codes[s][r] = map.get(v)!;
    }
  }
  return { codes, nCat: next };
}

/* ------------------------------------------------------------------ */
/* Krippendorff's alpha                                                */
/* ------------------------------------------------------------------ */
export function computeKrippendorff(i: Record<string, string>): ProduceResult {
  const matrix = parseMatrix(i.rows ?? "");
  if (matrix.length < 2 || matrix[0].length < 2) {
    throw new Error("Need at least 2 subjects with 2+ raters.");
  }
  const { codes, nCat } = appearanceCodes(matrix);
  const nSubj = codes.length;
  const nRat = codes[0].length;
  const level = i.level || "Nominal";

  let nPairs = 0;
  let totalDistance = 0;
  for (let s = 0; s < nSubj; s++) {
    const vals = codes[s];
    for (let a = 0; a < nRat; a++) {
      for (let b = a + 1; b < nRat; b++) {
        nPairs++;
        if (level === "Nominal") totalDistance += vals[a] === vals[b] ? 0 : 1;
        else if (level === "Ordinal") totalDistance += Math.abs(vals[a] - vals[b]);
        else totalDistance += (vals[a] - vals[b]) ** 2;
      }
    }
  }
  const flat = codes.flat();
  let de: number;
  if (level === "Nominal") {
    const total = flat.length;
    const p = Array(nCat).fill(0);
    for (const c of flat) p[c]++;
    const sumSq = p.reduce((acc, c) => acc + (c / total) ** 2, 0);
    de = nPairs * (1 - sumSq);
  } else if (level === "Ordinal") {
    de = (nPairs * (nCat ** 2 - 1)) / (3 * nCat);
  } else {
    const m = mean(flat);
    const variance = flat.reduce((acc, v) => acc + (v - m) ** 2, 0) / flat.length;
    de = nPairs * variance * 2;
  }
  const alphaVal = de > 0 ? 1 - totalDistance / de : 0;
  const interp = alphaVal < 0.4 ? "Poor" : alphaVal < 0.6 ? "Fair" : alphaVal < 0.75 ? "Good" : "Excellent";

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\alpha = 0 \\quad \\text{vs} \\quad H_1: \\alpha > 0$$` },
    { num: 2, title: "Data matrix", subresult: `${nSubj} subjects, ${nRat} raters, ${nCat} categories (${level}).` },
    { num: 3, title: "Observed disagreement", formula: `$$D_o = ${fmt(totalDistance)} \\text{ over } ${nPairs} \\text{ pairs}$$` },
    { num: 4, title: "Expected disagreement", formula: `$$D_e = ${fmt(de)}$$` },
    { num: 5, title: "Krippendorff's Alpha", formula: `$$\\alpha = 1 - \\frac{D_o}{D_e} = ${fmt(alphaVal)}$$` },
    { num: 6, title: "Interpretation", subresult: `${interp} reliability.` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [
    ["Subjects", nSubj], ["Raters", nRat], ["Categories", nCat],
    ["D_o", fmt(totalDistance)], ["D_e", fmt(de)], ["α", fmt(alphaVal)], ["Level", level],
  ];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "krippendorff_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Fleiss' kappa                                                       */
/* ------------------------------------------------------------------ */
export function computeFleissK(i: Record<string, string>): ProduceResult {
  const matrix = parseMatrix(i.rows ?? "");
  const { codes, nCat } = appearanceCodes(matrix);
  const nSubj = codes.length;
  const nRat = codes[0].length;
  if (nRat < 3) throw new Error("Fleiss' Kappa is for 3+ raters.");
  if (nSubj < 2) throw new Error("Need at least 2 subjects.");

  const table: number[][] = Array.from({ length: nSubj }, () => Array(nCat).fill(0));
  for (let s = 0; s < nSubj; s++) for (let r = 0; r < nRat; r++) table[s][codes[s][r]]++;
  const N = nRat * nSubj;
  const pj = Array.from({ length: nCat }, (_, c) => table.reduce((a, row) => a + row[c], 0) / N);
  const Pi = table.map((row) => (row.reduce((a, c) => a + c * c, 0) - nRat) / (nRat * (nRat - 1)));
  const Pbar = mean(Pi);
  const Pe = pj.reduce((a, p) => a + p * p, 0);
  const kappa = Pe < 1 ? (Pbar - Pe) / (1 - Pe) : 0;
  const varKappa = Pe < 1
    ? (2 / (nSubj * nRat * (nRat - 1))) * ((Pbar - ((2 * nRat - 1) * Pe) / (nRat - 1)) / (1 - Pe) ** 2)
    : 0;
  const se = Math.sqrt(Math.max(varKappa, 0));
  const z = se > 0 ? kappa / se : 0;
  const p_value = 2 * (1 - normalCDF(Math.abs(z)));
  const alpha = 0.05;

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\kappa = 0 \\quad \\text{vs} \\quad H_1: \\kappa \\neq 0$$` },
    { num: 2, title: "Data summary", subresult: `${nSubj} subjects, ${nRat} raters, ${nCat} categories.` },
    { num: 3, title: "Mean agreement per subject", formula: `$$\\bar{P} = ${fmt(Pbar)}$$` },
    { num: 4, title: "Category proportions", formula: `$$p_j = [${pj.map((p) => fmt(p)).join(", ")}]$$` },
    { num: 5, title: "Expected agreement", formula: `$$P_e = \\sum p_j^2 = ${fmt(Pe)}$$` },
    { num: 6, title: "Fleiss' kappa", formula: `$$\\kappa = \\frac{\\bar{P} - P_e}{1 - P_e} = ${fmt(kappa)}$$` },
    { num: 7, title: "z-statistic and p-value", formula: `$$z = ${fmt(z)}, \\quad p = ${fmt6(p_value)}$$` },
    { num: 8, title: "Decision", formula: p_value < alpha ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. Significant agreement.` : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$.` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [
    ["κ", fmt(kappa)], ["SE", fmt(se)], ["z", fmt(z)], ["p-value", fmt6(p_value)],
    ["Subjects", nSubj], ["Raters", nRat], ["Categories", nCat],
  ];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "fleiss_kappa_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Two-way ANOVA (balanced; Type II = classic SS)                      */
/* ------------------------------------------------------------------ */
export function computeTwoWayAnovaC(i: Record<string, string>): ProduceResult {
  const ys = rawList(i.y ?? "").map(Number);
  const aRaw = rawList(i.a ?? "");
  const bRaw = rawList(i.b ?? "");
  const nTotal = Math.min(ys.length, aRaw.length, bRaw.length);
  if (nTotal < 10) throw new Error("Need at least 10 complete observations.");

  const A = sortedUnique(aRaw.slice(0, nTotal));
  const B = sortedUnique(bRaw.slice(0, nTotal));
  const a = A.length;
  const b = B.length;
  if (a < 2 || b < 2) throw new Error("Each factor needs at least 2 levels.");

  const cells: number[][][] = Array.from({ length: a }, () => Array.from({ length: b }, () => []));
  for (let k = 0; k < nTotal; k++) {
    cells[A.indexOf(aRaw[k])][B.indexOf(bRaw[k])].push(ys[k]);
  }
  const reps = cells[0][0].length;
  if (reps < 1 || cells.some((row) => row.some((c) => c.length !== reps))) {
    throw new Error("Two-way ANOVA step-by-step requires a balanced design (equal n per cell).");
  }
  const n = reps;
  const N = a * b * n;
  const cellMeans = cells.map((row) => row.map((c) => mean(c)));
  const rowMeans = cellMeans.map((row) => mean(row));
  const colMeans = Array.from({ length: b }, (_, j) => cellMeans.reduce((s, row) => s + row[j], 0) / a);
  const grandMean = mean(ys.slice(0, nTotal));
  const flat = cells.flat(2);
  const SST = flat.reduce((s, v) => s + (v - grandMean) ** 2, 0);
  const SSA = b * n * rowMeans.reduce((s, m) => s + (m - grandMean) ** 2, 0);
  const SSB = a * n * colMeans.reduce((s, m) => s + (m - grandMean) ** 2, 0);
  let SSAB = 0;
  for (let ai = 0; ai < a; ai++) {
    for (let bi = 0; bi < b; bi++) {
      SSAB += n * (cellMeans[ai][bi] - rowMeans[ai] - colMeans[bi] + grandMean) ** 2;
    }
  }
  const SSE = SST - SSA - SSB - SSAB;
  const MSA = SSA / (a - 1);
  const MSB = SSB / (b - 1);
  const MSAB = SSAB / ((a - 1) * (b - 1));
  const MSE = SSE / (a * b * (n - 1));
  const FA = MSE > 0 ? MSA / MSE : 0;
  const FB = MSE > 0 ? MSB / MSE : 0;
  const FAB = MSE > 0 ? MSAB / MSE : 0;
  const pA = 1 - fCDF(FA, a - 1, a * b * (n - 1));
  const pB = 1 - fCDF(FB, b - 1, a * b * (n - 1));
  const pAB = 1 - fCDF(FAB, (a - 1) * (b - 1), a * b * (n - 1));
  const alpha = 0.05;

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{No main effects or interaction} \\quad \\text{vs} \\quad H_1: \\text{At least one effect exists}$$` },
    { num: 2, title: "Cell means", table: { columns: ["", ...B, "Row mean"], data: cellMeans.map((row, ai) => [A[ai], ...row.map((v) => f(v, 2)), f(rowMeans[ai], 2)]) } },
    { num: 3, title: "Sums of squares", formula: `$$SS_A = ${fmt(SSA)}, \\quad SS_B = ${fmt(SSB)}, \\quad SS_{AB} = ${fmt(SSAB)}, \\quad SS_E = ${fmt(SSE)}$$` },
    { num: 4, title: "Mean squares", formula: `$$MS_A = ${fmt(MSA)}, \\quad MS_B = ${fmt(MSB)}, \\quad MS_{AB} = ${fmt(MSAB)}, \\quad MS_E = ${fmt(MSE)}$$` },
    { num: 5, title: "F-ratios", formula: `$$F_A = ${fmt(FA)}, \\quad F_B = ${fmt(FB)}, \\quad F_{AB} = ${fmt(FAB)}$$` },
    { num: 6, title: "p-values", formula: `$$p_A = ${fmt6(pA)}, \\quad p_B = ${fmt6(pB)}, \\quad p_{AB} = ${fmt6(pAB)}$$` },
    { num: 7, title: "Decision", formula: (pA < alpha || pB < alpha || pAB < alpha) ? `$\\text{Significant effect(s) at } \\alpha = ${alpha}.$` : `$\\text{No significant effects (} \\alpha = ${alpha}).$` },
  ];

  const columns = ["Source", "SS", "df", "MS", "F", "p-value"];
  const data: (string | number)[][] = [
    ["Factor A", fmt(SSA), a - 1, fmt(MSA), fmt(FA), fmt6(pA)],
    ["Factor B", fmt(SSB), b - 1, fmt(MSB), fmt(FB), fmt6(pB)],
    ["Interaction", fmt(SSAB), (a - 1) * (b - 1), fmt(MSAB), fmt(FAB), fmt6(pAB)],
    ["Error", fmt(SSE), a * b * (n - 1), fmt(MSE), "", ""],
    ["Total", fmt(SST), N - 1, "", "", ""],
  ];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "two_way_anova_results.csv" };
}
