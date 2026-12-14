// Rows and columns inserted, removed or moved in the spreadsheet grid, kept
// as engine transform ops by position, in the order they happened.
//
// The engine addresses rows by position (0-based data row) and columns by
// name. A grid row removed from the middle must remove that row in the engine,
// not the last one, and a column inserted in the middle must end up there.
// Positions are taken when each change happens, so applying the ops in order
// gives the engine the grid's layout.

import type { StampedEdit } from "./tableUtils";

export type StructOp =
  | { op: "delete_rows"; rowids: number[] }
  | { op: "insert_rows"; count: number; at?: number }
  | { op: "drop_columns"; columns: string[] }
  | { op: "add_column"; name: string; dtype: "VARCHAR" }
  | { op: "select_columns"; columns: string[] }
  | { op: "rename_column"; column: string; to: string };

export class SheetStructure {
  /** Engine rows once the queued ops are applied. */
  rows: number;
  /** Data rows the grid shows (fewer than `rows` while partly loaded);
   *  grid rows below them are spare rows, not the end of the data. */
  shown: number;
  /** Engine columns, in grid order, once the queued ops are applied. */
  cols: string[];
  ops: StructOp[] = [];
  private reorder = false;

  constructor(rows: number, cols: string[], shown = rows) {
    this.rows = rows;
    this.shown = Math.min(shown, rows);
    this.cols = [...cols];
  }

  /** The grid shows every data row, so rows typed below them are new rows. */
  get complete(): boolean {
    return this.shown === this.rows;
  }

  get changed(): boolean {
    return this.ops.length > 0 || this.reorder;
  }

  /** Sheet rows `start`..`end` (1 = first data row) were removed. */
  removeRows(start: number, end: number) {
    const from = start - 1;
    const to = Math.min(end - 1, this.shown - 1);
    if (from > to) return; // only spare rows below the data
    const rowids = Array.from({ length: to - from + 1 }, (_, k) => from + k);
    this.ops.push({ op: "delete_rows", rowids });
    this.rows -= rowids.length;
    this.shown -= rowids.length;
  }

  /** `count` sheet rows were inserted before sheet row `start`. */
  insertRows(start: number, count: number) {
    const at = start - 1;
    // Among the spare rows: nothing to store yet. Right below the last shown
    // row of a partly loaded dataset would land among unseen rows.
    if (at > this.shown || (at === this.shown && !this.complete)) return;
    this.ops.push({ op: "insert_rows", count, at });
    this.rows += count;
    this.shown += count;
  }

  /** Grid columns `start`..`end` (0-based) were removed. */
  removeCols(start: number, end: number) {
    const gone = this.cols.slice(start, end + 1);
    if (gone.length === 0) return;
    this.ops.push({ op: "drop_columns", columns: gone });
    this.cols.splice(start, gone.length);
  }

  /** `count` grid columns were inserted before column `start` (0-based). */
  insertCols(start: number, count: number) {
    if (start > this.cols.length) return; // past the data: typed headers add them
    const names: string[] = [];
    for (let k = 0; k < count; k++) {
      const name = this.freeName(start + k + 1);
      names.push(name);
      this.ops.push({ op: "add_column", name, dtype: "VARCHAR" });
    }
    this.cols.splice(start, 0, ...names);
    if (start < this.cols.length - count) this.reorder = true;
  }

  /** `count` grid columns from `from` were moved before column `to` (positions before the move). */
  moveCols(from: number, count: number, to: number) {
    if (from >= this.cols.length) return;
    const moved = this.cols.splice(from, count);
    const at = to > from ? to - moved.length : to;
    this.cols.splice(Math.min(at, this.cols.length), 0, ...moved);
    this.reorder = true;
  }

  /**
   * The ops to send, given the grid's header row (blank cells read as
   * `col_<n>`): the queued changes, the column order, header renames, and
   * columns typed past the last one. `cols` is the engine's columns after them.
   */
  plan(header: string[]): { ops: StructOp[]; cols: string[] } {
    const ops = [...this.ops];
    const cols = [...this.cols];
    const width = Math.min(header.length, cols.length);
    const taken = new Set(cols);
    // A grid column's header was typed over: rename what sits there.
    const renames: StructOp[] = [];
    for (let i = 0; i < width; i++) {
      const to = header[i];
      if (to && to !== cols[i] && !taken.has(to)) {
        renames.push({ op: "rename_column", column: cols[i], to });
        taken.add(to);
        cols[i] = to;
      }
    }
    if (this.reorder) ops.push({ op: "select_columns", columns: [...this.cols] });
    ops.push(...renames);
    for (let i = cols.length; i < header.length; i++) {
      if (header[i] && !taken.has(header[i])) {
        ops.push({ op: "add_column", name: header[i], dtype: "VARCHAR" });
        taken.add(header[i]);
        cols.push(header[i]);
      }
    }
    return { ops, cols };
  }

  private freeName(n: number): string {
    let name = `col_${n}`;
    while (this.cols.includes(name)) name = `${name}_`;
    return name;
  }
}

/**
 * Pending edits after sheet rows `start`..`end` were removed: cells in those
 * rows are dropped and the rows below move up. The header (row 0) stays.
 */
export function pendingAfterRemove(
  pending: StampedEdit[],
  start: number,
  end: number,
): StampedEdit[] {
  const n = end - start + 1;
  return pending
    .filter((e) => e.row < start || e.row > end)
    .map((e) => (e.row > end ? { ...e, row: e.row - n } : e));
}

/** Pending edits after `count` sheet rows were inserted before row `start`. */
export function pendingAfterInsert(
  pending: StampedEdit[],
  start: number,
  count: number,
): StampedEdit[] {
  return pending.map((e) => (e.row >= start ? { ...e, row: e.row + count } : e));
}
