// Sixteenth batch: the monolith-only solvers that had no shared twin, ported so
// nothing is lost when SolvedExamplesPage is retired.
//
// These are best-effort step-by-step derivations (they intentionally do NOT try
// to bit-match the Python engine for stochastic / sklearn-based tests):
//   two-sample proportion, permutation test, Cochran-Mantel-Haenszel,
//   permutation MANOVA, k-means clustering.
import { parseNums, fmt, fmt6, f, toCsv, chi2CDF, normalCDF } from "../math";
import type { ProduceResult } from "./types";
import { mean } from "./util";

function rawList(raw: string): string[] {
  if (!raw.trim()) return [];
  return raw
    .split(",")
    .map((s) => s.trim())
    .filter((s) => s.length > 0);
}

function parseMatrix(rowsRaw: string): number[][] {
  return (rowsRaw ?? "")
    .split(";")
    .map((r) => r.split(",").map((s) => Number(s.trim())))
    .filter((r) => r.length > 0);
}

function resolveSuccess(labels: string[], success: string): string {
  if (success && labels.includes(success)) return success;
  for (const cand of ["1", "true", "yes"]) {
    const hit = labels.find((l) => l.toLowerCase() === cand);
    if (hit !== undefined) return hit;
  }
  return labels.length > 1 ? labels[1] : labels[0] ?? "";
}

