/**
 * Shared table formatting / export helpers used by the Output, Tabulation, and
 * Reporting pages. Keeps cell formatting and CSV/TSV serialization consistent.
 *
 * Table cells hold raw values (numbers, p-values, [low, high] intervals or
 * text). A cell's kind and format come from its column or, in mixed columns,
 * from the table's sparse `cells` map ("row,col" -> {type, format}); the text
 * is produced here, at render time, in the user's number style. The engine's
 * results.format_cell() is the Python twin of formatCell(): both are pinned to
 * shared/format_vectors.json. Rounding is half-up on the exact binary value
 * (JavaScript's toFixed/toExponential), and "-0" never appears.
 */
import { addReportSection } from "./stores";

export interface TableColumn {
  name: string;
  type?: string;
  format?: string;
}

export interface CellFormat {
  type?: string;
  format?: string;
}

export interface TableLike {
  title?: string;
  columns: TableColumn[];
  data: unknown[][];
  cells?: Record<string, CellFormat> | null;
  footnote?: string | null;
}

export type NumberStyle = "apa" | "ama" | "nejm" | "exact";

export const NUMBER_STYLES: { value: NumberStyle; label: string; hint: string }[] = [
  { value: "apa", label: "APA 7", hint: "p = .031, p < .001 (3 decimals, no leading zero)" },
  { value: "ama", label: "AMA (JAMA)", hint: "P = .03, .004 below .01, P < .001, P > .99" },
  { value: "nejm", label: "NEJM", hint: "P = 0.03, 0.004 below 0.01, P<0.001, P>0.99" },
  { value: "exact", label: "Exact", hint: "15 significant digits; p to 4 significant digits" },
];

// Raw p-values in a float column named like one (results saved before
// p-value columns had their own type) are formatted as p-values.
const P_COLUMN = /^(p|p[- _]?value|sig\.?|asymp\. sig\.?|significance|p adj\.?|adjusted p)$/i;

function fixed(v: number, decimals: number): string {
  const s = v.toFixed(decimals);
  return /^-0(\.0*)?$/.test(s) ? s.slice(1) : s;
}

function stripZeros(s: string): string {
  return s.includes(".") ? s.replace(/0+$/, "").replace(/\.$/, "") : s;
}

/** Python's "g" presentation: `digits` significant digits, trailing zeros removed. */
function general(v: number, digits: number): string {
  const p = Math.max(1, digits);
  if (v === 0) return "0";
  const [mantissa, expText] = v.toExponential(p - 1).split("e");
  const exp = parseInt(expText, 10);
  if (exp >= -4 && exp < p) return stripZeros(v.toFixed(Math.max(0, p - 1 - exp)));
  return `${stripZeros(mantissa)}e${exp < 0 ? "-" : "+"}${String(Math.abs(exp)).padStart(2, "0")}`;
}

function grouped(text: string): string {
  const neg = text.startsWith("-");
  const [whole, frac] = (neg ? text.slice(1) : text).split(".");
  const g = /^\d+$/.test(whole) ? whole.replace(/\B(?=(\d{3})+(?!\d))/g, ",") : whole;
  return (neg ? "-" : "") + g + (frac !== undefined ? `.${frac}` : "");
}

/** A number per its format (".4f", ".3g", "d", ".1%", ",.0f"); "exact" ignores the format. */
export function formatNumber(v: number, fmt?: string, style: NumberStyle = "apa"): string {
  if (v === 0) v = 0; // no "-0"
  if (style === "exact") return general(v, 15);
  const f = fmt ?? ".3f";
  if (f === "d") return fixed(v, 0);
  const m = f.match(/^(,?)\.(\d+)([fg%])$/);
  if (!m) return general(v, 15);
  const n = parseInt(m[2], 10);
  const out = m[3] === "f" ? fixed(v, n) : m[3] === "g" ? general(v, n || 1) : `${fixed(v * 100, n)}%`;
  return m[1] && m[3] === "f" ? grouped(out) : out;
}

