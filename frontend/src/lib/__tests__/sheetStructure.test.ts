import { describe, expect, it } from "vitest";
import { SheetStructure, pendingAfterInsert, pendingAfterRemove } from "../sheetStructure";
import type { StampedEdit } from "../tableUtils";

const edit = (row: number, v: string): StampedEdit => ({ row, values: { 0: v }, stamps: { 0: row } });

describe("SheetStructure rows", () => {
  it("removes the grid row's own position, not the last row", () => {
    const s = new SheetStructure(8, ["name", "score"]);
    s.removeRows(3, 3); // sheet row 3 = third data row
    expect(s.ops).toEqual([{ op: "delete_rows", rowids: [2] }]);
    expect(s.rows).toBe(7);
  });

  it("keeps positions consistent over several changes, in order", () => {
    const s = new SheetStructure(5, ["a"]);
    s.removeRows(1, 2); // rows 0,1
    s.insertRows(2, 1); // before what is now data row 1
    expect(s.ops).toEqual([
      { op: "delete_rows", rowids: [0, 1] },
      { op: "insert_rows", count: 1, at: 1 },
    ]);
    expect(s.rows).toBe(4);
  });

  it("ignores spare rows below the data, and clips a range that runs into them", () => {
    const s = new SheetStructure(3, ["a"]);
    s.removeRows(6, 8);
    s.insertRows(9, 2);
    expect(s.ops).toEqual([]);
    s.removeRows(3, 7);
    expect(s.ops).toEqual([{ op: "delete_rows", rowids: [2] }]);
    s.insertRows(3, 1); // right after the last data row: an append
    expect(s.ops[1]).toEqual({ op: "insert_rows", count: 1, at: 2 });
  });
});

describe("SheetStructure columns", () => {
  it("drops a removed column by name", () => {
    const s = new SheetStructure(1, ["a", "b", "c"]);
    s.removeCols(1, 1);
    expect(s.plan(["a", "c"]).ops).toEqual([{ op: "drop_columns", columns: ["b"] }]);
  });

  it("puts a column inserted in the middle where it was inserted", () => {
    const s = new SheetStructure(1, ["a", "b"]);
    s.insertCols(1, 1);
    expect(s.plan(["a", "col_2", "b"]).ops).toEqual([
      { op: "add_column", name: "col_2", dtype: "VARCHAR" },
      { op: "select_columns", columns: ["a", "col_2", "b"] },
    ]);
  });

  it("renames an inserted column whose header was typed", () => {
    const s = new SheetStructure(1, ["a", "b"]);
    s.insertCols(0, 1);
    expect(s.plan(["id", "a", "b"]).ops).toEqual([
      { op: "add_column", name: "col_1", dtype: "VARCHAR" },
      { op: "select_columns", columns: ["col_1", "a", "b"] },
      { op: "rename_column", column: "col_1", to: "id" },
    ]);
  });

  it("needs no reorder for a column appended at the end", () => {
    const s = new SheetStructure(1, ["a"]);
    s.insertCols(1, 1);
    expect(s.plan(["a", "col_2"]).ops).toEqual([{ op: "add_column", name: "col_2", dtype: "VARCHAR" }]);
  });

  it("reorders after a column move", () => {
    const s = new SheetStructure(1, ["a", "b", "c"]);
    s.moveCols(0, 1, 3); // a to the end
    expect(s.cols).toEqual(["b", "c", "a"]);
    s.moveCols(2, 1, 0); // and back to the front
    expect(s.cols).toEqual(["a", "b", "c"]);
    expect(s.plan(["a", "b", "c"]).ops).toEqual([{ op: "select_columns", columns: ["a", "b", "c"] }]);
  });

  it("adds headers typed past the last column, and renames in place", () => {
    const s = new SheetStructure(1, ["a", "b"]);
    expect(s.plan(["a", "weight", "height"]).ops).toEqual([
      { op: "rename_column", column: "b", to: "weight" },
      { op: "add_column", name: "height", dtype: "VARCHAR" },
    ]);
    expect(new SheetStructure(1, ["a", "b"]).plan(["a", "b"]).ops).toEqual([]);
  });

  it("does not rename onto a name another column has", () => {
    const s = new SheetStructure(1, ["a", "b"]);
    expect(s.plan(["b", "b"]).ops).toEqual([]);
  });
});

describe("SheetStructure on a partly loaded dataset", () => {
  it("never touches rows the grid does not show", () => {
    const s = new SheetStructure(1000, ["a"], 100);
    s.removeRows(101, 105); // spare rows below the 100 shown
    s.insertRows(101, 1); // right below the shown rows: unseen rows are there
    expect(s.ops).toEqual([]);
    expect(s.complete).toBe(false);
    s.removeRows(100, 102); // the last shown row and two spare ones
    expect(s.ops).toEqual([{ op: "delete_rows", rowids: [99] }]);
    expect([s.rows, s.shown]).toEqual([999, 99]);
  });
});

describe("SheetStructure.plan columns", () => {
  it("reports the engine's columns after the plan", () => {
    const s = new SheetStructure(1, ["a", "b"]);
    s.insertCols(1, 1);
    expect(s.plan(["a", "x", "b", "c"]).cols).toEqual(["a", "x", "b", "c"]);
  });
});

describe("pending edits follow row changes", () => {
  const pending = [edit(0, "hdr"), edit(2, "two"), edit(4, "four"), edit(6, "six")];

  it("drops cells in removed rows and moves the rows below up", () => {
    expect(pendingAfterRemove(pending, 3, 4).map((e) => [e.row, e.values[0]])).toEqual([
      [0, "hdr"],
      [2, "two"],
      [4, "six"],
    ]);
  });

  it("moves rows down past an insert", () => {
    expect(pendingAfterInsert(pending, 4, 2).map((e) => e.row)).toEqual([0, 2, 6, 8]);
  });
});