/* ------------------------------------------------------------------ */
/* Two-sample proportion test (dv labels split by group)               */
/* ------------------------------------------------------------------ */
export function computeTwoPropC(i: Record<string, string>): ProduceResult {
  const dv = rawList(i.x ?? "");
  const grp = rawList(i.g ?? "");
  const n = Math.min(dv.length, grp.length);
  const levels = [...new Set(grp.slice(0, n))];
  const g1 = i.group1 && levels.includes(i.group1) ? i.group1 : levels[0];
  const g2 = i.group2 && levels.includes(i.group2) && i.group2 !== g1 ? i.group2 : levels.find((l) => l !== g1);
  if (!g1 || !g2) throw new Error("Grouping variable has fewer than 2 distinct levels.");
  const success = resolveSuccess(dv, i.success ?? "");
  const idx1: number[] = [];
  const idx2: number[] = [];
  for (let a = 0; a < n; a++) {
    if (grp[a] === g1) idx1.push(a);
    else if (grp[a] === g2) idx2.push(a);
  }
  const n1 = idx1.length;
  const n2 = idx2.length;
  if (n1 < 5 || n2 < 5) throw new Error("Each group needs at least 5 observations.");
  const k1 = idx1.filter((a) => dv[a] === success).length;
  const k2 = idx2.filter((a) => dv[a] === success).length;
  const p1 = k1 / n1;
  const p2 = k2 / n2;
  const pPool = (k1 + k2) / (n1 + n2);
  const se = Math.sqrt(pPool * (1 - pPool) * (1 / n1 + 1 / n2));
  const z = (p1 - p2) / se;
  const p_value = 2 * (1 - normalCDF(Math.abs(z)));
  const alpha = 0.05;

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: p_1 = p_2 \\quad \\text{vs} \\quad H_1: p_1 \\neq p_2$$` },
    { num: 2, title: "Sample proportions", formula: `$$\\hat{p}_1 = \\frac{${k1}}{${n1}} = ${fmt(p1)}, \\quad \\hat{p}_2 = \\frac{${k2}}{${n2}} = ${fmt(p2)}$$` },
    { num: 3, title: "Pooled proportion", formula: `$$\\hat{p} = \\frac{${k1} + ${k2}}{${n1} + ${n2}} = ${fmt(pPool)}$$` },
    { num: 4, title: "Standard error", formula: `$$SE = ${fmt(se)}$$` },
    { num: 5, title: "z-statistic", formula: `$$z = \\frac{\\hat{p}_1 - \\hat{p}_2}{SE} = ${fmt(z)}$$` },
    { num: 6, title: "p-value", formula: `$$p = 2 \\times P(Z > |${fmt(z)}|) = ${fmt6(p_value)}$$` },
    { num: 7, title: "Decision", formula: p_value < alpha ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$.` : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$.` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [
    ["Success category", success], ["n₁", n1], ["k₁", k1], ["p̂₁", fmt(p1)],
    ["n₂", n2], ["k₂", k2], ["p̂₂", fmt(p2)], ["p̂ pooled", fmt(pPool)],
    ["z", fmt(z)], ["p-value", fmt6(p_value)],
  ];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "two_prop_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Permutation test (two independent samples, fixed seed)              */
/* ------------------------------------------------------------------ */
export function computePermutationC(i: Record<string, string>): ProduceResult {
  const v1 = parseNums(i.x1 ?? "");
  const v2 = parseNums(i.x2 ?? "");
  if (v1.length < 2 || v2.length < 2) throw new Error("Each group needs at least 2 values.");
  const n1 = v1.length;
  const n2 = v2.length;
  const mean1 = mean(v1);
  const mean2 = mean(v2);
  const obsDiff = mean1 - mean2;
  const combined = [...v1, ...v2];
  const N = combined.length;
  const iters = Math.max(1, Number(i.iter ?? 1000) || 1000);
  let seed = 42;
  const lcg = () => {
    seed = (seed * 1103515245 + 12345) & 0x7fffffff;
    return seed / 0x7fffffff;
  };
  let countExtreme = 0;
  for (let iter = 0; iter < iters; iter++) {
    const perm = [...combined];
    for (let a = N - 1; a > 0; a--) {
      const j = Math.floor(lcg() * (a + 1));
      [perm[a], perm[j]] = [perm[j], perm[a]];
    }
    const permDiff = mean(perm.slice(0, n1)) - mean(perm.slice(n1));
    if (Math.abs(permDiff) >= Math.abs(obsDiff) - 1e-12) countExtreme++;
  }
  const p_value = countExtreme / iters;
  const alpha = 0.05;

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\mu_1 = \\mu_2 \\quad \\text{vs} \\quad H_1: \\mu_1 \\neq \\mu_2$$` },
    { num: 2, title: "Observed means", formula: `$$\\bar{x}_1 = ${fmt(mean1)}, \\quad \\bar{x}_2 = ${fmt(mean2)}$$` },
    { num: 3, title: "Observed difference", formula: `$$\\Delta_{obs} = ${fmt(obsDiff)}$$` },
    { num: 4, title: "Permutation procedure", subresult: `Combine all $N = ${N}$ values, permute $B = ${iters}$ times (fixed seed).` },
    { num: 5, title: "Permutation p-value", formula: `$$p = \\frac{${countExtreme}}{${iters}} = ${fmt6(p_value)}$$` },
    { num: 6, title: "Decision", formula: p_value < alpha ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$.` : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$.` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [
    ["n₁", n1], ["n₂", n2], ["Mean₁", fmt(mean1)], ["Mean₂", fmt(mean2)],
    ["Δ_obs", fmt(obsDiff)], ["B", iters], ["p-value", fmt6(p_value)],
  ];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "permutation_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Cochran-Mantel-Haenszel (outcome × exposure within strata)          */
/* ------------------------------------------------------------------ */
export function computeCMHC(i: Record<string, string>): ProduceResult {
  const outcome = rawList(i.o ?? "");
  const exposure = rawList(i.e ?? "");
  const strata = rawList(i.s ?? "");
  const n = Math.min(outcome.length, exposure.length, strata.length);
  const levels = [...new Set(strata.slice(0, n))];
  if (levels.length < 2) throw new Error("CMH needs at least 2 strata.");
  const lOut = [...new Set(outcome.slice(0, n))].sort();
  const lExp = [...new Set(exposure.slice(0, n))].sort();
  if (lOut.length !== 2 || lExp.length !== 2) {
    throw new Error("Outcome and exposure must each be binary.");
  }

  let sumM = 0;
  let sumE = 0;
  let sumV = 0;
  const strataTable: (string | number)[][] = [];
  for (const s of levels) {
    const t = [
      [0, 0],
      [0, 0],
    ];
    for (let a = 0; a < n; a++) {
      if (strata[a] !== s) continue;
      t[lExp.indexOf(exposure[a])][lOut.indexOf(outcome[a])]++;
    }
    const [a0, b0] = t[0];
    const [c0, d0] = t[1];
    const N = a0 + b0 + c0 + d0;
    const r1 = a0 + b0;
    const r2 = c0 + d0;
    const m1 = a0 + c0;
    const m2 = b0 + d0;
    const Ej = (r1 * m1) / N;
    const Vj = (r1 * r2 * m1 * m2) / (N * N * (N - 1));
    sumM += a0;
    sumE += Ej;
    sumV += Vj;
    strataTable.push([s, a0, b0, c0, d0, N, Number(Ej.toFixed(2)), Number(Vj.toFixed(4))]);
  }
  const CMH = sumV > 0 ? (sumM - sumE) ** 2 / sumV : 0;
  const p_value = 1 - chi2CDF(CMH, 1);
  const alpha = 0.05;

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{The association is null across all strata} \\quad \\text{vs} \\quad H_1: \\text{Association exists}$$` },
    { num: 2, title: "Strata tables (2×2)", table: { columns: ["Stratum", "a", "b", "c", "d", "N", "E(a)", "V(a)"], data: strataTable } },
    { num: 3, title: "CMH statistic", formula: `$$CMH = \\frac{(\\sum M_j - \\sum E_j)^2}{\\sum V_j} = ${fmt(CMH)}$$` },
    { num: 4, title: "df", formula: `$$df = 1$$` },
    { num: 5, title: "p-value", formula: `$$p = P(\\chi^2_1 > ${fmt(CMH)}) = ${fmt6(p_value)}$$` },
    { num: 6, title: "Decision", formula: p_value < alpha ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$.` : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$.` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [["Strata", levels.length], ["CMH", fmt(CMH)], ["df", 1], ["p-value", fmt6(p_value)]];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "cmh_results.csv" };
}

/* ------------------------------------------------------------------ */
/* Permutation MANOVA (Pillai's trace, fixed seed)                     */
/* ------------------------------------------------------------------ */
export function computePermMANOVAC(i: Record<string, string>): ProduceResult {
  const mat = parseMatrix(i.rows ?? "");
  const gRaw = rawList(i.group ?? "");
  const n = Math.min(mat.length, gRaw.length);
  if (n < 4) throw new Error("Need at least 4 complete observations.");
  const y1 = mat.slice(0, n).map((r) => r[0]);
  const y2 = mat.slice(0, n).map((r) => r[1] ?? 0);
  const grp = gRaw.slice(0, n);
  const uniq = [...new Set(grp)];
  const k = uniq.length;
  if (k < 2) throw new Error("Grouping variable needs at least 2 levels.");
  const nIter = Math.max(1, Number(i.iter ?? 1000) || 1000);

  const pillai = (labels: string[]): number => {
    const nn = labels.length;
    const y1m = mean(y1);
    const y2m = mean(y2);
    let T11 = 0;
    let T12 = 0;
    let T22 = 0;
    for (let a = 0; a < nn; a++) {
      T11 += (y1[a] - y1m) ** 2;
      T12 += (y1[a] - y1m) * (y2[a] - y2m);
      T22 += (y2[a] - y2m) ** 2;
    }
    let W11 = 0;
    let W12 = 0;
    let W22 = 0;
    for (const gg of uniq) {
      const idx = labels.map((v, a) => (v === gg ? a : -1)).filter((a) => a >= 0);
      if (idx.length < 2) continue;
      const m1 = idx.reduce((s, a) => s + y1[a], 0) / idx.length;
      const m2 = idx.reduce((s, a) => s + y2[a], 0) / idx.length;
      for (const a of idx) {
        W11 += (y1[a] - m1) ** 2;
        W12 += (y1[a] - m1) * (y2[a] - m2);
        W22 += (y2[a] - m2) ** 2;
      }
    }
    const detW = W11 * W22 - W12 * W12;
    const detT = T11 * T22 - T12 * T12;
    const lambda = detT > 0 ? detW / detT : 0;
    return 1 - Math.sqrt(Math.max(lambda, 0));
  };

  const obs = pillai(grp);
  let seed = 42;
  const lcg = () => {
    seed = (seed * 1103515245 + 12345) & 0x7fffffff;
    return seed / 0x7fffffff;
  };
  let countExtreme = 0;
  for (let iter = 0; iter < nIter; iter++) {
    const perm = [...grp];
    for (let a = n - 1; a > 0; a--) {
      const j = Math.floor(lcg() * (a + 1));
      [perm[a], perm[j]] = [perm[j], perm[a]];
    }
    if (pillai(perm) >= obs - 1e-12) countExtreme++;
  }
  const p_value = countExtreme / nIter;
  const alpha = 0.05;

  const steps = [
    { num: 1, title: "State the hypotheses", formula: `$$H_0: \\text{No group difference on the DVs}$$` },
    { num: 2, title: "Observed Pillai's trace", formula: `$$V_{obs} = ${fmt(obs)}$$` },
    { num: 3, title: "Permutation procedure", subresult: `Permute group labels $B = ${nIter}$ times (fixed seed).` },
    { num: 4, title: "p-value", formula: `$$p = \\frac{${countExtreme}}{${nIter}} = ${fmt6(p_value)}$$` },
    { num: 5, title: "Decision", formula: p_value < alpha ? `$p = ${fmt6(p_value)} < \\alpha \\rightarrow \\text{reject } H_0$.` : `$p = ${fmt6(p_value)} \\geq \\alpha \\rightarrow \\text{fail to reject } H_0$.` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [["k", k], ["n", n], ["V_obs", fmt(obs)], ["p-value", fmt6(p_value)], ["B", nIter]];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "permmanova_results.csv" };
}

/* ------------------------------------------------------------------ */
/* K-means clustering (first two variables, deterministic init)        */
/* ------------------------------------------------------------------ */
export function computeClusterC(i: Record<string, string>): ProduceResult {
  const rows = parseMatrix(i.rows ?? "");
  const pts: [number, number][] = rows.map((r) => [r[0], r[1] ?? 0]);
  if (pts.length < 4) throw new Error("Need at least 4 observations.");
  const K = Math.min(Math.max(2, Number(i.k ?? 3) || 3), pts.length);
  let centroids = pts.slice(0, K).map((p) => [...p] as [number, number]);
  let assignments = pts.map(() => 0);
  for (let iter = 0; iter < 20; iter++) {
    const newAssign = pts.map((pt) => {
      let minD = Infinity;
      let best = 0;
      for (let c = 0; c < K; c++) {
        const d = (pt[0] - centroids[c][0]) ** 2 + (pt[1] - centroids[c][1]) ** 2;
        if (d < minD) {
          minD = d;
          best = c;
        }
      }
      return best;
    });
    if (newAssign.every((a, idx) => a === assignments[idx])) break;
    assignments = newAssign;
    for (let c = 0; c < K; c++) {
      const members = pts.filter((_, idx) => assignments[idx] === c);
      if (members.length > 0) {
        centroids[c] = [mean(members.map((p) => p[0])), mean(members.map((p) => p[1]))];
      }
    }
  }
  const clusterSizes = Array.from({ length: K }, (_, c) => assignments.filter((a) => a === c).length);
  const wss = Array.from({ length: K }, (_, c) => {
    const members = pts.filter((_, idx) => assignments[idx] === c);
    return members.reduce((s, p) => s + (p[0] - centroids[c][0]) ** 2 + (p[1] - centroids[c][1]) ** 2, 0);
  });
  const totalWSS = wss.reduce((a, b) => a + b, 0);

  const steps = [
    { num: 1, title: "K-means clustering", subresult: `$k = ${K}$ clusters, $n = ${pts.length}$ observations` },
    { num: 2, title: "Final centroids", formula: centroids.map((c, idx) => `$$\\mathbf{c}_{${idx + 1}} = (${fmt(c[0])}, ${fmt(c[1])})$$`).join(", ") },
    { num: 3, title: "Cluster sizes", table: { columns: ["Cluster", "Size", "WSS"], data: clusterSizes.map((s, idx) => [`Cluster ${idx + 1}`, s, fmt(wss[idx])]) } },
    { num: 4, title: "Total within-cluster SS", formula: `$$\\text{Total WSS} = ${fmt(totalWSS)}$$` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [["k", K], ["n", pts.length], ["Total WSS", fmt(totalWSS)]];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "cluster_results.csv" };
}