/** A p-value in a table, per style (no "p =": that is the column header's job). */
export function formatP(p: number, style: NumberStyle = "apa"): string {
  // A p of exactly 0 is underflow, not certainty.
  if (style === "exact") return p > 0 ? general(p, 4) : "< 2.2e-308";
  if (style === "nejm") {
    if (p < 0.001) return "<0.001";
    if (p > 0.99) return ">0.99";
    return fixed(p, p < 0.01 ? 3 : 2);
  }
  if (p < 0.001) return "< .001";
  let text: string;
  if (style === "ama") {
    if (p > 0.99) return "> .99";
    text = fixed(p, p < 0.01 ? 3 : 2);
  } else {
    text = fixed(p, 3);
  }
  return text.startsWith("0.") ? text.slice(1) : text;
}

/** The format of cell (row, col) when it differs from its column's. */
export function cellFormat(b: TableLike, row: number, col: number): CellFormat | undefined {
  return b.cells?.[`${row},${col}`] ?? undefined;
}

/** Display text for one table cell. */
export function formatCell(
  value: unknown,
  col?: TableColumn,
  meta?: CellFormat | null,
  style: NumberStyle = "apa",
): string {
  if (value == null) return "";
  if (typeof value === "string") return value;
  if (typeof value === "boolean") return value ? "true" : "false";
  const kind = meta?.type ?? col?.type;
  const fmt = meta?.format ?? col?.format;
  if (Array.isArray(value)) {
    if (value.length === 2 && value.every((v) => typeof v === "number" && Number.isFinite(v))) {
      return `[${formatNumber(value[0], fmt, style)}, ${formatNumber(value[1], fmt, style)}]`;
    }
    return String(value);
  }
  if (typeof value === "number") {
    if (!Number.isFinite(value)) return "";
    if (kind === "pvalue" || (!meta && kind === "float" && P_COLUMN.test((col?.name ?? "").trim()))) {
      return formatP(value, style);
    }
    if (kind === "int") return fixed(value, 0);
    return formatNumber(value, fmt, style);
  }
  return String(value);
}

/** Every cell of a table as display text, header row first. */
export function tableText(b: TableLike, style: NumberStyle = "apa"): string[][] {
  return [
    b.columns.map((c) => c.name),
    ...b.data.map((row, r) => row.map((cell, c) => formatCell(cell, b.columns[c], cellFormat(b, r, c), style))),
  ];
}

/** A cell at full precision, for machine-readable export (CSV). */
export function rawCell(value: unknown): string {
  if (value == null) return "";
  if (Array.isArray(value)) return `[${value.map((v) => rawCell(v)).join(", ")}]`;
  return String(value);
}

/** Tab-separated, as displayed: pastes into Word or Excel as shown. */
export function tableToTsv(b: TableLike, style: NumberStyle = "apa"): string {
  return tableText(b, style)
    .map((r) => r.join("\t"))
    .join("\n");
}

const csvEscape = (s: string) =>
  s.includes(",") || s.includes('"') || s.includes("\n") ? `"${s.replace(/"/g, '""')}"` : s;

/** Comma-separated at full precision (raw values), for analysis elsewhere. */
export function tableToCsv(b: TableLike): string {
  const lines = [b.columns.map((c) => csvEscape(c.name)).join(",")];
  for (const row of b.data) lines.push(row.map((cell) => csvEscape(rawCell(cell))).join(","));
  return lines.join("\n");
}

/** Convert a table block/payload into a report section (without an id). */
export function tableToSection(b: TableLike, source: string, note?: string) {
  return {
    title: b.title ?? "Table",
    note,
    columns: b.columns.map((c) => ({ name: c.name, type: c.type, format: c.format })),
    rows: b.data,
    cells: b.cells ?? undefined,
    source,
    footnote: (b as { footnote?: string | null }).footnote ?? null,
  };
}

/**
 * Push every table block of a result into the report workspace.
 * Returns the number of tables added.
 */
export function addResultTablesToReport(
  result: { blocks?: unknown[] },
  source: string,
  note?: string,
): number {
  let n = 0;
  for (const b of result.blocks ?? []) {
    const block = b as TableLike & { type?: string };
    if (block?.type === "table") {
      addReportSection(tableToSection(block, source, note));
      n += 1;
    }
  }
  return n;
}

