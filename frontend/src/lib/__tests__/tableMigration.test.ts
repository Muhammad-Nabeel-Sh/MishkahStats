// @vitest-environment jsdom
// Moving the tables an old version kept in the browser to the project store.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({ getTypedTables: vi.fn(), putTypedTable: vi.fn(), importProject: vi.fn() }));
vi.mock("../api", async (importActual) => ({
  ...(await importActual<typeof import("../api")>()),
  ...api,
}));

import { loadTableLibrary, newTable, saveTableLibrary, type StoredTable } from "../dataTables";
import { forgetTableSaves } from "../tableSaves";
import { cacheWorkspace, loadTableWorkspace, openProjectFile } from "../tableWorkspace";

const SEEN = "statsdesk.dataTables.serverSeen";
const table = (id: string): StoredTable => ({ ...newTable("column", id), id });
let server: Map<string, unknown>;
let refuse: Set<string>;
const ids = (tables: StoredTable[]) => tables.map((t) => t.id).sort();

beforeEach(() => {
  vi.resetAllMocks();
  vi.useFakeTimers();
  forgetTableSaves();
  localStorage.clear();
  server = new Map();
  refuse = new Set();
  api.getTypedTables.mockImplementation(async () => [...server.values()]);
  api.putTypedTable.mockImplementation(async (rec: { id: string }) => {
    if (refuse.has(rec.id)) throw new Error("refused");
    server.set(rec.id, rec);
    return rec;
  });
  saveTableLibrary([table("a"), table("b"), table("c")]);
});
afterEach(() => {
  forgetTableSaves();
  vi.useRealTimers();
});

describe("moving browser tables to the project store", () => {
  it("moves them all once and then trusts the store", async () => {
    const first = await loadTableWorkspace();
    expect(first.source).toBe("server");
    expect(ids(first.tables)).toEqual(["a", "b", "c"]);
    expect(first.warning).toBeUndefined();
    expect(localStorage.getItem(SEEN)).toBe("1");
    server.clear();
    expect(await loadTableWorkspace()).toEqual({ tables: [], source: "empty" });
  });

  it("keeps a refused table, warns, and moves it on a later visit", async () => {
    refuse.add("b");
    const first = await loadTableWorkspace();
    expect(ids(first.tables)).toEqual(["a", "b", "c"]);
    expect(first.warning).toContain("“b”");
    expect(first.warning).not.toContain("“a”");
    expect(localStorage.getItem(SEEN)).toBeNull();
    cacheWorkspace(first.tables); // as the page does
    expect(ids(loadTableLibrary())).toEqual(["a", "b", "c"]);

    forgetTableSaves(); // the app was closed: no retry is left in memory
    refuse.clear();
    const second = await loadTableWorkspace();
    expect(ids(second.tables)).toEqual(["a", "b", "c"]);
    expect(second.warning).toBeUndefined();
    expect([...server.keys()].sort()).toEqual(["a", "b", "c"]);
    expect(localStorage.getItem(SEEN)).toBe("1");
  });

  it("never reports an empty workspace when every table is refused", async () => {
    refuse = new Set(["a", "b", "c"]);
    const loaded = await loadTableWorkspace();
    expect(loaded.source).not.toBe("empty"); // the page would replace them with a starter table
    expect(ids(loaded.tables)).toEqual(["a", "b", "c"]);
    expect(localStorage.getItem(SEEN)).toBeNull();
  });

  it("does not bring back a table the store dropped after a complete move", async () => {
    await loadTableWorkspace();
    server.delete("b");
    expect(ids((await loadTableWorkspace()).tables)).toEqual(["a", "c"]);
  });

  it("does not add old browser tables to a store that has tables of its own", async () => {
    server.set("z", { id: "z", name: "z", datasetId: null, table: table("z") });
    const loaded = await loadTableWorkspace();
    expect(ids(loaded.tables)).toEqual(["z"]);
    expect(api.putTypedTable).not.toHaveBeenCalled();
  });

  it("stops waiting for a store that does not answer, and keeps the tables", async () => {
    api.putTypedTable.mockReturnValue(new Promise(() => {}));
    const loading = loadTableWorkspace();
    await vi.advanceTimersByTimeAsync(20000);
    const loaded = await loading;
    expect(ids(loaded.tables)).toEqual(["a", "b", "c"]);
    expect(loaded.warning).toContain("“a”");
    expect(localStorage.getItem(SEEN)).toBeNull();
    api.putTypedTable.mockImplementation(async (rec) => (server.set(rec.id, rec), rec));
    await vi.advanceTimersByTimeAsync(120000); // the request times out and the save is repeated
    expect([...server.keys()].sort()).toEqual(["a", "b", "c"]);
  });

  it("sends nothing to a project that was opened meanwhile, and shows that project", async () => {
    refuse = new Set(["a", "b", "c"]);
    let answer!: () => void;
    api.putTypedTable.mockImplementationOnce(
      (rec) => new Promise((_, reject) => (answer = () => reject(new Error(`late ${rec.id}`)))),
    );
    const loading = loadTableWorkspace();
    await vi.advanceTimersByTimeAsync(10);
    const sent = api.putTypedTable.mock.calls.length;
    api.importProject.mockImplementation(async () => {
      server = new Map([["p", { id: "p", name: "p", datasetId: null, table: table("p") }]]);
      return { datasets: {}, missing_builtin: [], entries: [], manifest: {} };
    });
    const opening = openProjectFile(new File(["x"], "p.mishkah"));
    await vi.advanceTimersByTimeAsync(10);
    answer();
    await vi.advanceTimersByTimeAsync(100);
    await opening;
    const loaded = await loading;
    expect(ids(loaded.tables)).toEqual(["p"]);
    await vi.advanceTimersByTimeAsync(120000);
    expect(api.putTypedTable.mock.calls.length).toBe(sent);
    expect([...server.keys()]).toEqual(["p"]);
  });
});
