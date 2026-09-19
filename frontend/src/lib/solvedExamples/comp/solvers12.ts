// MANOVA (Wilks' lambda, Rao F approximation). Tabulation solvers moved to
// `steps/tabulation.ts`.
import { fmt, fmt6, f, toCsv, fCDF } from "../math";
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

function determinant(M: number[][]): number {
  const n = M.length;
  const A = M.map((r) => r.slice());
  let det = 1;
  for (let col = 0; col < n; col++) {
    let pivot = col;
    for (let r = col + 1; r < n; r++) if (Math.abs(A[r][col]) > Math.abs(A[pivot][col])) pivot = r;
    if (Math.abs(A[pivot][col]) < 1e-300) return 0;
    if (pivot !== col) {
      [A[col], A[pivot]] = [A[pivot], A[col]];
      det = -det;
    }
    det *= A[col][col];
    for (let r = col + 1; r < n; r++) {
      const factor = A[r][col] / A[col][col];
      for (let j = col; j < n; j++) A[r][j] -= factor * A[col][j];
    }
  }
  return det;
}

export function computeMANOVAC(i: Record<string, string>): ProduceResult {
  const mat = parseMatrix(i.rows ?? "");
  const gRaw = rawList(i.group ?? "");
  const nTotal = Math.min(mat.length, gRaw.length);
  if (nTotal < 2) throw new Error("Need complete observations.");
  const p = mat[0].length;
  if (p < 2) throw new Error("MANOVA needs at least 2 dependent variables.");

  const levels: string[] = [];
  for (const g of gRaw.slice(0, nTotal)) if (!levels.includes(g)) levels.push(g);
  if (levels.length < 2) throw new Error("Grouping variable has fewer than 2 levels.");
  const groups = levels.map((l) => mat.slice(0, nTotal).filter((_, a) => gRaw[a] === l));
  if (groups.some((g) => g.length < 2)) throw new Error("Each group needs at least 2 complete observations.");

  const ns = groups.map((g) => g.length);
  const N = ns.reduce((a, b) => a + b, 0);
  const colMean = (rows: number[][]) => Array.from({ length: p }, (_, j) => mean(rows.map((r) => r[j])));
  const grand = colMean(mat.slice(0, nTotal));
  const H: number[][] = Array.from({ length: p }, () => Array(p).fill(0));
  const E: number[][] = Array.from({ length: p }, () => Array(p).fill(0));
  groups.forEach((g, gi) => {
    const m = colMean(g);
    const d = m.map((v, j) => v - grand[j]);
    for (let a = 0; a < p; a++) {
      for (let b = 0; b < p; b++) {
        H[a][b] += ns[gi] * d[a] * d[b];
        let s = 0;
        for (const row of g) s += (row[a] - m[a]) * (row[b] - m[b]);
        E[a][b] += s;
      }
    }
  });
  const detE = determinant(E);
  const detEH = determinant(E.map((r, a) => r.map((v, b) => v + H[a][b])));
  const wilks = detE / detEH;
  const df1 = p;
  const df2 = N - p - 1;
  const fApprox = wilks > 0 ? ((1 - wilks) / wilks) * (df2 / df1) : Infinity;
  const p_value = Number.isFinite(fApprox) ? 1 - fCDF(fApprox, df1, df2) : 0;
  const alpha = 0.05;

  const steps = [
    { num: 1, title: "Group statistics", table: { columns: ["Variable", ...levels, "Grand"], data: Array.from({ length: p }, (_, j) => [`V${j + 1}`, ...groups.map((g) => f(colMean(g)[j], 3)), f(grand[j], 3)]) } },
    { num: 2, title: "Hypothesis and error matrices", subresult: "$H = \\sum n_i(\\bar{y}_i - \\bar{y})(\\bar{y}_i - \\bar{y})^\\top$, $E = \\sum (n_i-1)S_i$" },
    { num: 3, title: "Wilks' Lambda", formula: `$$\\Lambda = \\frac{|E|}{|E + H|} = ${fmt(wilks)}$$` },
    { num: 4, title: "Rao F approximation", formula: `$$F = \\frac{1-\\Lambda}{\\Lambda}\\cdot\\frac{df_2}{df_1} = ${fmt(fApprox)}, \\quad df = (${df1}, ${df2})$$` },
    { num: 5, title: "p-value", formula: `$$p = ${fmt6(p_value)}$$` },
    { num: 6, title: "Decision", formula: p_value < alpha ? `$p = ${fmt6(p_value)} < \\alpha = ${alpha} \\rightarrow \\text{reject } H_0$. Group mean vectors differ.` : `$p = ${fmt6(p_value)} \\geq \\alpha = ${alpha} \\rightarrow \\text{fail to reject } H_0$.` },
  ];

  const columns = ["Metric", "Value"];
  const data: (string | number)[][] = [["Wilks' Λ", fmt(wilks)], ["F", fmt(fApprox)], ["df1", df1], ["df2", df2], ["p-value", fmt6(p_value)], ["Variables", p], ["Groups", groups.length]];
  return { steps, summary: { columns, data }, summaryCsv: toCsv(columns, data), summaryCsvFilename: "manova_results.csv" };
}
