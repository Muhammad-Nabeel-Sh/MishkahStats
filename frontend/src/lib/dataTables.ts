/**
 * Typed data tables (GraphPad Prism style) — model, templates, local library,
 * clipboard handling and cell validation.
 *
 * A table is entered in the layout its design suggests and stored in the engine
 * as an ordinary long-format dataset, so every analysis can use it. The browser
 * keeps a small library of table definitions so reopening the page edits the
 * same table instead of silently creating a new dataset on every visit.
 */

import { formatNumber } from "./tableUtils";

export type TableKind =
  | "column"
  | "xy"
  | "grouped"
  | "contingency"
  | "survival"
  | "parts"
  | "multiple"
  | "nested";

export interface TableKindInfo {
  value: TableKind;
  label: string;
  hint: string;
  /** What the first column means in this layout. */
  firstColumn: string;
  /** Whether columns can be added/removed in this layout. */
  flexibleColumns: boolean;
}

export const TABLE_KINDS: TableKindInfo[] = [
  {
    value: "column",
    label: "Column",
    hint: "One column per group; one value per cell.",
    firstColumn: "Group",
    flexibleColumns: true,
  },
  {
    value: "xy",
    label: "XY",
    hint: "X in the first column, Y replicates in the others.",
    firstColumn: "X",
    flexibleColumns: true,
  },
  {
    value: "grouped",
    label: "Grouped",
    hint: "Rows and columns are two factors; put replicates in a cell separated by commas or semicolons (use semicolons when decimals use commas).",
    firstColumn: "Row factor",
    flexibleColumns: true,
  },
  {
    value: "contingency",
    label: "Contingency",
    hint: "Row labels, column labels and whole-number counts.",
    firstColumn: "Row label",
    flexibleColumns: true,
  },
  {
    value: "survival",
    label: "Survival",
    hint: "Time, event (1 = event, 0 = censored) and group per subject.",
    firstColumn: "Time",
    flexibleColumns: false,
  },
  {
    value: "parts",
    label: "Parts of whole",
    hint: "One row per category and its whole-number count.",
    firstColumn: "Category",
    flexibleColumns: false,
  },
  {
    value: "multiple",
    label: "Multiple variables",
    hint: "One row per variable, one column per subject; rows are correlated with each other.",
    firstColumn: "Variable",
    flexibleColumns: true,
  },
  {
    value: "nested",
    label: "Nested",
    hint: "Outer factor, the inner factor nested inside it, and one value per observation. A nested ANOVA is suggested once an outer level has two inner levels and an inner level has two values.",
    firstColumn: "Outer factor",
    flexibleColumns: false,
  },
];

export interface TableTemplate {
  columns: string[];
  rows: string[][];
}

export const TABLE_TEMPLATES: Record<TableKind, TableTemplate> = {
  column: {
    columns: ["Control", "Treated"],
    rows: [
      ["4.1", "5.6"],
      ["3.9", "6.0"],
      ["4.4", "5.1"],
      ["4.0", "5.8"],
    ],
  },
  xy: {
    columns: ["X", "Y1", "Y2"],
    rows: [
      ["1", "2.1", "2.0"],
      ["2", "3.9", "4.2"],
      ["3", "6.2", "5.8"],
      ["4", "8.1", "7.9"],
    ],
  },
  grouped: {
    columns: ["", "Male", "Female"],
    rows: [
      ["Young", "5.1, 4.8", "5.9, 6.2"],
      ["Old", "6.3, 6.6", "7.4, 7.1"],
    ],
  },
  contingency: {
    columns: ["", "Improved", "Not improved"],
    rows: [
      ["Drug", "28", "12"],
      ["Placebo", "15", "25"],
    ],
  },
  survival: {
    columns: ["Time", "Event", "Group"],
    rows: [
      ["5", "1", "A"],
      ["8", "0", "A"],
      ["12", "1", "A"],
      ["3", "1", "B"],
      ["6", "1", "B"],
      ["9", "0", "B"],
    ],
  },
  parts: {
    columns: ["Category", "Count"],
    rows: [
      ["Improved", "28"],
      ["Unchanged", "17"],
      ["Worse", "11"],
    ],
  },
  multiple: {
    columns: ["Variable", "Subject 1", "Subject 2", "Subject 3", "Subject 4"],
    rows: [
      ["Height", "170", "168", "181", "165"],
      ["Weight", "70", "62", "84", "58"],
      ["Age", "34", "29", "41", "38"],
    ],
  },
  nested: {
    columns: ["Outer factor", "Inner factor", "Value"],
    rows: [
      ["School A", "Class 1", "72"],
      ["School A", "Class 2", "68"],
      ["School B", "Class 3", "77"],
      ["School B", "Class 4", "74"],
    ],
  },
};

