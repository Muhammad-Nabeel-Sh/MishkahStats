// Input-mode definitions and the column→CSV input builder for the step-by-step
// solvers. Kept separate from the registry table so the (large) splitter logic
// doesn't sit next to the test-id map.
import type { ProduceResult } from "../types";

export type StepsInputMode =
  | "univ"
  | "two-group"
  | "multi-group"
  | "paired"
  | "correlation"
  | "biserial"
  | "wide-groups"
  | "matrix"
  | "matrix-labels"
  | "matrix-group"
  | "y-predictors"
  | "per-column"
  | "per-column-labels"
  | "mapped"
  | "diag";

export interface DiagSpec {
  /** Key into the modular diagnostics `TEST_COMPUTE` table. */
  name: string;
  /** diag input key -> engine param holding a single column name. */
  cols?: Record<string, string>;
  /** Take exactly two columns from an engine multi-select param. */
  pairs?: { from: string; keys: [string, string] };
  /** diag input key -> engine param holding a scalar option. */
  opts?: Record<string, string>;
}

export interface StepsTestDef {
  mode: StepsInputMode;
  compute: (inputs: Record<string, string>) => ProduceResult;
  /** Params key holding the dependent-variable column (default "dv"). */
  dvRole?: string;
  /** Params key holding the grouping column (default "group"). */
  groupRole?: string;
  /** Params key holding the second column for paired tests (default "dv2"). */
  dv2Role?: string;
  /** Params key for the X column of a correlation (default "x_col"). */
  xRole?: string;
  /** Params key for the Y column of a correlation (default "y_col"). */
  yRole?: string;
  /** Generic map: solver input key -> engine param holding one column. */
  cols?: Record<string, string>;
  /** Take exactly two columns from an engine multi-select param. */
  pairs?: { from: string; keys: [string, string] };
  /** Scalar passthrough: solver input key -> engine param. */
  opts?: Record<string, string>;
  /** Categorical map: solver input key -> engine param holding a label column. */
  labelCols?: Record<string, string>;
}

export interface WindowData {
  columns: string[];
  rows: (string | number | boolean | null)[][];
}

function numeric(v: unknown): number | null {
  if (v == null || v === "") return null;
  const n = Number(v);
  return Number.isFinite(n) ? n : null;
}

function levelKey(v: unknown): string | null {
  if (v == null) return null;
  const s = String(v);
  return s.trim() === "" ? null : s;
}

function sortedLevels(map: Map<string, number[]>): string[] {
  return [...map.keys()].sort((a, b) =>
    a.localeCompare(b, undefined, { numeric: true, sensitivity: "base" }),
  );
}

/**
 * Turns the Analyze dialog's selected columns into the flat CSV inputs the
 * step-by-step solvers consume.  Rows with a missing/non-numeric DV are dropped;
 * two-/multi-group modes additionally drop rows without a grouping value.
 */
