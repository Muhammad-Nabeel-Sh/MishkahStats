import type { Step, SummaryTable, ProduceResult } from "./types";
import { parseNums, fmt, fmt6, f, toCsv, rankdata } from "../math";

export { parseNums, fmt, fmt6, f, toCsv, rankdata };

export function mean(a: number[]): number {
  if (a.length === 0) return NaN;
  return a.reduce((s, v) => s + v, 0) / a.length;
}

export function svar(a: number[], ddof = 1): number {
  if (a.length <= ddof) return NaN;
  const m = mean(a);
  return a.reduce((s, v) => s + (v - m) * (v - m), 0) / (a.length - ddof);
}

export function sdev(a: number[], ddof = 1): number {
  return Math.sqrt(svar(a, ddof));
}

export function groupBy(
  x: number[],
  g: string[]
): { groups: number[][]; ns: number[]; means: number[]; vars: number[]; sds: number[] } {
  const map = new Map<string, number[]>();
  for (let i = 0; i < x.length; i++) {
    const key = (g[i] ?? "").trim() || "g1";
    if (!map.has(key)) map.set(key, []);
    map.get(key)!.push(x[i]);
  }
  const groups: number[][] = [];
  const ns: number[] = [];
  const means: number[] = [];
  const vars: number[] = [];
  const sds: number[] = [];
  for (const [, arr] of map) {
    groups.push(arr);
    ns.push(arr.length);
    const m = mean(arr);
    means.push(m);
    const v = svar(arr);
    vars.push(v);
    sds.push(Math.sqrt(v));
  }
  return { groups, ns, means, vars, sds };
}

export class StepLibrary {
  private steps: Step[] = [];
  private n = 0;
  private last: Step | null = null;

  step(title: string, formula?: string, subresult?: string): Step {
    this.n += 1;
    const s: Step = { num: this.n, title };
    if (formula) s.formula = formula.includes("$") ? formula : `$$${formula}$$`;
    if (subresult) s.subresult = subresult;
    this.steps.push(s);
    this.last = s;
    return s;
  }

  table(columns: string[], data: (string | number)[][], filename?: string): Step {
    if (!this.last) throw new Error("table() requires a step() first");
    this.last.table = { columns, data };
    if (filename) {
      this.last.csv_data = toCsv(columns, data);
      this.last.csv_filename = filename;
    }
    return this.last;
  }

  build(summary: SummaryTable, filename: string): ProduceResult {
    return {
      steps: this.steps,
      summary,
      summaryCsv: toCsv(summary.columns, summary.data),
      summaryCsvFilename: filename,
    };
  }
}