export function downloadText(
  filename: string,
  text: string,
  mime = "text/csv",
): void {
  const blob = new Blob([text], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

/** Rows shown in the spreadsheet grid: the data plus spare rows to type into. */
export function sheetRowCount(dataRows: number): number {
  return dataRows === 0 ? 21 : dataRows + 10;
}

/** A sheet cell's typed value: `{ v }` wrappers unwrapped, blank (null, undefined, whitespace) as undefined. */
function cellValue(cell: unknown): string | number | boolean | undefined {
  let v = cell;
  if (v !== null && typeof v === "object") v = (v as { v?: unknown }).v;
  if (v === null || v === undefined) return undefined;
  if (typeof v === "string" && v.trim() === "") return undefined;
  return v as string | number | boolean;
}

/**
 * Cell edits for spreadsheet rows that do not exist in the engine yet.
 * `dataRows` are the sheet's data rows (header excluded); rows from
 * `fromIndex` on are read, and only cells with something typed in are kept.
 */
export function newRowEdits(
  dataRows: unknown[][],
  fromIndex: number,
): { row: number; values: Record<number, string | number | boolean | null> }[] {
  const out: {
    row: number;
    values: Record<number, string | number | boolean | null>;
  }[] = [];
  for (let i = Math.max(0, fromIndex); i < dataRows.length; i++) {
    const values: Record<number, string | number | boolean | null> = {};
    let any = false;
    (dataRows[i] ?? []).forEach((cell, c) => {
      const v = cellValue(cell);
      if (v === undefined) return;
      values[c] = v;
      any = true;
    });
    if (any) out.push({ row: i + 1, values });
  }
  return out;
}

/**
 * Rows a structure sync should leave the engine with: the sheet's data rows,
 * minus trailing blank rows past the engine's `totalRows` (rows the engine
 * already has are kept, blank or not).
 */
export function structureRowCount(dataRows: unknown[][], totalRows: number): number {
  let n = dataRows.length;
  while (n > totalRows && (dataRows[n - 1] ?? []).every((c) => cellValue(c) === undefined)) n--;
  return n;
}

/**
 * Cells a user typed, read from a Univer `SheetValueChanged` payload (the
 * executed command). Only `sheet.mutation.set-range-values` carries cell
 * values; its `cellValue` is keyed by absolute row then absolute column.
 * Style-only and rich-text-only cells (no own `v`) are skipped.
 */
export function typedCells(
  payload: unknown,
): { row: number; col: number; value: string | number | boolean | null }[] {
  const p = payload as { id?: unknown; params?: { cellValue?: unknown } } | null | undefined;
  if (!p || p.id !== "sheet.mutation.set-range-values") return [];
  const matrix = p.params?.cellValue;
  if (!matrix || typeof matrix !== "object") return [];
  const out: { row: number; col: number; value: string | number | boolean | null }[] = [];
  for (const [rowKey, rowVals] of Object.entries(matrix as Record<string, unknown>)) {
    if (!rowVals || typeof rowVals !== "object") continue;
    for (const [colKey, cell] of Object.entries(rowVals as Record<string, unknown>)) {
      if (!cell || typeof cell !== "object" || !Object.prototype.hasOwnProperty.call(cell, "v")) continue;
      const v = (cell as { v?: unknown }).v;
      out.push({
        row: Number(rowKey),
        col: Number(colKey),
        value: (v ?? null) as string | number | boolean | null,
      });
    }
  }
  return out;
}

/**
 * Grid column indexes of the text (VARCHAR) variables, in the grid's column
 * order. These columns get a text number format so typed values such as
 * `007` stay strings instead of being parsed into numbers.
 */
export function textColumnIndexes(
  columns: string[],
  variables: { name: string; type: string }[],
): number[] {
  const text = new Set(
    variables.filter((v) => /^VARCHAR/i.test(v.type ?? "")).map((v) => v.name),
  );
  const out: number[] = [];
  columns.forEach((c, i) => {
    if (text.has(c)) out.push(i);
  });
  return out;
}

type SheetCell = string | number | boolean | null;
export type RowEdit = { row: number; values: Record<number, SheetCell> };

/** A pending edit; `stamps` holds each cell's edit-order stamp. */
export type StampedEdit = RowEdit & { stamps: Record<number, number> };

/**
 * What a structure sync sent, as edit stamps. `baseRows` is the engine's row
 * count when the sync started. Cells in rows past it were sent from the sheet
 * read taken at `readStamp` (0 if they were not sent); cells in data rows up
 * to it were sent by the save taken at `saveStamp` (0 if none ran). Row 0 is
 * the header: its cells were synced from the read at `headerStamp` (0 if the
 * sync did not apply the header).
 */
export type SyncStamps = {
  baseRows: number;
  readStamp: number;
  saveStamp: number;
  headerStamp: number;
};

/** A SyncStamps that sent nothing: every pending cell is kept. */
export const NOTHING_SENT: SyncStamps = { baseRows: 0, readStamp: 0, saveStamp: 0, headerStamp: 0 };

/**
 * Pending cell edits left after a structure sync. A cell counts as sent when
 * its edit stamp is at or below the stamp of the read or save that covered
 * its row, so edits typed while the sync was in flight are kept. Values are
 * never compared: the sheet and the typed event can hold the same value in
 * different forms (a date string versus its serial). `resync` is true when a
 * kept cell lies past the engine's new last row (`totalRows`), or is a header
 * cell (row 0), which needs another structure sync; blanks in rows past
 * `totalRows` are dropped, since they have nothing to store.
 */
export function pendingAfterSync(
  pending: StampedEdit[],
  sync: SyncStamps,
  totalRows: number,
): { keep: StampedEdit[]; resync: boolean } {
  const keep: StampedEdit[] = [];
  for (const e of pending) {
    const cut =
      e.row === 0
        ? sync.headerStamp
        : e.row > sync.baseRows
          ? sync.readStamp
          : sync.saveStamp;
    const values: Record<number, SheetCell> = {};
    const stamps: Record<number, number> = {};
    let any = false;
    for (const [k, v] of Object.entries(e.values)) {
      const c = Number(k);
      const stamp = e.stamps[c];
      if (stamp !== undefined && stamp <= cut) continue;
      // A blank in a row the engine does not have stores nothing.
      if (e.row > totalRows && cellValue(v) === undefined) continue;
      values[c] = v;
      if (stamp !== undefined) stamps[c] = stamp;
      any = true;
    }
    if (any) keep.push({ row: e.row, values, stamps });
  }
  return { keep, resync: keep.some((e) => e.row === 0 || e.row > totalRows) };
}

/**
 * Put edits whose save failed back into the pending list. A cell already
 * pending with a newer (or equal) stamp wins, since it was typed later.
 * Returns a new list; neither input is changed.
 */
export function mergePending(pending: StampedEdit[], back: StampedEdit[]): StampedEdit[] {
  const out = pending.map((e) => ({ row: e.row, values: { ...e.values }, stamps: { ...e.stamps } }));
  for (const b of back) {
    let row = out.find((e) => e.row === b.row);
    if (!row) out.push((row = { row: b.row, values: {}, stamps: {} }));
    for (const [k, v] of Object.entries(b.values)) {
      const c = Number(k);
      const mine = row.stamps[c];
      const theirs = b.stamps[c] ?? 0;
      if (Object.prototype.hasOwnProperty.call(row.values, c) && (mine ?? 0) >= theirs) continue;
      row.values[c] = v;
      if (b.stamps[c] !== undefined) row.stamps[c] = b.stamps[c];
    }
  }
  return out;
}

/**
 * Latest-call-wins guard for overlapping async work: `start()` returns a
 * token, and only the token of the most recent `start()` is current.
 */
export function latestWins(): { start: () => number; isCurrent: (t: number) => boolean } {
  let seq = 0;
  return { start: () => ++seq, isCurrent: (t) => t === seq };
}
