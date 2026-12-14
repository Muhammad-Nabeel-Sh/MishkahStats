import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import {
  cellFormat,
  formatCell,
  formatNumber,
  formatP,
  tableText,
  tableToCsv,
  tableToTsv,
  type NumberStyle,
} from "../tableUtils";
import { tableBlock } from "../report/store";

describe("formatCell", () => {
  it("formats floats per column format", () => {
    expect(formatCell(1.23456, { name: "x", type: "float", format: ".2f" })).toBe("1.23");
  });
  it("rounds ints", () => {
    expect(formatCell(3.7, { name: "n", type: "int" })).toBe("4");
  });
  it("formats p-value columns per style", () => {
    const col = { name: "p-value", type: "pvalue" };
    expect(formatCell(0.0312, col)).toBe(".031");
    expect(formatCell(0.0312, col, null, "ama")).toBe(".03");
    expect(formatCell(0.0312, col, null, "nejm")).toBe("0.03");
    expect(formatCell(0.0002, col, null, "apa")).toBe("< .001");
  });
  it("treats raw p in a float column named p (older results) as a p-value", () => {
    expect(formatCell(0.0002, { name: "p", type: "float", format: ".3f" })).toBe("< .001");
  });
  it("uses the cell's own format in mixed columns", () => {
    const col = { name: "Value", type: "str" };
    expect(formatCell(0.0312, col, { type: "pvalue" })).toBe(".031");
    expect(formatCell(12, col, { type: "int" })).toBe("12");
    expect(formatCell([0.5, 1.25], col, { type: "ci", format: ".2f" })).toBe("[0.50, 1.25]");
  });
  it("renders blanks for null and text verbatim", () => {
    expect(formatCell(null, { name: "x" })).toBe("");
    expect(formatCell("not estimable", { name: "x", type: "float" })).toBe("not estimable");
  });
});

describe("table serialization", () => {
  const table = {
    title: "T",
    columns: [
      { name: "Term", type: "str" },
      { name: "Est", type: "float", format: ".2f" },
      { name: "p", type: "pvalue" },
    ],
    data: [
      ["age", 1.234, 0.04123],
      ["bmi", 0.5, 0.0004],
    ],
  };
  it("builds TSV as displayed, in the chosen style", () => {
    expect(tableToTsv(table)).toBe("Term\tEst\tp\nage\t1.23\t.041\nbmi\t0.50\t< .001");
    expect(tableToTsv(table, "nejm")).toBe("Term\tEst\tp\nage\t1.23\t0.04\nbmi\t0.50\t<0.001");
  });
  it("builds CSV at full precision with quoting", () => {
    const t = { ...table, data: [["a,b", 1.0, 0.04123], ["ci", [0.1, 0.2], null]] };
    expect(tableToCsv(t)).toBe('Term,Est,p\n"a,b",1,0.04123\nci,"[0.1, 0.2]",');
  });
  it("reads sparse cell formats", () => {
    const t = { columns: [{ name: "Metric" }, { name: "Value", type: "str" }],
                data: [["n", 30], ["p-value", 0.012]], cells: { "0,1": { type: "int" }, "1,1": { type: "pvalue" } } };
    expect(cellFormat(t, 1, 1)).toEqual({ type: "pvalue" });
    expect(tableText(t, "ama")).toEqual([["Metric", "Value"], ["n", "30"], ["p-value", ".01"]]);
  });
  it("converts to a report table block, keeping cell formats", () => {
    const src = { kind: "other" as const, label: "test:src" };
    const s = tableBlock({ ...table, title: "Table 3. T", cells: { "0,2": { type: "pvalue" } } }, src, { note: "note" });
    expect(s.caption).toBe("T"); // the number is derived in the report, never stored
    expect(s.source).toEqual(src);
    expect(s.note).toBe("note");
    expect(s.rows.length).toBe(2);
    expect(s.columns[1].format).toBe(".2f");
    expect(s.cells).toEqual({ "0,2": { type: "pvalue" } });
  });
});