export interface CellStyle {
  bold?: boolean;
  italic?: boolean;
  underline?: boolean;
  align?: "left" | "center" | "right";
}

/** An analysis the user added to a table; it reruns with the suggested ones. */
export interface ExtraAnalysis {
  id: string;
  test_id: string;
  params: Record<string, unknown>;
  title: string;
}

export interface StoredTable {
  /** Stable local id (also used to keep the library entry unique). */
  id: string;
  name: string;
  kind: TableKind;
  columns: string[];
  rows: string[][];
  /** Replicate subcolumns per grouped cell (1 = one value per cell). */
  replicates: number;
  /** Test ids the user chose to keep; null = every suggested analysis. */
  enabledAnalyses: string[] | null;
  /** User-edited analysis parameters, keyed by test id. */
  analysisParams: Record<string, Record<string, unknown>>;
  /** Analyses the user added, in the order they are shown. */
  extraAnalyses: ExtraAnalysis[];
  /** Display/export number format per column ("auto", ".2f", ...). */
  formats: string[];
  /** Column widths in CSS pixels. */
  widths: number[];
  /** Sparse per-cell typography ("row:col" -> style). */
  cellStyles: Record<string, CellStyle>;
  /** Engine dataset that holds the long-format version used by analyses. */
  datasetId: string | null;
  updatedAt: number;
  /** ISO timestamp from the engine copy, when the table is server-backed. */
  serverUpdatedAt?: string | null;
}

export const MAX_REPLICATES = 10;

export const FORMAT_OPTIONS = [
  { value: "auto", label: "Auto" },
  { value: "d", label: "0" },
  { value: ".1f", label: "0.0" },
  { value: ".2f", label: "0.00" },
  { value: ".3f", label: "0.000" },
  { value: ".3g", label: "Scientific" },
  { value: ".1%", label: "Percent" },
];

export interface KeyValueStore {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
  removeItem?(key: string): void;
}

export const TABLE_LIBRARY_KEY = "statsdesk.dataTables.v1";

function defaultStorage(): KeyValueStore | null {
  try {
    return typeof localStorage === "undefined" ? null : localStorage;
  } catch {
    return null;
  }
}

export function cloneTemplate(kind: TableKind): TableTemplate {
  const tpl = TABLE_TEMPLATES[kind] ?? TABLE_TEMPLATES.column;
  return {
    columns: [...tpl.columns],
    rows: tpl.rows.map((r) => [...r]),
  };
}

let idCounter = 0;

export function makeTableId(prefix = "t"): string {
  try {
    if (typeof crypto !== "undefined" && crypto.randomUUID) {
      return `${prefix}_${crypto.randomUUID().replace(/-/g, "").slice(0, 12)}`;
    }
  } catch {
    /* fall through */
  }
  idCounter += 1;
  return `${prefix}_${Date.now().toString(36)}_${idCounter}`;
}

/** An id for an analysis added to a table. */
export function makeAnalysisId(): string {
  return makeTableId("a");
}

/** A copy that shares no params with the original. */
export function copyExtraAnalyses(list: ExtraAnalysis[] | undefined): ExtraAnalysis[] {
  return JSON.parse(JSON.stringify(list ?? []));
}

function normalizeExtraAnalyses(raw: unknown): ExtraAnalysis[] {
  if (!Array.isArray(raw)) return [];
  const out: ExtraAnalysis[] = [];
  const ids = new Set<string>();
  for (const item of raw) {
    if (!item || typeof item !== "object") continue;
    const r = item as Record<string, unknown>;
    const testId = typeof r.test_id === "string" ? r.test_id.trim() : "";
    if (!testId) continue;
    const params = r.params ?? {};
    if (typeof params !== "object" || Array.isArray(params)) continue;
    let id = typeof r.id === "string" ? r.id.trim() : "";
    if (!id || ids.has(id)) id = makeAnalysisId();
    ids.add(id);
    const title = typeof r.title === "string" ? r.title.trim() : "";
    out.push({
      id,
      test_id: testId,
      params: JSON.parse(JSON.stringify(params)),
      title: title || testId,
    });
  }
  return out;
}

