// Eighth batch: survival, diagnostic accuracy, weighted kappa and ANCOVA.
// Logic matched to the engine (engine/tests/misc.py, agreement.py, parametric.py).
import { fmt, fmt6, f, toCsv, fCDF, chi2CDF, normalCDF } from "../math";
import type { ProduceResult } from "./types";
import { mean } from "./util";

function rawList(raw: string): string[] {
  if (!raw.trim()) return [];
  return raw
    .split(",")
    .map((s) => s.trim())
    .filter((s) => s.length > 0);
}

function numsFrom(raw: string): number[] {
  return rawList(raw).map((s) => Number(s));
}

function sortedUnique(labels: string[]): string[] {
  return [...new Set(labels)].sort();
}

/* ------------------------------------------------------------------ */
/* Weighted kappa (quadratic similarity weights — matches the engine)  */
/* ------------------------------------------------------------------ */
export function computeWeightedKappaQ(i: Record<string, string>): ProduceResult {
  const r1 = rawList(i.r1 ?? "");
  const r2 = rawList(i.r2 ?? "");
  const cats = sortedUnique([...r1, ...r2]);
  const k = cats.length;
  if (k < 2) throw new Error("Weighted Kappa needs at least 2 categories.");
  const idx = new Map(cats.map((c, j) => [c, j]));
  const counts: number[][] = Array.from({ length: k }, () => Array(k).fill(0));
  const n = Math.min(r1.length, r2.length);
  for (let a = 0; a < n; a++) counts[idx.get(r1[a])!][idx.get(r2[a])!]++;
  const total = counts.flat().reduce((a, b) => a + b, 0);
  const weights: number[][] = Array.from({ length: k }, (_, a) =>
    Array.from({ length: k }, (_, b) => 1 - (a - b) ** 2 / (k - 1) ** 2),
  );
  let po = 0;
  for (let a = 0; a < k; a++) for (let b = 0; b < k; b++) po += weights[a][b] * (counts[a][b] / total);
  const rowM = counts.map((r) => r.reduce((x, y) => x + y, 0) / total);
  const colM = Array.from({ length: k }, (_, b) => counts.reduce((s, r) => s + r[b], 0) / total);
  let pe = 0;
  for (let a = 0; a < k; a++) for (let b = 0; b < k; b++) pe += weights[a][b] * rowM[a] * colM[b];
  const wk = pe < 1 ? (po - pe) / (1 - pe) : 0;
  const varWk = pe < 1 && total > 0 ? (po * (1 - po)) / (total * (1 - pe) ** 2) : 0;
  const se = Math.sqrt(Math.max(varWk, 0));
  const z = se > 0 ? wk / se : 0;
  const p_value = 2 * (1 - normalCDF(Math.abs(z)));
  const alpha = 0.05;

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\kappa_w = 0 \\quad \\text{vs} \\quad H_1: \\kappa_w \\neq 0$$` },
    { num: 2, title: "Agreement table", table: { columns: ["", ...cats], data: counts.map((r, a) => [cats[a], ...r.map(String)]) } },
    { num: 3, title: "Quadratic weights", subresult: "$w_{ij} = 1 - \\frac{(i-j)^2}{(k-1)^2}$" },
    { num: 4, title: "Weighted observed agreement", formula: `$$P_o^w = ${fmt(po)}$$` },
    { num: 5, title: "Weighted expected agreement", formula: `$$P_e^w = ${fmt(pe)}$$` },
    { num: 6, title: "Weighted kappa", formula: `$$\\kappa_w = \\frac{P_o^w - P_e^w}{1 - P_e^w} = ${fmt(wk)}$$` },
    { num: 7, title: "z-statistic and p-value", formula: `$$z = ${fmt(z)}, \\quad p = ${fmt6(p_value)}$$` },
    { num: 8, title: "Decision", formula: p_value < alpha ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. Significant weighted agreement.` : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$.` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [["N", total], ["Categories", k], ["κ_w", fmt(wk)], ["SE", fmt(se)], ["z", fmt(z)], ["p-value", fmt6(p_value)]];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "weighted_kappa_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Sensitivity & specificity (2×2; rows = col1 actual, cols = col2)    */
/* ------------------------------------------------------------------ */
export function computeSensSpecC(i: Record<string, string>): ProduceResult {
  const r1 = rawList(i.r1 ?? "");
  const r2 = rawList(i.r2 ?? "");
  const l1 = sortedUnique(r1);
  const l2 = sortedUnique(r2);
  if (l1.length !== 2 || l2.length !== 2) {
    throw new Error("Requires two binary variables (2×2 table).");
  }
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
  const total = tp + fp + fn + tn;
  const sensitivity = tp + fn > 0 ? tp / (tp + fn) : 0;
  const specificity = tn + fp > 0 ? tn / (tn + fp) : 0;
  const ppv = tp + fp > 0 ? tp / (tp + fp) : 0;
  const npv = tn + fn > 0 ? tn / (tn + fn) : 0;
  const accuracy = total > 0 ? (tp + tn) / total : 0;
  const lrPos = 1 - specificity > 0 ? sensitivity / (1 - specificity) : Infinity;
  const lrNeg = specificity > 0 ? (1 - sensitivity) / specificity : Infinity;
  const f1 = ppv + sensitivity > 0 ? (2 * ppv * sensitivity) / (ppv + sensitivity) : 0;

  const steps = [
    { num: 1, title: "2×2 Confusion matrix", table: { columns: ["Actual ↓ / Predicted →", `Pred ${l2[1]} (+)`, `Pred ${l2[0]} (−)`], data: [[`Actual ${l1[1]} (+)`, tp, fn], [`Actual ${l1[0]} (−)`, fp, tn]] } },
    { num: 2, title: "Sensitivity", formula: `$$Se = \\frac{TP}{TP + FN} = \\frac{${tp}}{${tp + fn}} = ${fmt(sensitivity)}$$` },
    { num: 3, title: "Specificity", formula: `$$Sp = \\frac{TN}{TN + FP} = \\frac{${tn}}{${tn + fp}} = ${fmt(specificity)}$$` },
    { num: 4, title: "Predictive values", formula: `$$PPV = ${fmt(ppv)}, \\quad NPV = ${fmt(npv)}$$` },
    { num: 5, title: "Accuracy and F1", formula: `$$\\text{Accuracy} = ${fmt(accuracy)}, \\quad F_1 = ${fmt(f1)}$$` },
    { num: 6, title: "Likelihood ratios", formula: `$$LR^+ = ${fmt(lrPos)}, \\quad LR^- = ${fmt(lrNeg)}$$` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [
    ["TP", tp], ["FP", fp], ["FN", fn], ["TN", tn], ["N", total],
    ["Sensitivity", fmt(sensitivity)], ["Specificity", fmt(specificity)],
    ["PPV", fmt(ppv)], ["NPV", fmt(npv)], ["Accuracy", fmt(accuracy)],
    ["F1", fmt(f1)], ["LR+", fmt(lrPos)], ["LR−", fmt(lrNeg)],
  ];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "sens_spec_results.csv" };
}

/* ------------------------------------------------------------------ */
/* ROC curve (matches sklearn.metrics.roc_curve + auc)                 */
/* ------------------------------------------------------------------ */
export function computeROCC(i: Record<string, string>): ProduceResult {
  const yRaw = numsFrom(i.y ?? "");
  const score = numsFrom(i.score ?? "");
  const n = Math.min(yRaw.length, score.length);
  if (n < 20) throw new Error("Need at least 20 complete observations.");
  const dv = yRaw.slice(0, n);
  const sc = score.slice(0, n);
  if (new Set(dv).size !== 2) throw new Error("Outcome must be binary.");
  const maxY = Math.max(...dv);
  const yTrue: number[] = dv.map((v) => (v === maxY ? 1 : 0));
  const pos = yTrue.reduce((a, b) => a + b, 0);
  const neg = n - pos;

  const thresholds = [...new Set(sc)].sort((a, b) => b - a);
  const fpr: number[] = [0];
  const tpr: number[] = [0];
  for (const t of thresholds) {
    let tp = 0;
    let fp = 0;
    for (let a = 0; a < n; a++) {
      if (sc[a] >= t) {
        if (yTrue[a]) tp++;
        else fp++;
      }
    }
    tpr.push(pos > 0 ? tp / pos : 0);
    fpr.push(neg > 0 ? fp / neg : 0);
  }
  let auc = 0;
  for (let a = 1; a < fpr.length; a++) auc += ((fpr[a] - fpr[a - 1]) * (tpr[a] + tpr[a - 1])) / 2;

  const steps = [
    { num: 1, title: "ROC construction", subresult: `Positive class = max outcome value; ${pos} events of ${n}.` },
    { num: 2, title: "Curve points (FPR, TPR)", table: { columns: ["FPR", "TPR"], data: fpr.map((v, a) => [fmt(v, 4), fmt(tpr[a], 4)]) } },
    { num: 3, title: "AUC (trapezoidal rule)", formula: `$$AUC = ${fmt(auc)}$$` },
    { num: 4, title: "Interpretation", subresult: `${auc > 0.9 ? "outstanding" : auc > 0.8 ? "excellent" : auc > 0.7 ? "acceptable" : "poor"} discrimination.` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [["AUC", fmt(auc)], ["n", n], ["Events", pos]];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "roc_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Log-rank test (time, event, group)                                  */
/* ------------------------------------------------------------------ */
function survivalArrays(i: Record<string, string>) {
  const t = numsFrom(i.time ?? "");
  const e = numsFrom(i.event ?? "");
  const gRaw = rawList(i.group ?? "");
  const n = Math.min(t.length, e.length, gRaw.length);
  const levels = [...new Set(gRaw.slice(0, n))];
  const g1 = i.group1 && levels.includes(i.group1) ? i.group1 : levels[0];
  const g2 = i.group2 && levels.includes(i.group2) && i.group2 !== g1
    ? i.group2
    : levels.find((l) => l !== g1);
  if (!g1 || !g2) throw new Error("Grouping variable has fewer than 2 distinct levels.");
  const idx: number[] = [];
  const tt: number[] = [];
  const ee: number[] = [];
  for (let a = 0; a < n; a++) {
    if (gRaw[a] !== g1 && gRaw[a] !== g2) continue;
    tt.push(t[a]);
    ee.push(e[a]);
    idx.push(gRaw[a] === g1 ? 0 : 1);
  }
  if (tt.length < 10) throw new Error("Need at least 10 complete observations.");
  return { t: tt, e: ee, g: idx, g1: String(g1), g2: String(g2) };
}

function logrank(t: number[], e: number[], g: number[]): { chi2: number; p: number } {
  const order = t.map((_, a) => a).sort((a, b) => t[a] - t[b]);
  const ts = order.map((a) => t[a]);
  const es = order.map((a) => e[a]);
  const gs = order.map((a) => g[a]);
  const ut = [...new Set(ts)];
  let o1 = 0;
  let e1 = 0;
  let v1 = 0;
  for (const ti of ut) {
    let ne = 0;
    for (let a = 0; a < ts.length; a++) if (ts[a] === ti) ne += es[a];
    if (ne === 0) continue;
    let n1 = 0;
    let n2 = 0;
    for (let a = 0; a < ts.length; a++) {
      if (ts[a] >= ti) {
        if (gs[a] === 0) n1++;
        else n2++;
      }
    }
    const nr = n1 + n2;
    if (nr < 2) continue;
    let d1 = 0;
    for (let a = 0; a < ts.length; a++) if (ts[a] === ti && es[a] === 1 && gs[a] === 0) d1++;
    o1 += d1;
    e1 += (ne * n1) / nr;
    v1 += (ne * n1 * n2 * (nr - ne)) / (nr * nr * (nr - 1));
  }
  if (v1 <= 0) return { chi2: 0, p: 1 };
  const chi2 = (o1 - e1) ** 2 / v1;
  return { chi2, p: 1 - chi2CDF(chi2, 1) };
}

export function computeLogRankC(i: Record<string, string>): ProduceResult {
  const { t, e, g, g1, g2 } = survivalArrays(i);
  const { chi2, p } = logrank(t, e, g);
  const alpha = 0.05;
  const events = e.reduce((a, b) => a + b, 0);

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{The two survival curves are equal} \\quad \\text{vs} \\quad H_1: \\text{They differ}$$` },
    { num: 2, title: "Groups", subresult: `${g1} vs ${g2}; N = ${t.length}, events = ${events}.` },
    { num: 3, title: "Log-rank statistic", formula: `$$\\chi^2 = ${fmt(chi2)}$$` },
    { num: 4, title: "p-value", formula: `$$p = P(\\chi^2_1 > ${fmt(chi2)}) = ${fmt6(p)}$$` },
    { num: 5, title: "Decision", formula: p < alpha ? `$p = ${fmt6(p)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. Survival differs between groups.` : `$p = ${fmt6(p)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$.` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [["N", t.length], ["Events", events], ["χ²", fmt(chi2)], ["p-value", fmt6(p)]];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "log_rank_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Kaplan-Meier (time, event, group)                                   */
/* ------------------------------------------------------------------ */
export function computeKMC(i: Record<string, string>): ProduceResult {
  const { t, e, g, g1, g2 } = survivalArrays(i);
  const { chi2, p } = logrank(t, e, g);
  const alpha = 0.05;

  const km = (grp: number) => {
    const items = t.map((ti, a) => ({ t: ti, e: e[a], g: g[a] })).filter((x) => x.g === grp);
    const ut = [...new Set(items.map((x) => x.t))].sort((a, b) => a - b);
    let s = 1;
    const rows: (string | number)[][] = [];
    let median: string | number = "Not reached";
    for (const ti of ut) {
      const atRisk = items.filter((x) => x.t >= ti).length;
      const ne = items.filter((x) => x.t === ti).reduce((a, b) => a + b.e, 0);
      if (atRisk > 0) s *= 1 - ne / atRisk;
      rows.push([ti, atRisk, ne, fmt(s)]);
      if (median === "Not reached" && s <= 0.5) median = ti;
    }
    return { rows, median };
  };
  const k1 = km(0);
  const k2 = km(1);

  const steps = [
    { num: 1, title: "Kaplan-Meier estimator", formula: `$$\\hat{S}(t) = \\prod_{t_i \\leq t} \\left(1 - \\frac{d_i}{n_i}\\right)$$` },
    { num: 2, title: `Survival table — ${g1}`, table: { columns: ["Time", "At risk", "Events", "S(t)"], data: k1.rows } },
    { num: 3, title: `Survival table — ${g2}`, table: { columns: ["Time", "At risk", "Events", "S(t)"], data: k2.rows } },
    { num: 4, title: "Median survival", formula: `$$\\hat{t}_{50\\%}(${g1}) = ${k1.median}, \\quad \\hat{t}_{50\\%}(${g2}) = ${k2.median}$$` },
    { num: 5, title: "Log-rank comparison", formula: `$$\\chi^2 = ${fmt(chi2)}, \\quad p = ${fmt6(p)}$$` },
    { num: 6, title: "Decision", formula: p < alpha ? `$p = ${fmt6(p)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. Survival curves differ.` : `$p = ${fmt6(p)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$.` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [
    ["N", t.length], ["Events", e.reduce((a, b) => a + b, 0)],
    [`Median (${g1})`, k1.median], [`Median (${g2})`, k2.median],
    ["Log-rank χ²", fmt(chi2)], ["Log-rank p-value", fmt6(p)],
  ];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "km_results.csv" };
}

/* ------------------------------------------------------------------ */
/* ANCOVA (group labels coded, dv, covariate)                          */
/* ------------------------------------------------------------------ */
export function computeANCOVAC(i: Record<string, string>): ProduceResult {
  const gRaw = rawList(i.group ?? "");
  const y = numsFrom(i.y ?? "");
  const cov = numsFrom(i.cov ?? "");
  const n = Math.min(gRaw.length, y.length, cov.length);
  if (n < 10) throw new Error("Need at least 10 complete observations.");
  const g = gRaw.slice(0, n);
  const groups = sortedUnique(g);
  const k = groups.length;
  if (k < 2) throw new Error("Grouping variable has fewer than 2 levels.");

  const yMean = mean(y.slice(0, n));
  const covMean = mean(cov.slice(0, n));
  let Sxx = 0;
  let Sxy = 0;
  for (let a = 0; a < n; a++) {
    Sxx += (cov[a] - covMean) ** 2;
    Sxy += (cov[a] - covMean) * (y[a] - yMean);
  }
  const bCov = Sxy / Sxx;
  const yAdj = y.slice(0, n).map((yi, a) => yi - bCov * (cov[a] - covMean));
  const groupMeans = groups.map((gr) => {
    const vals = yAdj.filter((_, a) => g[a] === gr);
    return mean(vals);
  });
  const groupNs = groups.map((gr) => g.filter((v) => v === gr).length);
  const SSgroup = groups.reduce((s, _, a) => s + groupNs[a] * (groupMeans[a] - yMean) ** 2, 0);
  let SSerror = 0;
  for (let a = 0; a < n; a++) {
    const gi = groups.indexOf(g[a]);
    SSerror += (yAdj[a] - groupMeans[gi]) ** 2;
  }
  const df1 = k - 1;
  const df2 = n - k - 1;
  const MSgroup = SSgroup / df1;
  const MSerror = SSerror / df2;
  const F_stat = MSgroup / MSerror;
  const p_value = 1 - fCDF(F_stat, df1, df2);
  const alpha = 0.05;

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\mu_1 = \\mu_2 = \\cdots = \\mu_k \\text{ (adjusted)} \\quad \\text{vs} \\quad H_1: \\text{At least one differs}$$` },
    { num: 2, title: "Model", formula: `$$Y = \\beta_0 + \\beta_{cov} X_{cov} + \\sum \\gamma_i \\text{Group}_i + \\epsilon$$` },
    { num: 3, title: "Covariate slope", formula: `$$\\hat{\\beta}_{cov} = ${fmt(bCov)}$$` },
    { num: 4, title: "Group means (adjusted)", formula: groups.map((gr, a) => `$$\\bar{y}_{adj,${gr}} = ${fmt(groupMeans[a])}$$`).join(", ") },
    { num: 5, title: "ANOVA table", table: { columns: ["Source", "SS", "df", "MS", "F", "p"], data: [["Group", fmt(SSgroup), df1, fmt(MSgroup), fmt(F_stat), fmt6(p_value)], ["Error", fmt(SSerror), df2, fmt(MSerror), "", ""], ["Total", fmt(SSgroup + SSerror), n - 1, "", "", ""]] } },
    { num: 6, title: "p-value", formula: `$$p = P(F_{${df1},${df2}} > ${fmt(F_stat)}) = ${fmt6(p_value)}$$` },
    { num: 7, title: "Decision", formula: p_value < alpha ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$.` : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$.` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [["k", k], ["n", n], ["F", fmt(F_stat)], ["df1", df1], ["df2", df2], ["p-value", fmt6(p_value)]];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "ancova_results.csv" };
}