// shared/format_vectors.json is generated from the engine's results.format_cell
// and checked by engine/tests_auto/test_table_cells.py: both implementations
// must give the same text for every case.
describe("shared formatting vectors (engine parity)", () => {
  const vectors = JSON.parse(
    readFileSync(new URL("../../../../shared/format_vectors.json", import.meta.url), "utf-8"),
  ) as {
    pvalue: { p: number; style: NumberStyle; text: string }[];
    number: { value: number; format: string; style: NumberStyle; text: string }[];
    cell: { value: unknown; column: { name: string; type?: string; format?: string };
            meta: { type?: string; format?: string } | null; style: NumberStyle; text: string }[];
  };
  it("p-values", () => {
    for (const v of vectors.pvalue) expect(formatP(v.p, v.style), JSON.stringify(v)).toBe(v.text);
  });
  it("numbers", () => {
    for (const v of vectors.number) {
      expect(formatNumber(v.value, v.format, v.style), JSON.stringify(v)).toBe(v.text);
    }
  });
  it("cells", () => {
    for (const v of vectors.cell) {
      expect(formatCell(v.value, v.column, v.meta, v.style), JSON.stringify(v)).toBe(v.text);
    }
  });
});

import { sheetRowCount } from "../tableUtils";
describe("sheetRowCount", () => {
  it("gives 21 rows for an empty dataset and data plus 10 otherwise", () => {
    expect(sheetRowCount(0)).toBe(21);
    expect(sheetRowCount(5)).toBe(15);
  });
});

import { newRowEdits } from "../tableUtils";
describe("newRowEdits", () => {
  it("collects typed cells keyed by column index", () => {
    expect(newRowEdits([[1, 41.5, "2025-03-01"], [2, 37, null]], 0)).toEqual([
      { row: 1, values: { 0: 1, 1: 41.5, 2: "2025-03-01" } },
      { row: 2, values: { 0: 2, 1: 37 } },
    ]);
  });
  it("ignores rows before fromIndex", () => {
    expect(newRowEdits([[9], [5]], 1)).toEqual([{ row: 2, values: { 0: 5 } }]);
  });
  it("skips empty and blank rows", () => {
    expect(newRowEdits([[null, ""], ["  ", undefined]], 0)).toEqual([]);
  });
  it("unwraps { v } cells", () => {
    expect(newRowEdits([[{ v: 3 }]], 0)).toEqual([{ row: 1, values: { 0: 3 } }]);
  });
});

import { typedCells } from "../tableUtils";
describe("typedCells", () => {
  const id = "sheet.mutation.set-range-values";
  it("reads a typed cell at absolute indexes", () => {
    expect(typedCells({ id, params: { cellValue: { 3: { 1: { v: 41.5 } } } } })).toEqual([
      { row: 3, col: 1, value: 41.5 },
    ]);
  });
  it("skips style-only cells", () => {
    expect(typedCells({ id, params: { cellValue: { 2: { 0: { s: "abc" } } } } })).toEqual([]);
  });
  it("ignores other commands and junk", () => {
    expect(typedCells({ id: "sheet.mutation.move-range", params: {} })).toEqual([]);
    expect(typedCells(undefined)).toEqual([]);
  });
  it("returns several cells with absolute indexes", () => {
    expect(
      typedCells({ id, params: { cellValue: { 1: { 0: { v: 1 }, 2: { v: "2025-03-01" } }, 2: { 0: { v: 2 } } } } }),
    ).toEqual([
      { row: 1, col: 0, value: 1 },
      { row: 1, col: 2, value: "2025-03-01" },
      { row: 2, col: 0, value: 2 },
    ]);
  });
  it("maps null and undefined v to null", () => {
    expect(typedCells({ id, params: { cellValue: { 1: { 0: { v: null }, 1: { v: undefined } } } } })).toEqual([
      { row: 1, col: 0, value: null },
      { row: 1, col: 1, value: null },
    ]);
  });
});

