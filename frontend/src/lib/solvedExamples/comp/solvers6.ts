// Sixth batch: categorical tables and agreement (built from selected columns).
import {
  parseNums,
  fmt,
  fmt6,
  f,
  toCsv,
  comb,
  binomCDF,
  chi2CDF,
  fCDF,
  normalCDF,
} from "../math";
import type { ProduceResult } from "./types";
import { mean } from "./util";

function parseLabels(raw: string): string[] {
  if (!raw.trim()) return [];
  return raw
    .split(",")
    .map((s) => s.trim())
    .filter((s) => s.length > 0);
}

function contingency2(r1: string[], r2: string[]) {
  const l1 = [...new Set(r1)].sort();
  const l2 = [...new Set(r2)].sort();
  if (l1.length !== 2 || l2.length !== 2) {
    throw new Error("Both variables must have exactly 2 categories.");
  }
  const counts = [
    [0, 0],
    [0, 0],
  ];
  const n = Math.min(r1.length, r2.length);
  for (let k = 0; k < n; k++) {
    counts[l1.indexOf(r1[k])][l2.indexOf(r2[k])]++;
  }
  const [[a, b], [c, d]] = counts;
  return { l1, l2, a, b, c, d };
}

/* ------------------------------------------------------------------ */
/* Chi-square test of independence (r × c from two label columns)      */
/* ------------------------------------------------------------------ */
export function computeChiIndepC(i: Record<string, string>): ProduceResult {
  const r1 = parseLabels(i.r1 ?? "");
  const r2 = parseLabels(i.r2 ?? "");
  if (r1.length < 2) throw new Error("Need at least 2 observations.");
  const levels1 = [...new Set(r1)].sort();
  const levels2 = [...new Set(r2)].sort();
  const rows = levels1.length;
  const cols = levels2.length;
  const obs: number[][] = Array.from({ length: rows }, () => Array(cols).fill(0));
  const n = Math.min(r1.length, r2.length);
  for (let k = 0; k < n; k++) {
    obs[levels1.indexOf(r1[k])][levels2.indexOf(r2[k])]++;
  }
  const rowTotals = obs.map((r) => r.reduce((a, b) => a + b, 0));
  const colTotals = Array.from({ length: cols }, (_, c) => obs.reduce((s, r) => s + r[c], 0));
  const grandTotal = rowTotals.reduce((a, b) => a + b, 0);
  const exp = obs.map((r, rk) => r.map((_, c) => (rowTotals[rk] * colTotals[c]) / grandTotal));
  let chi2 = 0;
  const cellSteps: (string | number)[][] = [];
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const contrib = (obs[r][c] - exp[r][c]) ** 2 / exp[r][c];
      chi2 += contrib;
      cellSteps.push([`${levels1[r]} / ${levels2[c]}`, obs[r][c], f(exp[r][c], 2), f(contrib, 4)]);
    }
  }
  const df = (rows - 1) * (cols - 1);
  const p_value = 1 - chi2CDF(chi2, df);
  const alpha = 0.05;

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{Row and column variables are independent} \\quad \\text{vs} \\quad H_1: \\text{Not independent}$$` },
    { num: 2, title: "Observed contingency table", table: { columns: ["", ...levels2], data: obs.map((r, rk) => [levels1[rk], ...r.map(String)]) } },
    { num: 3, title: "Expected frequencies", subresult: "$E_{ij} = \\frac{\\text{Row Total}_i \\times \\text{Col Total}_j}{\\text{Grand Total}}$", table: { columns: ["", ...levels2], data: exp.map((r, rk) => [levels1[rk], ...r.map((v) => f(v, 2))]) } },
    { num: 4, title: "Chi-square contributions", table: { columns: ["Cell", "O", "E", "(O−E)²/E"], data: cellSteps.slice(0, 20) }, csv_data: toCsv(["Cell", "O", "E", "(O−E)²/E"], cellSteps), csv_filename: "chi_indep_contributions.csv" },
    { num: 5, title: "Total chi-square", formula: `$$\\chi^2 = \\sum \\frac{(O-E)^2}{E} = ${fmt(chi2)}$$` },
    { num: 6, title: "Degrees of freedom", formula: `$$df = (${rows}-1)(${cols}-1) = ${df}$$` },
    { num: 7, title: "p-value", formula: `$$p = P(\\chi^2_{${df}} > ${fmt(chi2)}) = ${fmt6(p_value)}$$` },
    { num: 8, title: "Decision", formula: p_value < alpha ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. Variables are not independent.` : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. No evidence of association.` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [["Rows", rows], ["Columns", cols], ["χ²", fmt(chi2)], ["df", df], ["p-value", fmt6(p_value)]];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "chi_indep_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Fisher's exact test (two binary columns)                            */
/* ------------------------------------------------------------------ */
export function computeFisherC(i: Record<string, string>): ProduceResult {
  const { a, b, c, d } = contingency2(parseLabels(i.r1 ?? ""), parseLabels(i.r2 ?? ""));
  const n = a + b + c + d;
  const R1 = a + b;
  const R2 = c + d;
  const C1 = a + c;
  const pObs = (comb(R1, a) * comb(R2, c)) / comb(n, C1);
  let pValue = 0;
  const table: (string | number)[][] = [];
  for (let x = Math.max(0, C1 - R2); x <= Math.min(R1, C1); x++) {
    const cell12 = R1 - x;
    const cell21 = C1 - x;
    const cell22 = R2 - cell21;
    const p = (comb(R1, x) * comb(R2, cell21)) / comb(n, C1);
    if (p <= pObs + 1e-12) {
      pValue += p;
      table.push([`${x}, ${cell12}, ${cell21}, ${cell22}`, fmt6(p), "✓"]);
    } else {
      table.push([`${x}, ${cell12}, ${cell21}, ${cell22}`, fmt6(p), ""]);
    }
  }
  const alpha = 0.05;

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{The variables are independent} \\quad \\text{vs} \\quad H_1: \\text{Not independent}$$` },
    { num: 2, title: "2×2 Contingency table", table: { columns: ["", "Condition +", "Condition −"], data: [["Outcome +", a, b], ["Outcome −", c, d]] } },
    { num: 3, title: "Observed probability", formula: `$$P_{obs} = ${fmt6(pObs)}$$` },
    { num: 4, title: "Two-sided p-value (enumerate tables)", table: { columns: ["[a, b, c, d]", "P(table)", "Included?"], data: table.slice(0, 20) }, csv_data: toCsv(["[a, b, c, d]", "P(table)", "Included?"], table), csv_filename: "fisher_exact_enum.csv" },
    { num: 5, title: "Two-sided p-value", formula: `$$p = ${fmt6(pValue)}$$` },
    { num: 6, title: "Decision", formula: pValue < alpha ? `$p = ${fmt6(pValue)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$.` : `$p = ${fmt6(pValue)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$.` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [["a", a], ["b", b], ["c", c], ["d", d], ["N", n], ["p-value (two-sided)", fmt6(pValue)]];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "fisher_exact_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Barnard's exact test (two binary columns)                           */
/* ------------------------------------------------------------------ */
export function computeBarnardC(i: Record<string, string>): ProduceResult {
  const { a, b, c, d } = contingency2(parseLabels(i.r1 ?? ""), parseLabels(i.r2 ?? ""));
  const n = a + b + c + d;
  const pObs = (a * d - b * c) / n;
  let maxP = 0;
  for (let pi = 1; pi <= 99; pi++) {
    let pExtreme = 0;
    const r1 = a + b;
    const r2 = c + d;
    const c1 = a + c;
    for (let x = Math.max(0, c1 - r2); x <= Math.min(r1, c1); x++) {
      const pmf = (comb(r1, x) * comb(r2, c1 - x)) / comb(n, c1);
      const det = x * d - (r1 - x) * (c1 - x);
      if (det >= pObs - 1e-12) pExtreme += pmf;
    }
    if (pExtreme > maxP) maxP = pExtreme;
  }
  const p_value = Math.min(maxP, 1);
  const alpha = 0.05;

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{The odds ratio} = 1 \\quad \\text{vs} \\quad H_1: \\text{OR} \\neq 1$$` },
    { num: 2, title: "2×2 table", table: { columns: ["", "Condition +", "Condition −"], data: [["Outcome +", a, b], ["Outcome −", c, d]] } },
    { num: 3, title: "Barnard's method", subresult: "Exact unconditional test: maximize the p-value over all nuisance parameter values p₀ ∈ (0,1)." },
    { num: 4, title: "p-value", formula: `$$p = ${fmt6(p_value)}$$` },
    { num: 5, title: "Decision", formula: p_value < alpha ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$.` : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$.` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [["a", a], ["b", b], ["c", c], ["d", d], ["N", n], ["p-value", fmt6(p_value)]];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "barnard_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Boschloo's exact test (two binary columns)                          */
/* ------------------------------------------------------------------ */
export function computeBoschlooC(i: Record<string, string>): ProduceResult {
  const { a, b, c, d } = contingency2(parseLabels(i.r1 ?? ""), parseLabels(i.r2 ?? ""));
  const n = a + b + c + d;
  const r1 = a + b;
  const c1 = a + c;
  const hyperP0 = (comb(r1, a) * comb(n - r1, c1 - a)) / comb(n, c1);
  let maxP = 0;
  for (let pi = 1; pi <= 99; pi++) {
    const p0 = pi / 100;
    let pVal = 0;
    for (let x = Math.max(0, c1 - (n - r1)); x <= Math.min(r1, c1); x++) {
      const pmf = (comb(r1, x) * comb(n - r1, c1 - x)) / comb(n, c1);
      const binP = binomCDF(x, r1, p0);
      if (binP <= hyperP0 + 1e-12) pVal += pmf;
    }
    if (pVal > maxP) maxP = pVal;
  }
  const p_value = Math.min(maxP, 1);
  const alpha = 0.05;

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{The odds ratio} = 1 \\quad \\text{vs} \\quad H_1: \\text{OR} \\neq 1$$` },
    { num: 2, title: "2×2 table", table: { columns: ["", "Condition +", "Condition −"], data: [["Outcome +", a, b], ["Outcome −", c, d]] } },
    { num: 3, title: "Boschloo's method", subresult: "Conditional on column margins, use the hypergeometric p-value at each nuisance parameter, then maximize." },
    { num: 4, title: "p-value", formula: `$$p = ${fmt6(p_value)}$$` },
    { num: 5, title: "Decision", formula: p_value < alpha ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$.` : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$.` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [["a", a], ["b", b], ["c", c], ["d", d], ["N", n], ["p-value", fmt6(p_value)]];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "boschloo_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Cohen's kappa (two binary columns)                                  */
/* ------------------------------------------------------------------ */
export function computeKappaC(i: Record<string, string>): ProduceResult {
  const r1 = parseLabels(i.r1 ?? "");
  const r2 = parseLabels(i.r2 ?? "");
  const { a, b, c, d } = contingency2(r1, r2);
  const n = a + b + c + d;
  const Po = (a + d) / n;
  const Pe = ((a + b) * (a + c) + (c + d) * (b + d)) / (n * n);
  const denom = 1 - Pe;
  const kappa = denom > 0 ? (Po - Pe) / denom : 0;
  const se = Math.sqrt(Pe / (n * (1 - Pe) ** 2 + 1e-15));
  const z = se > 0 ? kappa / se : 0;
  const p_value = 2 * (1 - normalCDF(Math.abs(z)));
  const alpha = 0.05;

  let interp = "";
  const ak = Math.abs(kappa);
  if (ak < 0.2) interp = "poor";
  else if (ak < 0.4) interp = "fair";
  else if (ak < 0.6) interp = "moderate";
  else if (ak < 0.8) interp = "substantial";
  else interp = "almost perfect";

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\kappa = 0 \\quad \\text{vs} \\quad H_1: \\kappa \\neq 0$$` },
    { num: 2, title: "2×2 Confusion matrix", table: { columns: ["", "Rater 2 +", "Rater 2 −"], data: [["Rater 1 +", a, b], ["Rater 1 −", c, d]] } },
    { num: 3, title: "Observed agreement", formula: `$$P_o = \\frac{a + d}{N} = ${fmt(Po)}$$` },
    { num: 4, title: "Expected agreement", formula: `$$P_e = ${fmt(Pe)}$$` },
    { num: 5, title: "Cohen's Kappa", formula: `$$\\kappa = ${fmt(kappa)}$$` },
    { num: 6, title: "z-statistic and p-value", formula: `$$z = ${fmt(z)}, \\quad p = ${fmt6(p_value)}$$` },
    { num: 7, title: "Decision", formula: p_value < alpha ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. There is significant inter-rater agreement.` : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. No significant agreement.` },
    { num: 8, title: "Interpretation", formula: `$$\\kappa = ${fmt(kappa)} \\text{ — } ${interp} \\text{ agreement.}$$` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [
    ["N", n], ["a (both +)", a], ["b", b], ["c", c], ["d (both −)", d],
    ["P_o", fmt(Po)], ["P_e", fmt(Pe)], ["κ", fmt(kappa)], ["z", fmt(z)], ["p-value", fmt6(p_value)],
  ];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "cohens_kappa_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Gwet's AC1 (two binary columns)                                     */
/* ------------------------------------------------------------------ */
export function computeAC1C(i: Record<string, string>): ProduceResult {
  const r1 = parseLabels(i.r1 ?? "");
  const r2 = parseLabels(i.r2 ?? "");
  const { a, b, c, d } = contingency2(r1, r2);
  const n = a + b + c + d;
  const Po = (a + d) / n;
  const pe1 = (a + b) / n;
  const pe2 = (a + c) / n;
  const pe3 = (c + d) / n;
  const pe4 = (b + d) / n;
  const Pe = 0.5 * (pe1 * pe2 + pe3 * pe4);
  const denom = 1 - Pe;
  const AC1 = denom > 0 ? (Po - Pe) / denom : 0;
  const se = Math.sqrt(Math.max((1 / (n * (1 - Pe) ** 2 + 1e-15)) * Po * (1 - Po), 1e-15));
  const z = se > 0 ? AC1 / se : 0;
  const p_value = 2 * (1 - normalCDF(Math.abs(z)));
  const alpha = 0.05;

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: AC_1 = 0 \\quad \\text{vs} \\quad H_1: AC_1 \\neq 0$$` },
    { num: 2, title: "2×2 Confusion matrix", table: { columns: ["", "Rater 2 +", "Rater 2 −"], data: [["Rater 1 +", a, b], ["Rater 1 −", c, d]] } },
    { num: 3, title: "Observed agreement", formula: `$$P_o = ${fmt(Po)}$$` },
    { num: 4, title: "Expected agreement (uniform chance)", formula: `$$P_e = ${fmt(Pe)}$$` },
    { num: 5, title: "Gwet's AC1", formula: `$$AC_1 = ${fmt(AC1)}$$` },
    { num: 6, title: "z-statistic and p-value", formula: `$$z = ${fmt(z)}, \\quad p = ${fmt6(p_value)}$$` },
    { num: 7, title: "Decision", formula: p_value < alpha ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. Significant inter-rater agreement.` : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$. No significant agreement.` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [
    ["N", n], ["a", a], ["b", b], ["c", c], ["d", d],
    ["P_o", fmt(Po)], ["P_e", fmt(Pe)], ["AC1", fmt(AC1)], ["z", fmt(z)], ["p-value", fmt6(p_value)],
  ];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "gwet_ac1_results.csv" };
}

/* ------------------------------------------------------------------ */
/* ICC (matrix: rows = subjects joined by "; ")                        */
/* ------------------------------------------------------------------ */
export function computeICC(i: Record<string, string>): ProduceResult {
  const rows = (i.rows ?? "")
    .split(";")
    .map((s) => parseNums(s))
    .filter((r) => r.length > 0);
  if (rows.length < 2 || rows[0].length < 2) {
    throw new Error("Need at least 2 subjects with 2+ raters.");
  }
  const n = rows.length;
  const k = rows[0].length;
  const grandMean = rows.flat().reduce((a, b) => a + b, 0) / (n * k);
  const rowMeans = rows.map((r) => mean(r));
  const colMeans = Array.from({ length: k }, (_, j) => rows.reduce((s, r) => s + r[j], 0) / n);
  const MS_rows = (k * rowMeans.reduce((s, m) => s + (m - grandMean) ** 2, 0)) / (n - 1);
  const MS_cols = (n * colMeans.reduce((s, m) => s + (m - grandMean) ** 2, 0)) / (k - 1);
  let SS_error = 0;
  for (let a = 0; a < n; a++) for (let b = 0; b < k; b++) SS_error += (rows[a][b] - rowMeans[a] - colMeans[b] + grandMean) ** 2;
  const MS_error = SS_error / ((n - 1) * (k - 1));
  const ICC_val = MS_error > 0 ? (MS_rows - MS_error) / (MS_rows + (k - 1) * MS_error + (k * (MS_cols - MS_error)) / n) : 0;
  const F_stat = MS_error > 0 ? MS_rows / MS_error : 0;
  const df1 = n - 1;
  const df2 = (n - 1) * (k - 1);
  const p_value = 1 - fCDF(F_stat, df1, df2);
  const alpha = 0.05;

  let interp = "";
  const absICC = Math.abs(ICC_val);
  if (absICC < 0.5) interp = "poor";
  else if (absICC < 0.75) interp = "moderate";
  else if (absICC < 0.9) interp = "good";
  else interp = "excellent";

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: ICC = 0 \\quad \\text{vs} \\quad H_1: ICC > 0$$` },
    { num: 2, title: "Data", subresult: `${n} subjects, ${k} raters` },
    { num: 3, title: "Mean squares", formula: `$$MS_{rows} = ${fmt(MS_rows)}, \\quad MS_{cols} = ${fmt(MS_cols)}, \\quad MS_{error} = ${fmt(MS_error)}$$` },
    { num: 4, title: "ICC(2,1)", formula: `$$ICC = ${fmt(ICC_val)}$$` },
    { num: 5, title: "F-test", formula: `$$F = ${fmt(F_stat)}, \\quad p = ${fmt6(p_value)}$$` },
    { num: 6, title: "Interpretation", formula: `$$ICC = ${fmt(ICC_val)} \\text{ — } ${interp} \\text{ reliability}$$` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [["n", n], ["k", k], ["ICC", fmt(ICC_val)], ["F", fmt(F_stat)], ["df1", df1], ["df2", df2], ["p-value", fmt6(p_value)]];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "icc_results.csv" };
}
