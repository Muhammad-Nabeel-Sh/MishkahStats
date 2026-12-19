// The time limits of the table save queue: an engine that never answers must not lock anything up.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { get } from "svelte/store";

const api = vi.hoisted(() => ({ putTypedTable: vi.fn(), getTypedTables: vi.fn(), importProject: vi.fn() }));
vi.mock("../api", async (importActual) => ({
  ...(await importActual<typeof import("../api")>()),
  ...api,
}));

import { newTable, saveTableLibrary, type StoredTable } from "../dataTables";
import { loadTableWorkspace, openProjectFile } from "../tableWorkspace";
import {
  OPEN_WAIT_MS,
  SEND_LIMIT_MS,
  forgetTableSaves,
  replaceWorkspace,
  saveTableDefinition,
  settleTableSaves,
  tableSaveFailures,
} from "../tableSaves";

const version = (name: string): StoredTable => ({ ...newTable("column", name), id: "t_1" });
const never = () => new Promise<never>(() => {});
const sent = () => api.putTypedTable.mock.calls.map(([r]) => r.name);
const file = {} as File;

beforeEach(() => {
  vi.resetAllMocks();
  vi.useFakeTimers();
  const store = new Map<string, string>();
  vi.stubGlobal("localStorage", {
    getItem: (k: string) => store.get(k) ?? null,
    setItem: (k: string, v: string) => store.set(k, v),
    removeItem: (k: string) => store.delete(k),
  });
  forgetTableSaves();
  api.putTypedTable.mockImplementation(async (r) => r);
  api.getTypedTables.mockResolvedValue([]);
});
afterEach(async () => {
  forgetTableSaves(); // no more retries
  await vi.advanceTimersByTimeAsync(SEND_LIMIT_MS); // let hung requests run out
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe("a save that never returns", () => {
  it("counts as failed after a while, is stopped, and is sent again", async () => {
    api.putTypedTable.mockImplementationOnce(never);
    void saveTableDefinition(version("typed"));
    await vi.advanceTimersByTimeAsync(SEND_LIMIT_MS);
    expect(api.putTypedTable.mock.calls[0][1].aborted).toBe(true);
    expect(get(tableSaveFailures).t_1).toMatch(/“typed”.*did not answer/);
    await vi.advanceTimersByTimeAsync(2000);
    expect(sent()).toEqual(["typed", "typed"]);
    expect(get(tableSaveFailures)).toEqual({});
  });

  it("stops a project from being opened over it, and the workspace goes on", async () => {
    api.putTypedTable.mockImplementationOnce(never);
    void saveTableDefinition(version("typed"));
    await vi.advanceTimersByTimeAsync(0);
    const opening = expect(openProjectFile(file)).rejects.toThrow(/still being saved.*not opened/);
    await vi.advanceTimersByTimeAsync(OPEN_WAIT_MS);
    await opening;
    expect(api.importProject).not.toHaveBeenCalled();
    await vi.advanceTimersByTimeAsync(SEND_LIMIT_MS);
    expect(sent()).toEqual(["typed", "typed"]);
  });

  it("is named when the saves are settled, and its state is what loads", async () => {
    api.putTypedTable.mockImplementation(never);
    void saveTableDefinition(version("typed"));
    const names = settleTableSaves(1000);
    await vi.advanceTimersByTimeAsync(1000);
    expect(await names).toEqual(["typed"]);
    api.getTypedTables.mockResolvedValue([{ id: "t_1", name: "old", datasetId: "d", table: version("old") }]);
    const load = loadTableWorkspace();
    await vi.advanceTimersByTimeAsync(5000);
    expect((await load).tables.map((t) => [t.name, t.datasetId])).toEqual([["typed", "d"]]);
  });
});

describe("loading", () => {
  it("falls back to the browser copy when the engine never answers", async () => {
    api.getTypedTables.mockImplementation(never);
    saveTableLibrary([version("local")]);
    const load = loadTableWorkspace();
    await vi.advanceTimersByTimeAsync(15000);
    expect(await load).toMatchObject({ source: "local", warning: expect.stringMatching(/did not answer/) });
  });

  it("shows no table of the old workspace while a project is being opened", async () => {
    saveTableLibrary([version("old")]);
    let finish: (v: string) => void = () => {};
    const opening = replaceWorkspace(() => new Promise<string>((r) => (finish = r)));
    const load = loadTableWorkspace();
    await vi.advanceTimersByTimeAsync(15000);
    expect(await load).toMatchObject({ source: "unavailable", tables: [] });
    finish("done");
    expect(await opening).toBe("done");
  });
});