import { structureRowCount } from "../tableUtils";
describe("structureRowCount", () => {
  it("ignores blank rows when the engine has none", () => {
    expect(structureRowCount([[null, null]], 0)).toBe(0);
  });
  it("trims trailing blank rows", () => {
    expect(structureRowCount([[1], [null]], 0)).toBe(1);
  });
  it("keeps blank rows that exist in the engine", () => {
    expect(structureRowCount([[null], [null]], 2)).toBe(2);
  });
  it("treats whitespace and empty { v } cells as blank", () => {
    expect(structureRowCount([[1], ["  "], [{ v: "" }]], 1)).toBe(1);
  });
  it("counts filled rows beyond the engine's", () => {
    expect(structureRowCount([[1], [2], [3]], 1)).toBe(3);
  });
  it("handles no rows", () => {
    expect(structureRowCount([], 0)).toBe(0);
  });
});

import { textColumnIndexes } from "../tableUtils";
describe("textColumnIndexes", () => {
  const vars = [
    { name: "id", type: "VARCHAR" },
    { name: "age", type: "DOUBLE" },
    { name: "notes", type: "varchar" },
    { name: "visit", type: "DATE" },
  ];
  it("picks the VARCHAR columns by grid position", () => {
    expect(textColumnIndexes(["id", "age", "notes", "visit"], vars)).toEqual([0, 2]);
  });
  it("follows the grid's column order and skips unknown columns", () => {
    expect(textColumnIndexes(["visit", "notes", "new", "id"], vars)).toEqual([1, 3]);
  });
  it("returns nothing without variables", () => {
    expect(textColumnIndexes(["id"], [])).toEqual([]);
  });
});

import {
  latestWins,
  mergePending,
  pendingAfterSync,
  type StampedEdit,
} from "../tableUtils";
describe("pendingAfterSync", () => {
  // The engine had 3 rows when the sync started. It read the sheet at edit
  // stamp 10 (that covers new rows), saved existing rows at stamp 12, and
  // synced the header it read (stamp 10).
  const sync = { baseRows: 3, readStamp: 10, saveStamp: 12, headerStamp: 10 };
  it("drops a new-row cell stamped before the read, whatever its form", () => {
    // Typed as the date serial 45797; the sheet read gave "2025-05-20".
    const pending: StampedEdit[] = [{ row: 4, values: { 2: 45797 }, stamps: { 2: 9 } }];
    expect(pendingAfterSync(pending, sync, 4)).toEqual({ keep: [], resync: false });
  });
  it("keeps a new-row cell stamped after the read, even with the same value", () => {
    const pending: StampedEdit[] = [
      { row: 4, values: { 0: "x", 1: 5 }, stamps: { 0: 8, 1: 11 } },
    ];
    expect(pendingAfterSync(pending, sync, 4)).toEqual({
      keep: [{ row: 4, values: { 1: 5 }, stamps: { 1: 11 } }],
      resync: false,
    });
  });
  it("keeps an existing-row cell stamped after the save", () => {
    const pending: StampedEdit[] = [
      { row: 2, values: { 0: "a", 1: "b" }, stamps: { 0: 12, 1: 13 } },
    ];
    expect(pendingAfterSync(pending, sync, 4).keep).toEqual([
      { row: 2, values: { 1: "b" }, stamps: { 1: 13 } },
    ]);
  });
  it("uses the save stamp, not the read stamp, for existing rows", () => {
    const pending: StampedEdit[] = [{ row: 3, values: { 0: 1 }, stamps: { 0: 11 } }];
    expect(pendingAfterSync(pending, sync, 4).keep).toEqual([]);
  });
  it("keeps everything when nothing was sent", () => {
    const none = { baseRows: 3, readStamp: 0, saveStamp: 0, headerStamp: 0 };
    const pending: StampedEdit[] = [{ row: 4, values: { 0: "x" }, stamps: { 0: 5 } }];
    expect(pendingAfterSync(pending, none, 3)).toEqual({ keep: pending, resync: true });
  });
  it("asks for another sync when a kept cell is past the new last row", () => {
    const pending: StampedEdit[] = [{ row: 6, values: { 0: "late" }, stamps: { 0: 20 } }];
    expect(pendingAfterSync(pending, sync, 4)).toEqual({ keep: pending, resync: true });
  });
  it("drops blanks past the new last row, so it does not resync forever", () => {
    const pending: StampedEdit[] = [
      { row: 6, values: { 0: "", 1: null }, stamps: { 0: 20, 1: 21 } },
      { row: 3, values: { 0: "" }, stamps: { 0: 22 } },
    ];
    expect(pendingAfterSync(pending, sync, 4)).toEqual({
      keep: [{ row: 3, values: { 0: "" }, stamps: { 0: 22 } }],
      resync: false,
    });
  });
  it("drops a header cell the sync read and synced", () => {
    const pending: StampedEdit[] = [{ row: 0, values: { 1: "group" }, stamps: { 1: 9 } }];
    expect(pendingAfterSync(pending, sync, 4)).toEqual({ keep: [], resync: false });
  });
  it("keeps a header cell typed after the read, and asks for another sync", () => {
    const pending: StampedEdit[] = [{ row: 0, values: { 1: "group" }, stamps: { 1: 11 } }];
    expect(pendingAfterSync(pending, sync, 4)).toEqual({ keep: pending, resync: true });
  });
  it("keeps a header cell when the sync did not sync the header", () => {
    const failed = { ...sync, headerStamp: 0 };
    const pending: StampedEdit[] = [{ row: 0, values: { 1: "" }, stamps: { 1: 5 } }];
    // A cleared header is an edit too: it is not dropped as a blank.
    expect(pendingAfterSync(pending, failed, 4)).toEqual({ keep: pending, resync: true });
  });
  it("does not share value objects with its input", () => {
    const pending: StampedEdit[] = [{ row: 3, values: { 0: 1 }, stamps: { 0: 20 } }];
    const out = pendingAfterSync(pending, sync, 4);
    out.keep[0].values[0] = 2;
    out.keep[0].stamps[0] = 99;
    expect(pending[0].values[0]).toBe(1);
    expect(pending[0].stamps[0]).toBe(20);
  });
});

