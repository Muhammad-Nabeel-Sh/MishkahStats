import { beforeEach, describe, expect, it, vi } from "vitest";
import type { DatasetInfo } from "../types";

const api = vi.hoisted(() => ({
  getDatasets: vi.fn(),
  getMeta: vi.fn(),
  getSyntax: vi.fn(),
  getTypedTables: vi.fn(),
}));
vi.mock("../api", async (importActual) => ({
  ...(await importActual<typeof import("../api")>()),
  ...api,
}));

import { buildFromLong, findLegacyDatasets, offeredLegacyDatasets } from "../tableWorkspace";

function ds(id: string, source = "imported"): DatasetInfo {
  return { id, label: id, n: 1, source };
}

describe("old generated datasets", () => {
  const generated = (id: string) => [{ op: "script", syntax: `* Script output: ${id}`, ts: "" }];
  let columns: Record<string, string[]>;
  let ops: Record<string, { op: string; syntax: string; ts: string }[]>;
  const ids = async () => (await findLegacyDatasets()).map((d) => d.id);

  beforeEach(() => {
    vi.resetAllMocks();
    columns = {};
    ops = {};
    api.getDatasets.mockResolvedValue([ds("my_table"), ds("My_Table_2")]);
    api.getTypedTables.mockResolvedValue([]);
    api.getMeta.mockImplementation(async (id: string) => ({
      id, label: id, n: 1, variables: (columns[id] ?? ["group", "value"]).map((name) => ({ name })),
    }));
    api.getSyntax.mockImplementation(async (id: string) => ops[id] ?? generated(id));
  });

  it("lists a generated dataset that no table uses", async () => {
    ops.My_Table_2 = [
      ...generated("My_Table_2"),
      { op: "replace", syntax: "REPLACE DATASET FROM SPREADSHEET.", ts: "" },
      { op: "project", syntax: "* Opened from project file as My_Table_2.", ts: "" },
    ];
    expect(await ids()).toEqual(["my_table", "My_Table_2"]);
  });

  it("never lists the dataset of a saved table, whatever the case of its name", async () => {
    api.getTypedTables.mockResolvedValue([
      { id: "t_1", name: "My table", datasetId: "MY_TABLE", table: {} },
      { id: "t_2", name: "Other", datasetId: null, table: { datasetId: "my_table_2" } },
    ]);
    expect(await ids()).toEqual([]);
  });

  it("takes links the page knows and the engine does not yet", async () => {
    const found = await findLegacyDatasets(["my_table", null]);
    expect(found.map((d) => d.id)).toEqual(["My_Table_2"]);
  });

  it("reads the links after the list, so a dataset made in between is not offered", async () => {
    api.getDatasets.mockImplementation(async () => {
      api.getTypedTables.mockResolvedValue([{ id: "t_1", name: "My table", datasetId: "my_table", table: {} }]);
      return [ds("my_table")];
    });
    expect(await ids()).toEqual([]);
  });

  it("skips bundled, imported, hand-made and changed datasets, and other names", async () => {
    api.getDatasets.mockResolvedValue([
      ds("my_table", "builtin"), ds("my_table_2"), ds("my_table_3"), ds("my_table_4"), ds("my_table_5"),
      ds("my_table_6"), ds("lab_table"),
    ]);
    ops.my_table_2 = [{ op: "import", syntax: "GET FILE = 'my_table.csv'.", ts: "" }];
    ops.my_table_3 = [{ op: "create", syntax: "CREATE DATASET", ts: "" }];
    ops.my_table_4 = [...generated("my_table_4"), { op: "compute", syntax: "COMPUTE value = 1.", ts: "" }];
    columns.my_table_5 = ["age", "score"];
    expect(await ids()).toEqual(["my_table_6"]);
  });

  it("lists none when the saved tables cannot be read", async () => {
    api.getTypedTables.mockRejectedValue(new Error("down"));
    await expect(findLegacyDatasets()).rejects.toThrow("down");
    expect(await offeredLegacyDatasets()).toEqual([]);
  });

  it("lists none whose history cannot be read", async () => {
    api.getSyntax.mockRejectedValue(new Error("down"));
    await expect(findLegacyDatasets()).rejects.toThrow("down");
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
