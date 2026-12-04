import { describe, expect, it } from "vitest";
import { buildFromLong, legacyTables } from "../tableWorkspace";
import type { DatasetInfo } from "../types";

function ds(id: string, source = "imported"): DatasetInfo {
  return { id, label: id, n: 1, source };
}

describe("legacyTables", () => {
  it("finds only datasets created by the old typed-table page", () => {
    expect(
      legacyTables([
        ds("my_table"),
        ds("my_table_14"),
        ds("My_Table_15"),
        ds("iris", "builtin"),
        ds("survey"),
      ]).map((d) => d.id),
    ).toEqual(["my_table", "my_table_14", "My_Table_15"]);
  });

  it("does not flag an unrelated table dataset", () => {
    expect(legacyTables([ds("lab_table"), ds("pivot_table")])).toEqual([]);
  });
});

describe("buildFromLong", () => {
  it("rebuilds a column table from group/value rows", () => {
    const built = buildFromLong(
      "column",
      ["group", "value"],
      [
        ["A", 1],
        ["B", 2],
        ["A", 3],
        ["B", 4],
      ],
    );
    expect(built.kind).toBe("column");
    expect(built.columns).toEqual(["A", "B"]);
    expect(built.rows).toEqual([
      ["1", "2"],
      ["3", "4"],
    ]);
  });

  it("rebuilds grouped cells and their replicate count", () => {
    const built = buildFromLong(
      "grouped",
      ["row_factor", "column_factor", "value"],
      [
        ["Young", "Male", 5.1],
        ["Young", "Male", 4.8],
        ["Young", "Female", 5.9],
        ["Old", "Male", 6.3],
      ],
    );
    expect(built.kind).toBe("grouped");
    expect(built.replicates).toBe(2);
    expect(built.columns).toEqual(["", "Male", "Female"]);
    expect(built.rows).toContainEqual(["Young", "5.1; 4.8", "5.9"]);
  });

  it("rebuilds contingency counts", () => {
    const built = buildFromLong(
      "contingency",
      ["row", "column"],
      [
        ["Drug", "Yes"],
        ["Drug", "Yes"],
        ["Drug", "No"],
        ["Placebo", "No"],
      ],
    );
    expect(built.kind).toBe("contingency");
    expect(built.rows).toEqual([
      ["Drug", "2", "1"],
      ["Placebo", "0", "1"],
    ]);
  });
});