describe("latestWins", () => {
  it("only the last started call is current", () => {
    const guard = latestWins();
    const a = guard.start();
    const b = guard.start();
    expect(guard.isCurrent(a)).toBe(false);
    expect(guard.isCurrent(b)).toBe(true);
    const c = guard.start();
    expect(guard.isCurrent(b)).toBe(false);
    expect(guard.isCurrent(c)).toBe(true);
  });
  it("guards are independent", () => {
    const g1 = latestWins();
    const g2 = latestWins();
    const t = g1.start();
    g2.start();
    expect(g1.isCurrent(t)).toBe(true);
  });
});

describe("mergePending", () => {
  it("puts failed cells back into an empty list", () => {
    const back: StampedEdit[] = [{ row: 2, values: { 0: "a" }, stamps: { 0: 3 } }];
    expect(mergePending([], back)).toEqual(back);
  });
  it("keeps a newer pending cell over the failed one, and adds the rest", () => {
    const pending: StampedEdit[] = [{ row: 2, values: { 0: "new" }, stamps: { 0: 9 } }];
    const back: StampedEdit[] = [
      { row: 2, values: { 0: "old", 1: "b" }, stamps: { 0: 3, 1: 4 } },
      { row: 5, values: { 0: 1 }, stamps: { 0: 5 } },
    ];
    expect(mergePending(pending, back)).toEqual([
      { row: 2, values: { 0: "new", 1: "b" }, stamps: { 0: 9, 1: 4 } },
      { row: 5, values: { 0: 1 }, stamps: { 0: 5 } },
    ]);
  });
  it("does not change its inputs", () => {
    const pending: StampedEdit[] = [{ row: 2, values: { 0: "x" }, stamps: { 0: 1 } }];
    const back: StampedEdit[] = [{ row: 2, values: { 1: "y" }, stamps: { 1: 2 } }];
    mergePending(pending, back);
    expect(pending).toEqual([{ row: 2, values: { 0: "x" }, stamps: { 0: 1 } }]);
    expect(back).toEqual([{ row: 2, values: { 1: "y" }, stamps: { 1: 2 } }]);
  });
});