export function kindLabel(kind: TableKind): string {
  return TABLE_KINDS.find((k) => k.value === kind)?.label ?? "Table";
}

export function newTable(kind: TableKind = "column", name?: string): StoredTable {
  const tpl = cloneTemplate(kind);
  return {
    id: makeTableId(),
    name: name ?? `${kindLabel(kind)} table 1`,
    kind,
    columns: tpl.columns,
    rows: tpl.rows,
    replicates: 1,
    enabledAnalyses: null,
    analysisParams: {},
    extraAnalyses: [],
    formats: tpl.columns.map(() => "auto"),
    widths: tpl.columns.map(() => 160),
    cellStyles: {},
    datasetId: null,
    updatedAt: Date.now(),
  };
}

export function cloneTable(table: StoredTable, name?: string): StoredTable {
  return {
    id: makeTableId(),
    name: name ?? `${table.name} copy`,
    kind: table.kind,
    columns: [...table.columns],
    rows: table.rows.map((r) => [...r]),
    replicates: table.replicates,
    enabledAnalyses: table.enabledAnalyses ? [...table.enabledAnalyses] : null,
    analysisParams: JSON.parse(JSON.stringify(table.analysisParams ?? {})),
    extraAnalyses: copyExtraAnalyses(table.extraAnalyses),
    formats: [...table.formats],
    widths: [...table.widths],
    cellStyles: JSON.parse(JSON.stringify(table.cellStyles ?? {})),
    datasetId: null,
    updatedAt: Date.now(),
    serverUpdatedAt: null,
  };
}

/** Keep every row the same width as the header. */
export function fitRows(columns: string[], rows: string[][]): string[][] {
  return rows.map((row) =>
    Array.from({ length: columns.length }, (_, j) =>
      row[j] == null ? "" : String(row[j]),
    ),
  );
}

export function normalizeTable(raw: unknown): StoredTable | null {
  if (!raw || typeof raw !== "object") return null;
  const r = raw as Record<string, unknown>;
  const kind = TABLE_KINDS.some((k) => k.value === r.kind)
    ? (r.kind as TableKind)
    : null;
  if (!kind) return null;
  if (!Array.isArray(r.columns) || !Array.isArray(r.rows)) return null;
  const allowBlankFirst = kind === "grouped" || kind === "contingency";
  const columns = r.columns.map((c, i) => {
    const text = String(c ?? "").trim();
    if (text) return text;
    return i === 0 && allowBlankFirst ? "" : `Column ${i + 1}`;
  });
  if (columns.length === 0) return null;
  const rows = (r.rows as unknown[][])
    .filter((row) => Array.isArray(row))
    .map((row) => row.map((v) => (v == null ? "" : String(v))));
  const replicates =
    typeof r.replicates === "number" && Number.isFinite(r.replicates)
      ? Math.min(MAX_REPLICATES, Math.max(1, Math.trunc(r.replicates)))
      : 1;
  const enabledAnalyses = Array.isArray(r.enabledAnalyses)
    ? r.enabledAnalyses.map((v) => String(v)).filter(Boolean)
    : null;
  const analysisParams: Record<string, Record<string, unknown>> = {};
  if (r.analysisParams && typeof r.analysisParams === "object") {
    for (const [testId, params] of Object.entries(
      r.analysisParams as Record<string, unknown>,
    )) {
      if (params && typeof params === "object" && !Array.isArray(params)) {
        analysisParams[testId] = { ...(params as Record<string, unknown>) };
      }
    }
  }
  const formats = columns.map((_, i) => {
    const value = Array.isArray(r.formats) ? r.formats[i] : null;
    return typeof value === "string" && value ? value : "auto";
  });
  const widths = columns.map((_, i) => {
    const value = Array.isArray(r.widths) ? Number(r.widths[i]) : null;
    return value && Number.isFinite(value) ? Math.min(600, Math.max(60, value)) : 160;
  });
  const cellStyles: Record<string, CellStyle> = {};
  if (r.cellStyles && typeof r.cellStyles === "object") {
    for (const [key, style] of Object.entries(
      r.cellStyles as Record<string, unknown>,
    )) {
      if (!/^\d+:\d+$/.test(key) || !style || typeof style !== "object") continue;
      const src = style as Record<string, unknown>;
      const clean: CellStyle = {};
      if (src.bold === true) clean.bold = true;
      if (src.italic === true) clean.italic = true;
      if (src.underline === true) clean.underline = true;
      if (src.align === "left" || src.align === "center" || src.align === "right") {
        clean.align = src.align;
      }
      if (Object.keys(clean).length) cellStyles[key] = clean;
    }
  }
  return {
    id:
      typeof r.id === "string" && r.id.trim()
        ? r.id.trim()
        : makeTableId(),
    name:
      typeof r.name === "string" && r.name.trim()
        ? r.name.trim()
        : `${kindLabel(kind)} table`,
    kind,
    columns,
    rows: fitRows(columns, rows),
    replicates,
    enabledAnalyses,
    analysisParams,
    extraAnalyses: normalizeExtraAnalyses(r.extraAnalyses),
    formats,
    widths,
    cellStyles,
    datasetId: typeof r.datasetId === "string" && r.datasetId ? r.datasetId : null,
    updatedAt:
      typeof r.updatedAt === "number" && Number.isFinite(r.updatedAt)
        ? r.updatedAt
        : Date.now(),
    serverUpdatedAt:
      typeof r.serverUpdatedAt === "string" ? r.serverUpdatedAt : null,
  };
}

