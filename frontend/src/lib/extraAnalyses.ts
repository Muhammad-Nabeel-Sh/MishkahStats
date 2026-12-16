// Analyses the user adds to a data table. They rerun on every change of the table, so a step that
// changes data must never be one of them, and no run may save columns to the table's dataset.
import type { Result, SpecField, TestInfo, TestSpec } from "./types";

/** True for an analysis that only reads its dataset ("prep" is the engine's kind for a step that changes data). */
export function canAddToTable(test: TestInfo): boolean {
  return test.kind !== "prep";
}

const SAVE_PREFIX = "save_";

/** An option of the model dialogs that writes a column (residuals, fitted values) to the dataset. */
export function savesToDataset(f: SpecField): boolean {
  return f.kind === "checkbox" && f.name.startsWith(SAVE_PREFIX);
}

/** The params to run with: a live rerun never saves columns, whatever the stored params say. */
export function runnableParams(params: Record<string, unknown>): Record<string, unknown> {
  return Object.fromEntries(Object.entries(params).filter(([name]) => !name.startsWith(SAVE_PREFIX)));
}

export interface MissingColumn {
  /** Label of the field that used the column. */
  field: string;
  column: string;
}

function columnFields(spec: TestSpec | undefined): SpecField[] {
  return [...(spec?.roles ?? []), ...(spec?.options ?? [])].filter((f) =>
    ["variable", "variables", "variables_multi"].includes(f.kind),
  );
}

function namesIn(value: unknown): string[] {
  const list = Array.isArray(value) ? value : [value];
  return list.filter((v): v is string => typeof v === "string" && v !== "");
}

/** Columns the params name that the dataset does not have. */
export function missingColumns(
  spec: TestSpec | undefined,
  params: Record<string, unknown>,
  columns: string[],
): MissingColumn[] {
  return columnFields(spec).flatMap((f) =>
    namesIn(params[f.name])
      .filter((name) => !columns.includes(name))
      .map((column) => ({ field: f.label, column })),
  );
}

export function missingColumnsMessage(missing: MissingColumn[]): string {
  const names = missing.map((m) => `“${m.column}” (${m.field})`).join(", ");
  return missing.length === 1
    ? `This table has no suitable column ${names} any more.`
    : `This table has no suitable columns ${names} any more.`;
}

/** Saved params for the dialog, without the columns a field can no longer offer. */
export function restoreParams(
  spec: TestSpec,
  saved: Record<string, unknown>,
  columnsFor: (f: SpecField) => string[],
): { params: Record<string, unknown>; missing: MissingColumn[] } {
  const params: Record<string, unknown> = JSON.parse(JSON.stringify(saved));
  const missing: MissingColumn[] = [];
  for (const f of columnFields(spec)) {
    const offered = columnsFor(f);
    const gone = namesIn(params[f.name]).filter((name) => !offered.includes(name));
    if (gone.length === 0) continue;
    missing.push(...gone.map((column) => ({ field: f.label, column })));
    const value = params[f.name];
    if (Array.isArray(value)) params[f.name] = value.filter((v) => !gone.includes(v));
    else delete params[f.name];
  }
  return { params, missing };
}

/** The engine reports most failures as a result that starts with an error block: its text, or "". */
export function engineError(result: Result): string {
  const first = result.blocks?.[0];
  return first?.type === "error" ? first.content : "";
}
