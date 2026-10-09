/**
 * Shared table formatting / export helpers used by the Output, Tabulation, and
 * Reporting pages. Keeps cell formatting and CSV/TSV serialization consistent.
 */
import { addReportSection } from "./stores";

export interface TableColumn {
  name: string;
  type?: string;
  format?: string;
}

export interface TableLike {
  title?: string;
  columns: TableColumn[];
  data: unknown[][];
  footnote?: string | null;
}

/** Format a cell using its column's type/format (p-values get "< .001" style). */
export function formatCell(value: unknown, col?: TableColumn): string {
  if (value == null) return "";
  if (typeof value === "string") return value;
  if (typeof value === "boolean") return value ? "true" : "false";
  if (typeof value === "number" && Number.isFinite(value)) {
    if (col?.type === "int") return String(Math.round(value));
    const fmt = col?.format ?? ".3f";
    const match = fmt.match(/\.(\d+)f/);
    if (match) {
      const digits = parseInt(match[1], 10);
      const isP = /^(p|p-?value|p_?value|sig\.?|asymp\. sig\.?|significance)$/i.test(
        (col?.name ?? "").trim(),
      );
      if (isP && value > 0 && value < 10 ** -digits) {
        return `< ${(10 ** -digits).toFixed(digits)}`;
      }
      return value.toFixed(digits);
    }
    return String(value);
  }
  return String(value);
}

export function tableToTsv(b: TableLike): string {
  const lines = [b.columns.map((c) => c.name).join("\t")];
  for (const row of b.data) {
    lines.push(row.map((cell, i) => formatCell(cell, b.columns[i])).join("\t"));
  }
  return lines.join("\n");
}

export function tableToCsv(b: TableLike): string {
  const esc = (s: string) =>
    s.includes(",") || s.includes('"') || s.includes("\n")
      ? `"${s.replace(/"/g, '""')}"`
      : s;
  const lines = [b.columns.map((c) => esc(c.name)).join(",")];
  for (const row of b.data) {
    lines.push(row.map((cell, i) => esc(formatCell(cell, b.columns[i]))).join(","));
  }
  return lines.join("\n");
}

/** Convert a table block/payload into a report section (without an id). */
export function tableToSection(b: TableLike, source: string, note?: string) {
  return {
    title: b.title ?? "Table",
    note,
    columns: b.columns.map((c) => ({ name: c.name, type: c.type, format: c.format })),
    rows: b.data as (string | number | null)[][],
    source,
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