/** Serializable definition sent to the engine and stored in `.mishkah`. */
export function tableDefinition(
  table: StoredTable,
): Record<string, unknown> {
  return {
    name: table.name,
    kind: table.kind,
    columns: [...table.columns],
    rows: table.rows.map((row) => [...row]),
    replicates: table.replicates,
    enabledAnalyses: table.enabledAnalyses ? [...table.enabledAnalyses] : null,
    analysisParams: JSON.parse(JSON.stringify(table.analysisParams ?? {})),
    extraAnalyses: copyExtraAnalyses(table.extraAnalyses),
    formats: [...table.formats],
    widths: [...table.widths],
    cellStyles: JSON.parse(JSON.stringify(table.cellStyles ?? {})),
    datasetId: table.datasetId,
  };
}

/** Rebuild a local table from the engine/project record. */
export function tableFromRecord(record: {
  id: string;
  name?: string;
  datasetId?: string | null;
  table?: unknown;
  updatedAt?: string | null;
  updated_at?: string | null;
}): StoredTable | null {
  const def =
    record.table && typeof record.table === "object"
      ? (record.table as Record<string, unknown>)
      : {};
  const parsed = normalizeTable({
    ...def,
    id: record.id,
    name: record.name ?? def.name,
    datasetId: record.datasetId ?? def.datasetId,
    serverUpdatedAt: record.updatedAt ?? record.updated_at ?? null,
  });
  return parsed;
}