export function buildStepsInputs(
  def: StepsTestDef,
  data: WindowData,
  params: Record<string, unknown>,
): Record<string, string> {
  const colIndex = (name: unknown): number =>
    typeof name === "string" && name ? data.columns.indexOf(name) : -1;

  // ── Categorical mapped inputs (raw labels, listwise deletion) ───────
  if (def.labelCols) {
    const refs = Object.entries(def.labelCols).map(([key, param]) => {
      const idx = colIndex(params[param]);
      if (idx < 0) throw new Error(`Select the “${param}” variable first.`);
      return { key, idx };
    });
    const buffers: string[][] = refs.map(() => []);
    for (const row of data.rows) {
      const vals = refs.map((r) => row[r.idx]);
      if (vals.some((v) => v == null || String(v).trim() === "")) continue;
      vals.forEach((v, k) => buffers[k].push(String(v)));
    }
    const rec: Record<string, string> = {};
    refs.forEach((r, k) => (rec[r.key] = buffers[k].join(", ")));
    for (const [key, param] of Object.entries(def.opts ?? {})) {
      const v = params[param];
      if (v != null && v !== "") rec[key] = String(v);
    }
    return rec;
  }

  // ── Rater matrix with raw labels (Fleiss, Krippendorff) ─────────────
  if (def.mode === "matrix-labels") {
    const arr = params.variables;
    const names = Array.isArray(arr) ? arr.map(String) : [];
    if (names.length < 2) throw new Error("Select at least 2 variables.");
    const idxs = names.map((n) => colIndex(n));
    if (idxs.some((i) => i < 0)) throw new Error("Selected variables were not found.");
    const rowStrings: string[] = [];
    for (const row of data.rows) {
      const vals = idxs.map((i) => row[i]);
      if (vals.some((v) => v == null || String(v).trim() === "")) continue;
      rowStrings.push(vals.map(String).join(","));
    }
    const out: Record<string, string> = { rows: rowStrings.join("; ") };
    for (const [key, param] of Object.entries(def.opts ?? {})) {
      const v = params[param];
      if (v != null && v !== "") out[key] = String(v);
    }
    return out;
  }

  const dvRole = def.dvRole ?? "dv";
  const groupRole = def.groupRole ?? "group";
  const out: Record<string, string> = {};

  // ── Multivariate matrix + grouping column (Hotelling's T²) ──────────
  if (def.mode === "matrix-group") {
    const arr = params.variables;
    const names = Array.isArray(arr) ? arr.map(String) : [];
    if (names.length < 1) throw new Error("Select at least 1 variable.");
    const gIdx = colIndex(params.group);
    if (gIdx < 0) throw new Error("Select the grouping variable first.");
    const idxs = names.map((n) => colIndex(n));
    if (idxs.some((i) => i < 0)) throw new Error("Selected variables were not found.");
    const rowStrings: string[] = [];
    const groupVals: string[] = [];
    for (const row of data.rows) {
      const vals = idxs.map((i) => numeric(row[i]));
      const gv = row[gIdx];
      if (gv == null || String(gv).trim() === "" || vals.some((v) => v == null)) continue;
      rowStrings.push((vals as number[]).join(","));
      groupVals.push(String(gv));
    }
    const rec: Record<string, string> = { rows: rowStrings.join("; "), group: groupVals.join(", ") };
    for (const [key, param] of Object.entries(def.opts ?? {})) {
      const v = params[param];
      if (v != null && v !== "") rec[key] = String(v);
    }
    return rec;
  }

  // ── Dependent column + predictor matrix (regression) ────────────────
  if (def.mode === "y-predictors") {
    const yIdx = colIndex(params.dependent);
    if (yIdx < 0) throw new Error("Select the dependent variable first.");
    const arr = params.predictors;
    const names = Array.isArray(arr) ? arr.map(String) : [];
    if (names.length < 1) throw new Error("Select at least one predictor.");
    const idxs = names.map((n) => colIndex(n));
    if (idxs.some((i) => i < 0)) throw new Error("Selected predictors were not found.");
    const yVals: number[] = [];
    const rowStrings: string[] = [];
    for (const row of data.rows) {
      const yv = numeric(row[yIdx]);
      const preds = idxs.map((i) => numeric(row[i]));
      if (yv == null || preds.some((v) => v == null)) continue;
      yVals.push(yv);
      rowStrings.push((preds as number[]).join(","));
    }
    const rec: Record<string, string> = { y: yVals.join(", "), rows: rowStrings.join("; ") };
    for (const [key, param] of Object.entries(def.opts ?? {})) {
      const v = params[param];
      if (v != null && v !== "") rec[key] = String(v);
    }
    return rec;
  }

  // ── Per-column values, independently dropped (tabulation tables) ────
  if (def.mode === "per-column" || def.mode === "per-column-labels") {
    const arr = params.variables;
    const names = Array.isArray(arr) ? arr.map(String) : [];
    if (names.length < 1) throw new Error("Select at least one variable.");
    const idxs = names.map((n) => colIndex(n));
    if (idxs.some((i) => i < 0)) throw new Error("Selected variables were not found.");
    const groups: string[] = [];
    for (const idx of idxs) {
      if (def.mode === "per-column-labels") {
        const vals: string[] = [];
        for (const row of data.rows) {
          const v = row[idx];
          if (v != null && String(v).trim() !== "") vals.push(String(v));
        }
        groups.push(vals.join(", "));
      } else {
        const vals: number[] = [];
        for (const row of data.rows) {
          const v = numeric(row[idx]);
          if (v != null) vals.push(v);
        }
        groups.push(vals.join(", "));
      }
    }
    const rec: Record<string, string> = { groups: groups.join("; ") };
    for (const [key, param] of Object.entries(def.opts ?? {})) {
      const v = params[param];
      if (v != null && v !== "") rec[key] = String(v);
    }
    return rec;
  }

  // ── Generic mapped inputs (diagnostics, regression, agreement) ──────
  if (def.cols || def.pairs || def.opts) {
    const refs: { key: string; idx: number }[] = [];
    for (const [key, param] of Object.entries(def.cols ?? {})) {
      const idx = colIndex(params[param]);
      if (idx < 0) throw new Error(`Select the “${param}” variable first.`);
      refs.push({ key, idx });
    }
    if (def.pairs) {
      const arr = params[def.pairs.from];
      const names = Array.isArray(arr) ? arr.map(String) : [];
      if (names.length !== 2) {
        throw new Error("Select exactly 2 variables for this test.");
      }
      const [k1, k2] = def.pairs.keys;
      const i1 = colIndex(names[0]);
      const i2 = colIndex(names[1]);
      if (i1 < 0 || i2 < 0) throw new Error("Selected variables were not found.");
      refs.push({ key: k1, idx: i1 }, { key: k2, idx: i2 });
    }
    const rec: Record<string, string> = {};
    if (refs.length > 0) {
      const buffers: number[][] = refs.map(() => []);
      for (const row of data.rows) {
        const vals = refs.map((r) => numeric(row[r.idx]));
        if (vals.some((v) => v == null)) continue; // listwise deletion
        vals.forEach((v, k) => buffers[k].push(v as number));
      }
      refs.forEach((r, k) => (rec[r.key] = buffers[k].join(", ")));
    }
    for (const [key, param] of Object.entries(def.opts ?? {})) {
      const v = params[param];
      if (v != null && v !== "") rec[key] = String(v);
    }
    return rec;
  }

  // ── Repeated measures: several selected columns, listwise-aligned ────
  if (def.mode === "wide-groups" || def.mode === "matrix") {
    const arr = params.variables;
    const names = Array.isArray(arr) ? arr.map(String) : [];
    if (names.length < 2) throw new Error("Select at least 2 variables.");
    const idxs = names.map((n) => colIndex(n));
    if (idxs.some((i) => i < 0)) throw new Error("Selected variables were not found.");
    const cols: number[][] = idxs.map(() => []);
    for (const row of data.rows) {
      const vals = idxs.map((i) => numeric(row[i]));
      if (vals.some((v) => v == null)) continue;
      vals.forEach((v, k) => cols[k].push(v as number));
    }
    if (def.mode === "matrix") {
      const rowStrings: string[] = [];
      const subjects = cols[0]?.length ?? 0;
      for (let r = 0; r < subjects; r++) {
        rowStrings.push(cols.map((c) => c[r]).join(","));
      }
      out.rows = rowStrings.join("; ");
      const opts: Record<string, string> = def.opts ?? {};
      for (const [key, param] of Object.entries(opts)) {
        const v = params[param];
        if (v != null && v !== "") out[key] = String(v);
      }
      return out;
    }
    out.groups = cols.map((c) => c.join(", ")).join("; ");
    return out;
  }

  if (def.mode === "paired") {
    const i1 = colIndex(params[dvRole]);
    const i2 = colIndex(params[def.dv2Role ?? "dv2"]);
    if (i1 < 0 || i2 < 0) throw new Error("Select both variables first.");
    const x1: number[] = [];
    const x2: number[] = [];
    for (const row of data.rows) {
      const a = numeric(row[i1]);
      const b = numeric(row[i2]);
      if (a == null || b == null) continue;
      x1.push(a);
      x2.push(b);
    }
    out.x1 = x1.join(", ");
    out.x2 = x2.join(", ");
    return out;
  }

  if (def.mode === "correlation") {
    const i1 = colIndex(params[def.xRole ?? "x_col"]);
    const i2 = colIndex(params[def.yRole ?? "y_col"]);
    if (i1 < 0 || i2 < 0) throw new Error("Select both variables first.");
    const x1: number[] = [];
    const x2: number[] = [];
    for (const row of data.rows) {
      const a = numeric(row[i1]);
      const b = numeric(row[i2]);
      if (a == null || b == null) continue;
      x1.push(a);
      x2.push(b);
    }
    out.x1 = x1.join(", ");
    out.x2 = x2.join(", ");
    return out;
  }

  if (def.mode === "biserial") {
    const gIdx = colIndex(params[groupRole]);
    const vIdx = colIndex(params[dvRole]);
    if (gIdx < 0 || vIdx < 0) throw new Error("Select both variables first.");
    const g: number[] = [];
    const v: number[] = [];
    for (const row of data.rows) {
      const gv = numeric(row[gIdx]);
      const vv = numeric(row[vIdx]);
      if (gv == null || vv == null) continue;
      g.push(gv);
      v.push(vv);
    }
    out.x1 = g.join(", ");
    out.x2 = v.join(", ");
    return out;
  }

  const dvIdx = colIndex(params[dvRole]);
  if (dvIdx < 0) throw new Error("Select the test variable first.");

  if (def.mode === "univ") {
    const x: number[] = [];
    for (const row of data.rows) {
      const v = numeric(row[dvIdx]);
      if (v != null) x.push(v);
    }
    out.x = x.join(", ");
    if (params.mu != null && params.mu !== "") out.mu = String(params.mu);
    if (params.sigma != null && params.sigma !== "") out.sigma = String(params.sigma);
    if (params.trim != null && params.trim !== "") out.trim = String(params.trim);
    if (params.theta != null && params.theta !== "") out.theta = String(params.theta);
    return out;
  }

  const gIdx = colIndex(params[groupRole]);
  if (gIdx < 0) throw new Error("Select the grouping variable first.");

  const byLevel = new Map<string, number[]>();
  for (const row of data.rows) {
    const v = numeric(row[dvIdx]);
    if (v == null) continue;
    const g = levelKey(row[gIdx]);
    if (g == null) continue;
    if (!byLevel.has(g)) byLevel.set(g, []);
    byLevel.get(g)!.push(v);
  }

  if (def.mode === "two-group") {
    let l1 = params.group1 != null ? String(params.group1) : undefined;
    let l2 = params.group2 != null ? String(params.group2) : undefined;
    const levels = sortedLevels(byLevel);
    if (l1 == null || !byLevel.has(l1)) l1 = levels[0];
    if (l2 == null || !byLevel.has(l2)) l2 = levels[1];
    out.x1 = (l1 != null ? byLevel.get(l1) ?? [] : []).join(", ");
    out.x2 = (l2 != null ? byLevel.get(l2) ?? [] : []).join(", ");
    if (params.delta != null && params.delta !== "") out.delta = String(params.delta);
    if (params.trim != null && params.trim !== "") out.trim = String(params.trim);
    if (params.n_perm != null && params.n_perm !== "") out.iter = String(params.n_perm);
    return out;
  }

  const levels = sortedLevels(byLevel);
  out.groups = levels.map((l) => (byLevel.get(l) ?? []).join(", ")).join("; ");
  return out;
}