export function loadTableLibrary(
  storage: KeyValueStore | null = defaultStorage(),
): StoredTable[] {
  try {
    const raw = storage?.getItem(TABLE_LIBRARY_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    const tables = parsed
      .map(normalizeTable)
      .filter((t): t is StoredTable => t !== null);
    const seen = new Set<string>();
    return tables.filter((t) => {
      if (seen.has(t.id)) return false;
      seen.add(t.id);
      return true;
    });
  } catch {
    return [];
  }
}

export function saveTableLibrary(
  tables: StoredTable[],
  storage: KeyValueStore | null = defaultStorage(),
): void {
  try {
    storage?.setItem(TABLE_LIBRARY_KEY, JSON.stringify(tables));
  } catch {
    /* storage full or unavailable — keep working in memory */
  }
}

// ---------------------------------------------------------------------------
// Clipboard: paste a block copied from Excel, Google Sheets or Prism.
// ---------------------------------------------------------------------------

function detectDelimiter(text: string): "\t" | "," | null {
  if (text.includes("\t")) return "\t";
  const lines = text.replace(/\r\n?/g, "\n").replace(/\n$/, "").split("\n");
  // Excel/Sheets/Prism put tabs between cells. A bare comma is ambiguous with
  // the decimal comma the engine accepts ("1,5"), so only treat comma text as
  // CSV when it carries explicit quoting.
  if (
    lines.length > 1 &&
    lines.some((line) => line.includes(",") && line.includes('"'))
  ) {
    return ",";
  }
  return null;
}

/**
 * Parse tab- or comma-separated clipboard text. A single cell is returned as
 * one value so callers can leave ordinary typing/pasting untouched.
 */
export function parseClipboardGrid(text: string): string[][] {
  const clean = text.replace(/^\uFEFF/, "").replace(/\r\n?/g, "\n").replace(/\n$/, "");
  if (!clean) return [];
  const delimiter = detectDelimiter(clean);
  if (!delimiter) {
    const lines = clean.split("\n");
    return lines.length > 1 ? lines.map((line) => [line]) : [[clean]];
  }

  const rows: string[][] = [];
  let row: string[] = [];
  let field = "";
  let quoted = false;

  for (let i = 0; i < clean.length; i += 1) {
    const ch = clean[i];
    if (quoted) {
      if (ch === '"') {
        if (clean[i + 1] === '"') {
          field += '"';
          i += 1;
        } else {
          quoted = false;
        }
      } else {
        field += ch;
      }
    } else if (ch === '"' && field === "") {
      quoted = true;
    } else if (ch === delimiter) {
      row.push(field);
      field = "";
    } else if (ch === "\n") {
      row.push(field);
      rows.push(row);
      row = [];
      field = "";
    } else {
      field += ch;
    }
  }
  row.push(field);
  rows.push(row);
  return rows;
}

/** Paste a block into a table, growing columns/rows as needed. */
export function pasteMatrix(
  table: Pick<StoredTable, "columns" | "rows">,
  startRow: number,
  startColumn: number,
  matrix: string[][],
): { columns: string[]; rows: string[][] } {
  if (matrix.length === 0) {
    return { columns: [...table.columns], rows: table.rows.map((r) => [...r]) };
  }
  const r0 = Math.max(0, startRow);
  const c0 = Math.max(0, startColumn);
  const matrixWidth = Math.max(...matrix.map((r) => r.length), 0);
  const width = Math.max(table.columns.length, c0 + matrixWidth);
  const height = Math.max(table.rows.length, r0 + matrix.length);

  const columns = [...table.columns];
  while (columns.length < width) {
    columns.push(`Column ${columns.length + 1}`);
  }
  const rows = fitRows(columns, table.rows).slice(0, height);
  while (rows.length < height) rows.push(columns.map(() => ""));

  matrix.forEach((sourceRow, i) => {
    sourceRow.forEach((value, j) => {
      if (i + r0 < rows.length && j + c0 < columns.length) {
        rows[i + r0][j + c0] = value;
      }
    });
  });
  return { columns, rows };
}

// ---------------------------------------------------------------------------
// Validation and summaries (mirrors engine/typed_tables.py)
// ---------------------------------------------------------------------------

export function parseNumber(value: unknown): number | null {
  if (value == null) return null;
  const text = String(value).trim();
  if (!text) return null;
  // The engine accepts a decimal comma for single values.
  const n = Number(text.replace(",", "."));
  return Number.isFinite(n) ? n : null;
}

export function splitReplicates(value: unknown): string[] {
  const text = String(value ?? "");
  return text.split(text.includes(";") ? ";" : ",").map((v) => v.trim());
}

/** Split a cell into subcolumn values. XY uses only semicolons so a decimal
 *  comma remains a decimal comma; grouped cells accept comma lists as before. */
export function splitCellReplicates(
  value: unknown,
  mode: "grouped" | "xy" = "grouped",
): string[] {
  const text = String(value ?? "");
  if (mode === "xy") {
    return text.includes(";")
      ? text.split(";").map((v) => v.trim())
      : [text.trim()];
  }
  return splitReplicates(text);
}

/** Join replicate subcolumn values into the engine's cell representation. */
export function joinReplicates(values: string[]): string {
  return values.join("; ");
}

/** The replicate value at a subcolumn index (missing cells are blank). */
export function replicateAt(
  value: unknown,
  index: number,
  mode: "grouped" | "xy" = "grouped",
): string {
  return splitCellReplicates(value, mode)[index] ?? "";
}

/** Replace one replicate value while keeping the other subcolumns intact. */
export function setReplicateAt(
  value: unknown,
  index: number,
  next: string,
  count: number,
  mode: "grouped" | "xy" = "grouped",
): string {
  const values = Array.from({ length: count }, (_, i) =>
    replicateAt(value, i, mode),
  );
  values[index] = next;
  return joinReplicates(values);
}

export interface CellIssue {
  row: number;
  col: number;
  message: string;
}

/** Validate one cell; returns null when the value is acceptable. */
export function cellIssue(
  kind: TableKind,
  columnIndex: number,
  value: unknown,
): string | null {
  const text = String(value ?? "").trim();
  if (!text) return null;
  switch (kind) {
    case "column":
      return parseNumber(text) === null ? "Enter a number." : null;
    case "xy":
      if (columnIndex === 0) {
        return parseNumber(text) === null ? "Enter a number." : null;
      }
      for (const part of splitCellReplicates(text, "xy")) {
        if (part && parseNumber(part) === null) return "Enter a number.";
      }
      return null;
    case "grouped":
      if (columnIndex === 0) return null;
      for (const part of splitReplicates(text)) {
        if (part && parseNumber(part) === null) {
          return "Use numbers separated by commas or semicolons.";
        }
      }
      return null;
    case "contingency":
      if (columnIndex === 0) return null;
      {
        const n = parseNumber(text);
        if (n === null) return "Enter a whole-number count.";
        if (n < 0 || n !== Math.trunc(n)) return "Counts must be non-negative whole numbers.";
        if (n > 1_000_000) return "Counts are limited to 1,000,000 per cell.";
        return null;
      }
    case "parts":
      if (columnIndex === 0) return null;
      if (columnIndex > 1) return null;
      {
        const n = parseNumber(text);
        if (n === null) return "Enter a whole-number count.";
        if (n < 0 || n !== Math.trunc(n)) {
          return "Counts must be non-negative whole numbers.";
        }
        if (n > 1_000_000) return "Counts are limited to 1,000,000 per cell.";
        return null;
      }
    case "survival":
      if (columnIndex === 0) {
        const n = parseNumber(text);
        if (n === null) return "Enter a non-negative time.";
        if (n < 0) return "Time cannot be negative.";
        return null;
      }
      if (columnIndex === 1) {
        const n = parseNumber(text);
        if (n === null) return "Enter 1 (event) or 0 (censored).";
        if (n !== 0 && n !== 1) return "Enter 1 (event) or 0 (censored).";
        return null;
      }
      return null;
    case "multiple":
      if (columnIndex === 0) return null;
      return parseNumber(text) === null ? "Enter a number." : null;
    case "nested":
      if (columnIndex < 2) return null;
      return parseNumber(text) === null ? "Enter a number." : null;
    default:
      return null;
  }
}

export function isBlankRow(row: string[]): boolean {
  return row.every((v) => String(v ?? "").trim() === "");
}

export function tableIssues(table: Pick<StoredTable, "kind" | "columns" | "rows">): CellIssue[] {
  const issues: CellIssue[] = [];
  table.rows.forEach((row, r) => {
    if (isBlankRow(row)) return;
    row.forEach((value, c) => {
      const message = cellIssue(table.kind, c, value);
      if (message) issues.push({ row: r, col: c, message });
    });
    if (table.kind === "xy") {
      const x = String(row[0] ?? "").trim();
      const hasY = row.slice(1).some((v) => String(v ?? "").trim() !== "");
      if (!x && hasY) {
        issues.push({ row: r, col: 0, message: "X is required when Y has a value." });
      }
    }
    if (table.kind === "survival") {
      const hasTime = String(row[0] ?? "").trim() !== "";
      const hasEvent = String(row[1] ?? "").trim() !== "";
      const hasValue = row.some((v) => String(v ?? "").trim() !== "");
      if (hasValue && (!hasTime || !hasEvent)) {
        const col = !hasTime ? 0 : 1;
        issues.push({
          row: r,
          col,
          message: !hasTime ? "Time is required." : "Event (1/0) is required.",
        });
      }
    }
    if (table.kind === "nested") {
      const hasValue = String(row[2] ?? "").trim() !== "";
      if (hasValue) {
        if (!String(row[0] ?? "").trim()) {
          issues.push({ row: r, col: 0, message: "Outer factor is required." });
        }
        if (!String(row[1] ?? "").trim()) {
          issues.push({ row: r, col: 1, message: "Inner factor is required." });
        }
      }
    }
  });
  return issues;
}

export function hasAnyValue(table: Pick<StoredTable, "rows">): boolean {
  return table.rows.some((row) => !isBlankRow(row));
}

function valuesInColumn(
  kind: TableKind,
  rows: string[][],
  columnIndex: number,
): number[] {
  const values: number[] = [];
  if (
    (kind === "parts" && columnIndex === 1) ||
    (kind === "multiple" && columnIndex > 0)
  ) {
    for (const row of rows) {
      const n = parseNumber(row[columnIndex]);
      if (n !== null) values.push(n);
    }
    return values;
  }
  if (
    (kind === "parts" && columnIndex === 0) ||
    (kind === "multiple" && columnIndex === 0)
  ) {
    return values;
  }
  for (const row of rows) {
    if (kind === "grouped" && columnIndex > 0) {
      for (const part of splitReplicates(row[columnIndex])) {
        const n = parseNumber(part);
        if (n !== null) values.push(n);
      }
    } else if (kind === "contingency" && columnIndex > 0) {
      const n = parseNumber(row[columnIndex]);
      if (n !== null) values.push(n);
    } else if (kind === "xy" && columnIndex > 0) {
      const x = parseNumber(row[0]);
      if (x !== null) {
        for (const part of splitCellReplicates(row[columnIndex], "xy")) {
          const y = parseNumber(part);
          if (y !== null) values.push(y);
        }
      }
    } else {
      const n = parseNumber(row[columnIndex]);
      if (n !== null) values.push(n);
    }
  }
  return values;
}

export interface ColumnSummary {
  n: number;
  mean: number | null;
  sd: number | null;
  /** Sum, used for contingency-table totals. */
  total: number | null;
}

export function columnSummaries(
  table: Pick<StoredTable, "kind" | "columns" | "rows">,
): ColumnSummary[] {
  return table.columns.map((_, c) => {
    const values = valuesInColumn(table.kind, table.rows, c);
    if (table.kind === "contingency" || table.kind === "parts") {
      return {
        n: values.length,
        mean: null,
        sd: null,
        total: values.reduce((a, b) => a + b, 0),
      };
    }
    const n = values.length;
    const mean = n ? values.reduce((a, b) => a + b, 0) / n : null;
    const sd =
      n > 1 && mean !== null
        ? Math.sqrt(
            values.reduce((a, b) => a + (b - mean) ** 2, 0) / (n - 1),
          )
        : null;
    return { n, mean, sd, total: null };
  });
}

export function describeTable(
  table: Pick<StoredTable, "kind" | "columns" | "rows">,
): string {
  switch (table.kind) {
    case "column": {
      const groups = columnSummaries(table).filter((s) => s.n > 0).length;
      const values = columnSummaries(table).reduce((a, s) => a + s.n, 0);
      return `${groups} ${groups === 1 ? "group" : "groups"} · ${values} values`;
    }
    case "xy": {
      const pairs = columnSummaries(table)
        .slice(1)
        .reduce((a, s) => a + s.n, 0);
      return `${pairs} X–Y ${pairs === 1 ? "pair" : "pairs"}`;
    }
    case "grouped": {
      const rows = table.rows.filter((r) => !isBlankRow(r)).length;
      const values = columnSummaries(table)
        .slice(1)
        .reduce((a, s) => a + s.n, 0);
      return `${rows} × ${Math.max(table.columns.length - 1, 0)} cells · ${values} values`;
    }
    case "contingency": {
      const total = columnSummaries(table)
        .slice(1)
        .reduce((a, s) => a + (s.total ?? 0), 0);
      const rows = table.rows.filter((r) => !isBlankRow(r)).length;
      return `${rows} × ${Math.max(table.columns.length - 1, 0)} table · N = ${total}`;
    }
    case "survival": {
      let subjects = 0;
      let events = 0;
      const groups = new Set<string>();
      for (const row of table.rows) {
        if (isBlankRow(row)) continue;
        if (parseNumber(row[0]) === null || parseNumber(row[1]) === null) continue;
        subjects += 1;
        if (parseNumber(row[1]) === 1) events += 1;
        groups.add(String(row[2] ?? "").trim() || "All");
      }
      return `${subjects} subjects · ${events} events · ${groups.size} ${groups.size === 1 ? "group" : "groups"}`;
    }
    case "parts": {
      const categories = table.rows.filter(
        (row) => String(row[0] ?? "").trim() !== "" && parseNumber(row[1]) !== null,
      ).length;
      const total = table.rows.reduce(
        (sum, row) => sum + (parseNumber(row[1]) ?? 0),
        0,
      );
      return `${categories} categories · N = ${total}`;
    }
    case "multiple": {
      const variables = table.rows.filter(
        (row) =>
          String(row[0] ?? "").trim() !== "" &&
          row.slice(1).some((v) => parseNumber(v) !== null),
      ).length;
      const subjects = Math.max(table.columns.length - 1, 0);
      return `${variables} variables × ${subjects} subjects`;
    }
    case "nested": {
      const outer = new Set<string>();
      const inner = new Set<string>();
      let values = 0;
      for (const row of table.rows) {
        if (isBlankRow(row)) continue;
        outer.add(String(row[0] ?? "").trim());
        inner.add(String(row[1] ?? "").trim());
        if (parseNumber(row[2]) !== null) values += 1;
      }
      return `${outer.size} outer × ${inner.size} inner levels · ${values} values`;
    }
    default:
      return "";
  }
}

export function tableIsAnalyzable(
  table: Pick<StoredTable, "kind" | "columns" | "rows">,
): boolean {
  if (!hasAnyValue(table)) return false;
  switch (table.kind) {
    case "column":
      return table.rows.some((row) =>
        row.some((value) => parseNumber(value) !== null),
      );
    case "xy":
      return table.rows.some(
        (row) =>
          parseNumber(row[0]) !== null &&
          row.slice(1).some((value) =>
            splitCellReplicates(value, "xy").some(
              (part) => parseNumber(part) !== null,
            ),
          ),
      );
    case "grouped":
      return table.rows.some(
        (row) =>
          String(row[0] ?? "").trim() !== "" &&
          row
            .slice(1)
            .some((cell) =>
              splitReplicates(cell).some((part) => parseNumber(part) !== null),
            ),
      );
    case "contingency":
      return (
        columnSummaries(table)
          .slice(1)
          .reduce((a, s) => a + (s.total ?? 0), 0) > 0
      );
    case "survival":
      return table.rows.some(
        (row) =>
          parseNumber(row[0]) !== null && parseNumber(row[1]) !== null,
      );
    case "parts":
      return table.rows.some((row) => (parseNumber(row[1]) ?? 0) > 0);
    case "multiple":
      return (
        table.rows.filter(
          (row) =>
            String(row[0] ?? "").trim() !== "" &&
            row.slice(1).some((v) => parseNumber(v) !== null),
        ).length >= 2
      );
    case "nested":
      return table.rows.some(
        (row) =>
          String(row[0] ?? "").trim() !== "" &&
          String(row[1] ?? "").trim() !== "" &&
          parseNumber(row[2]) !== null,
      );
    default:
      return false;
  }
}

/** Display text for one value under a column format (raw data is preserved). */
export function formatTableText(value: string, format: string): string {
  if (!format || format === "auto") return value;
  const n = parseNumber(value);
  if (n === null) return value;
  return formatNumber(n, format, "apa");
}

/** Plain text for the Copy button (pastes into Excel/Word/Prism). */
export function tableToClipboard(
  table: Pick<StoredTable, "columns" | "rows">,
  formats?: string[],
): string {
  const cell = (value: string, column: number) =>
    formatTableText(value, formats?.[column] ?? "auto");
  return [
    table.columns.join("\t"),
    ...table.rows.map((row) =>
      row.map((value, c) => cell(value, c)).join("\t"),
    ),
  ].join("\n");
}

export interface GroupedSummaryCell {
  n: number;
  mean: number | null;
  sd: number | null;
  sem: number | null;
}

export interface GroupedSummaryRow {
  label: string;
  groups: GroupedSummaryCell[];
}

/** Replicate summary for a grouped table: one row per row-factor level. */
export function groupedSummaries(
  table: Pick<StoredTable, "columns" | "rows">,
): GroupedSummaryRow[] {
  return table.rows
    .filter((row) => String(row[0] ?? "").trim() !== "")
    .map((row) => ({
      label: String(row[0]).trim(),
      groups: table.columns.slice(1).map((_, c) => {
        const values = splitReplicates(row[c + 1])
          .map((value) => parseNumber(value))
          .filter((value): value is number => value !== null);
        const n = values.length;
        const mean = n ? values.reduce((a, b) => a + b, 0) / n : null;
        const sd =
          n > 1 && mean !== null
            ? Math.sqrt(values.reduce((a, b) => a + (b - mean) ** 2, 0) / (n - 1))
            : null;
        return {
          n,
          mean,
          sd,
          sem: sd !== null && n > 0 ? sd / Math.sqrt(n) : null,
        };
      }),
    }));
}
