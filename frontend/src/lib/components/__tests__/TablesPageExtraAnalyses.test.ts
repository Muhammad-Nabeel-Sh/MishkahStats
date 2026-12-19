// @vitest-environment jsdom
// Analyses the user adds to a data table: they rerun with it, keep their card when they fail, and are saved.
import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/svelte";
import { get } from "svelte/store";

const api = vi.hoisted(() => ({
  getTests: vi.fn(),
  getDatasets: vi.fn(),
  getTypedTables: vi.fn(),
  putTypedTable: vi.fn(),
  saveTypedTable: vi.fn(),
  deleteTypedTable: vi.fn(),
  deleteDataset: vi.fn(),
  analyze: vi.fn(),
  getMeta: vi.fn(),
  getLevels: vi.fn(),
  submitJob: vi.fn(),
}));
vi.mock("../../api", async (importActual) => ({
  ...(await importActual<typeof import("../../api")>()),
  ...api,
}));

vi.mock("plotly.js-dist-min", () => ({ default: {} })); // needs a real canvas

import TablesPage from "../TablesPage.svelte";
import { activeDatasetId, currentPage, runs } from "../../stores";
import { forgetTableSaves } from "../../tableSaves";
import { newTable, tableDefinition, type ExtraAnalysis, type StoredTable } from "../../dataTables";

const oneSample = {
  id: "one_sample_ttest", name: "One-Sample t-Test", category: "", group: "Compare Means", kind: "dataset", params: {},
  spec: {
    roles: [{ name: "dv", label: "Test variable", kind: "variable", numeric: true, required: true }],
    levels: [],
    options: [{ name: "mu", label: "Test value", kind: "number", default: 0 }],
  },
};
const twoGroups = {
  id: "two_groups", name: "Two groups", category: "", group: "Compare Means", kind: "dataset", params: {},
  spec: {
    roles: [
      { name: "dv", label: "Test variable", kind: "variable", numeric: true, required: true },
      { name: "group", label: "Grouping variable", kind: "variable", required: true },
    ],
    levels: [
      { name: "group1", label: "Group 1 level", from: "group" },
      { name: "group2", label: "Group 2 level", from: "group" },
    ],
    options: [],
  },
};
const tests = [
  oneSample,
  twoGroups,
  { ...oneSample, id: "other_test", name: "Other test" },
  { ...oneSample, id: "prep_filter", name: "Filter Cases", kind: "prep" },
];
const extra = (over: Partial<ExtraAnalysis> = {}): ExtraAnalysis => ({
  id: "a_1", test_id: "one_sample_ttest", title: "One-Sample t-Test", params: { dv: "value", mu: 0 }, ...over,
});
const text = (content: string) => ({ title: "T", blocks: [{ type: "info", content }] });
const engineFailure = (content: string) => ({ title: "Error", blocks: [{ type: "error", content }] });

let columns: string[];
let levels: unknown[];
let stored: StoredTable[];

function table(over: Partial<StoredTable> = {}): StoredTable {
  return {
    ...newTable("column", "Mine"), id: "t_1", datasetId: "tt",
    columns: ["A", "B"], rows: [["1", "4"], ["2", "6"]], ...over,
  };
}
function open(...tables: StoredTable[]) {
  stored = tables;
  return render(TablesPage);
}
const record = (t: StoredTable) => ({
  id: t.id, name: t.name, datasetId: t.datasetId, table: tableDefinition(t), updatedAt: "2026-01-01",
});
const card = (name: string) =>
  screen.getByRole("heading", { level: 4, name }).closest("section") as HTMLElement;
const lastPut = () => api.putTypedTable.mock.calls.at(-1)?.[0];
const LONG = { timeout: 3000 };

beforeEach(() => {
  vi.resetAllMocks();
  localStorage.clear();
  forgetTableSaves();
  levels = ["A", "B"];
  api.getLevels.mockImplementation(async () => ({ column: "group", levels }));
  runs.set([]);
  activeDatasetId.set(null);
  currentPage.set("tables");
  columns = ["group", "value"];
  api.getTests.mockResolvedValue(tests);
  api.getDatasets.mockResolvedValue([]);
  api.deleteTypedTable.mockResolvedValue(undefined);
  api.deleteDataset.mockResolvedValue(undefined);
  api.getTypedTables.mockImplementation(async () => stored.map(record));
  api.putTypedTable.mockImplementation(async (r) => ({ ...r, updatedAt: "2026-01-02" }));
  const meta = () => ({
    id: "tt", label: "tt", n: 4,
    variables: columns.map((name) => ({
      name, label: name, type: name === "group" ? "VARCHAR" : "DOUBLE", measure: name === "group" ? "nominal" : "scale",
    })),
  });
  api.getMeta.mockImplementation(async () => meta());
  api.saveTypedTable.mockImplementation(async () => ({
    dataset: meta(),
    analyses: [{ test_id: "suggested", params: {}, title: "Suggested one" }],
  }));
  api.analyze.mockImplementation(async (s) => text(`ran ${s.test_id} ${JSON.stringify(s.params)}`));
});

describe("analyses added to a data table", () => {
  it("adds one from the searchable list, runs it, and saves it with the table", async () => {
    open(table());
    const add = (await screen.findAllByRole("button", { name: "Add analysis" }))[0] as HTMLButtonElement;
    await waitFor(() => expect(add.disabled).toBe(false));
    await fireEvent.click(add);
    const dialog = screen.getByRole("dialog");
    await within(dialog).findByRole("button", { name: "One-Sample t-Test" });
    expect(within(dialog).queryByRole("button", { name: "Filter Cases" })).toBeNull();
    await fireEvent.input(within(dialog).getByRole("searchbox"), { target: { value: "one sample t test" } });
    expect(within(dialog).queryByRole("button", { name: "Other test" })).toBeNull();
    await fireEvent.click(within(dialog).getByRole("button", { name: "One-Sample t-Test" }));
    const submit = (await within(dialog).findByRole("button", { name: "Add to table" })) as HTMLButtonElement;
    await waitFor(() => expect(submit.disabled).toBe(false));
    await fireEvent.click(submit);

    expect(screen.queryByRole("dialog")).toBeNull();
    expect(within(card("One-Sample t-Test")).getByText("Updating…")).toBeTruthy();
    await waitFor(() => expect(within(card("One-Sample t-Test")).getByText(/ran one_sample_ttest/)).toBeTruthy(), LONG);
    expect(within(card("One-Sample t-Test")).queryByText("Updating…")).toBeNull();
    const saved = api.saveTypedTable.mock.calls.at(-1)![0].table.extraAnalyses;
    expect(saved).toEqual([{ id: expect.any(String), test_id: "one_sample_ttest", title: "One-Sample t-Test", params: { dv: "value", mu: 0 } }]);
    expect(api.submitJob).not.toHaveBeenCalled();
    expect(get(runs)).toEqual([]);
    expect(get(currentPage)).toBe("tables");
  });

  it("reruns on an edit and marks the old result until the new one is there", async () => {
    open(table({ extraAnalyses: [extra()] }));
    await waitFor(() => expect(within(card("One-Sample t-Test")).getByText(/ran/)).toBeTruthy(), LONG);
    const before = api.analyze.mock.calls.length;
    await fireEvent.input(document.querySelector('[data-r="0"][data-c="0"]')!, { target: { value: "9" } });
    expect(within(card("One-Sample t-Test")).getByText("Updating…")).toBeTruthy();
    expect(within(card("Suggested one")).getByText("Updating…")).toBeTruthy();
    await waitFor(() => expect(api.analyze.mock.calls.length).toBe(before + 2), LONG);
    await waitFor(() => expect(screen.queryByText("Updating…")).toBeNull());
  });

  it("drops a result that was computed for old data", async () => {
    let finish: (r: unknown) => void = () => {};
    api.analyze.mockImplementation((s) =>
      s.test_id === "one_sample_ttest" ? new Promise((r) => (finish = r)) : Promise.resolve(text("suggested")));
    open(table({ extraAnalyses: [extra()] }));
    await waitFor(() => expect(api.analyze).toHaveBeenCalledTimes(2), LONG);
    const old = finish;
    await fireEvent.input(document.querySelector('[data-r="0"][data-c="0"]')!, { target: { value: "9" } });
    old(text("stale result"));
    await waitFor(() => expect(api.analyze).toHaveBeenCalledTimes(4), LONG);
    expect(screen.queryByText("stale result")).toBeNull();
    finish(text("fresh result"));
    await waitFor(() => expect(screen.getByText("fresh result")).toBeTruthy());
  });

  it("keeps a failing card with the engine's text, Edit and Remove, and runs the others", async () => {
    api.analyze.mockImplementation(async (s) => {
      if (s.params.mu === 1) return engineFailure("Not enough observations.");
      if (s.params.mu === 2) throw new Error("analyze failed (500)");
      return text("fine");
    });
    open(table({
      extraAnalyses: [
        extra({ title: "First", params: { dv: "value", mu: 1 } }),
        extra({ id: "a_2", title: "Second", params: { dv: "value", mu: 2 } }),
        extra({ id: "a_3", title: "Third", params: { dv: "value", mu: 3 } }),
      ],
    }));
    await waitFor(() => expect(within(card("Third")).getByText("fine")).toBeTruthy(), LONG);
    expect(within(card("First")).getByText("Not enough observations.")).toBeTruthy();
    expect(within(card("Second")).getByText("analyze failed (500)")).toBeTruthy();
    for (const name of ["First", "Second", "Third"]) {
      expect(within(card(name)).getByRole("button", { name: `Edit ${name}` })).toBeTruthy();
      expect(within(card(name)).getByRole("button", { name: `Remove ${name}` })).toBeTruthy();
    }
    expect(within(card("First")).queryByRole("button", { name: /report/i })).toBeNull();
    expect(within(card("Third")).getByRole("button", { name: /report/i })).toBeTruthy();
  });

  it("names a column that is gone, does not run, and Edit repairs it", async () => {
    columns = ["Weight", "Age"];
    open(table({ kind: "multiple", columns: ["Variable", "S1"], rows: [["Weight", "70"], ["Age", "30"]], extraAnalyses: [extra({ params: { dv: "Height", mu: 3 } })] }));
    await waitFor(() => expect(within(card("One-Sample t-Test")).getByText(/“Height” \(Test variable\)/)).toBeTruthy(), LONG);
    expect(api.analyze.mock.calls.every(([s]) => s.test_id === "suggested")).toBe(true);
    await fireEvent.click(screen.getByRole("button", { name: "Edit One-Sample t-Test" }));
    const dialog = screen.getByRole("dialog");
    const select = (await within(dialog).findByLabelText(/Test variable/)) as HTMLSelectElement;
    await within(dialog).findByText(/“Height” \(Test variable\)/);
    const save = within(dialog).getByRole("button", { name: "Save changes" }) as HTMLButtonElement;
    expect(save.disabled).toBe(true);
    await fireEvent.change(select, { target: { value: "Weight" } });
    await waitFor(() => expect(save.disabled).toBe(false));
    await fireEvent.click(save);
    await waitFor(() => expect(within(card("One-Sample t-Test")).getByText(/"dv":"Weight"/)).toBeTruthy(), LONG);
    expect(api.saveTypedTable.mock.calls.at(-1)![0].table.extraAnalyses).toEqual([extra({ params: { dv: "Weight", mu: 3 } })]);
  });

  it("never runs a stored step that changes data", async () => {
    open(table({ extraAnalyses: [extra({ test_id: "prep_filter", title: "Filter Cases" })] }));
    await waitFor(() => expect(within(card("Filter Cases")).getByText(/changes data/)).toBeTruthy(), LONG);
    expect(api.analyze.mock.calls.some(([s]) => s.test_id === "prep_filter")).toBe(false);
  });

  it("saves a removal even while the analyses are still running, and Undo brings it back", async () => {
    let finish: (r: unknown) => void = () => {};
    api.analyze.mockImplementation(() => new Promise((r) => (finish = r)));
    open(table({ extraAnalyses: [extra()] }));
    await waitFor(() => expect(api.analyze).toHaveBeenCalledTimes(1), LONG);
    await fireEvent.click(screen.getByRole("button", { name: "Remove One-Sample t-Test" }));
    expect(screen.queryByRole("heading", { name: "One-Sample t-Test" })).toBeNull();
    await new Promise((r) => setTimeout(r, 600)); // the first save attempt finds the run still busy
    api.analyze.mockResolvedValue(text("done"));
    finish(text("done"));
    await waitFor(() => expect(api.putTypedTable).toHaveBeenCalled(), LONG);
    expect(lastPut().table.extraAnalyses).toEqual([]);
    await fireEvent.click(screen.getByRole("button", { name: "Undo" }));
    expect(card("One-Sample t-Test")).toBeTruthy();
  });

  it("undoes and redoes a change of the table's type with its analyses and their settings", async () => {
    const settings = { enabledAnalyses: ["suggested"], analysisParams: { suggested: { mu: 3 } } };
    open(table(settings));
    await waitFor(() => expect(screen.getByRole("heading", { level: 4, name: "Suggested one" })).toBeTruthy(), LONG);
    const confirm = vi.spyOn(window, "confirm").mockReturnValue(true);
    const saved = async () => {
      const calls = api.saveTypedTable.mock.calls.length;
      await waitFor(() => expect(api.saveTypedTable.mock.calls.length).toBeGreaterThan(calls), LONG);
      const { kind, columns: names, table: stored } = api.saveTypedTable.mock.calls.at(-1)![0];
      return { kind, names, enabledAnalyses: stored.enabledAnalyses, analysisParams: stored.analysisParams };
    };
    await fireEvent.click(screen.getByRole("button", { name: /^Survival/ }));
    confirm.mockRestore();
    const survival = await saved();
    expect(survival).toMatchObject({ kind: "survival", enabledAnalyses: null, analysisParams: {} });
    await fireEvent.click(screen.getByRole("button", { name: "Undo" }));
    expect(await saved()).toEqual({ kind: "column", names: ["A", "B"], ...settings });
    await fireEvent.click(screen.getByRole("button", { name: "Redo" }));
    expect(await saved()).toEqual(survival);
  });

  it("saves a removal when the user leaves the page or the table at once", async () => {
    const second = table({ id: "t_2", name: "Second table", datasetId: "tt2" });
    const view = open(table({ extraAnalyses: [extra()], updatedAt: 1 }), second);
    localStorage.setItem("statsdesk.dataTables.lastTable", "t_1");
    await waitFor(() => expect(screen.getByRole("combobox", { name: /table/i })).toBeTruthy());
    const picker = screen.getByRole("combobox", { name: /table/i });
    if ((picker as HTMLSelectElement).value !== "t_1") await fireEvent.change(picker, { target: { value: "t_1" } });
    await waitFor(() => expect(within(card("One-Sample t-Test")).getByText(/ran/)).toBeTruthy(), LONG);
    await fireEvent.click(screen.getByRole("button", { name: "Remove One-Sample t-Test" }));
    await fireEvent.change(picker, { target: { value: "t_2" } });
    await waitFor(() => expect(lastPut()?.id).toBe("t_1"));
    expect(lastPut().table.extraAnalyses).toEqual([]);
    // the other table has no undo step from this one
    expect((screen.getByRole("button", { name: "Undo" }) as HTMLButtonElement).disabled).toBe(true);
    view.unmount();
  });

  it("cannot add to a table without data, and says why", async () => {
    open(table({ datasetId: null, rows: [["", ""]] }));
    await waitFor(() => expect(api.getTypedTables).toHaveBeenCalled());
    const add = (await screen.findAllByRole("button", { name: "Add analysis" }))[0] as HTMLButtonElement;
    expect(add.disabled).toBe(true);
    expect(add.title).toMatch(/enter/i);
  });

  it("Open in Analyze still goes to the Analyze page with the table's dataset", async () => {
    open(table());
    const button = (await screen.findAllByRole("button", { name: "Open in Analyze" }))[0] as HTMLButtonElement;
    await waitFor(() => expect(button.disabled).toBe(false));
    await fireEvent.click(button);
    expect(get(activeDatasetId)).toBe("tt");
    expect(get(currentPage)).toBe("analyze");
  });
});

describe("a saved group that is gone from the table", () => {
  const params = { dv: "value", group: "group", group1: "Drug", group2: "Control" };
  const added = extra({ test_id: "two_groups", title: "Two groups", params });
  const runsOf = (id: string) => api.analyze.mock.calls.filter(([s]) => s.test_id === id);

  it.each([
    ["renamed", ["Control", "Treated"]],
    ["removed", ["Control"]],
  ])("is named when it was %s, and nothing runs", async (_, now) => {
    levels = now;
    open(table({ extraAnalyses: [added] }));
    await waitFor(() => expect(within(card("Two groups")).getByText(/“Drug” \(Group 1 level\)/)).toBeTruthy(), LONG);
    expect(runsOf("two_groups")).toEqual([]);
    expect(within(card("Two groups")).getByRole("button", { name: "Edit Two groups" })).toBeTruthy();
  });

  it.each([
    ["unchanged", ["Control", "Drug"], params],
    ["numeric-looking", ["1", "2.0"], { ...params, group1: "2.0", group2: "1" }],
  ])("is not reported when it is %s", async (_, now, saved) => {
    levels = now;
    open(table({ extraAnalyses: [{ ...added, params: saved }] }));
    await waitFor(() => expect(within(card("Two groups")).getByText(/ran two_groups/)).toBeTruthy(), LONG);
    expect(runsOf("two_groups")[0][0].params).toEqual(saved);
  });

  it("is looked up again on every run, after the save", async () => {
    levels = ["Control", "Drug"];
    open(table({ extraAnalyses: [added] }));
    await waitFor(() => expect(within(card("Two groups")).getByText(/ran/)).toBeTruthy(), LONG);
    api.saveTypedTable.mockImplementationOnce(async () => {
      levels = ["Control", "Treated"];
      return { dataset: await api.getMeta(), analyses: [] };
    });
    await fireEvent.input(screen.getByLabelText("Column 2 title"), { target: { value: "Treated" } });
    await waitFor(() => expect(within(card("Two groups")).getByText(/“Drug” \(Group 1 level\)/)).toBeTruthy(), LONG);
    expect(runsOf("two_groups")).toHaveLength(1);
  });

  it("also stops a suggested analysis that was configured, until another group is chosen", async () => {
    levels = ["Control", "Treated"];
    api.saveTypedTable.mockImplementation(async () => ({
      dataset: await api.getMeta(),
      analyses: [{ test_id: "two_groups", params: { dv: "value", group: "group" }, title: "Unpaired t test" }],
    }));
    open(table({ analysisParams: { two_groups: params } }));
    await waitFor(() => expect(within(card("Unpaired t test")).getByText(/“Drug” \(Group 1 level\)/)).toBeTruthy(), LONG);
    expect(runsOf("two_groups")).toEqual([]);
    await fireEvent.click(screen.getByRole("button", { name: "Configure Unpaired t test" }));
    const choice = (await screen.findByLabelText(/Group 1 level/)) as HTMLSelectElement;
    await within(choice).findByRole("option", { name: "Treated" });
    expect(within(choice).getByRole("option", { name: "Drug (no longer in the table)" })).toBeTruthy();
    await fireEvent.change(choice, {
      target: { value: (within(choice).getByRole("option", { name: "Treated" }) as HTMLOptionElement).value },
    });
    await fireEvent.click(screen.getByRole("button", { name: "Save and rerun" }));
    await waitFor(() => expect(runsOf("two_groups")).toHaveLength(1), LONG);
    expect(runsOf("two_groups")[0][0].params).toEqual({ ...params, group1: "Treated" });
  });

  it("leaves a suggested analysis that was never configured as it was", async () => {
    api.saveTypedTable.mockImplementation(async () => ({
      dataset: await api.getMeta(),
      analyses: [{ test_id: "two_groups", params: { dv: "value", group: "group" }, title: "Unpaired t test" }],
    }));
    open(table());
    await waitFor(() => expect(within(card("Unpaired t test")).getByText(/ran two_groups/)).toBeTruthy(), LONG);
    expect(api.getLevels).not.toHaveBeenCalled();
  });
});

describe("saving a table while another one takes over", () => {
  const first = () => table({ extraAnalyses: [extra()] });
  const second = () => table({ id: "t_2", name: "Second table", datasetId: "tt2" });
  const picker = () => screen.getByRole("combobox", { name: "Saved data table" });
  const goTo = (id: string) => fireEvent.change(picker(), { target: { value: id } });
  const remove = () => fireEvent.click(screen.getByRole("button", { name: "Remove One-Sample t-Test" }));
  const puts = (id: string) => api.putTypedTable.mock.calls.filter(([r]) => r.id === id);
  async function start() {
    localStorage.setItem("statsdesk.dataTables.lastTable", "t_1");
    const view = open(first(), second());
    await waitFor(() => expect((picker() as HTMLSelectElement).value).toBe("t_1"));
    return view;
  }
  const ready = () => waitFor(() => expect(within(card("One-Sample t-Test")).getByText(/ran/)).toBeTruthy(), LONG);

  it("sends the last state after a save that is still on its way", async () => {
    const save = api.saveTypedTable.getMockImplementation()!;
    let arrive: () => void = () => {};
    api.saveTypedTable.mockImplementationOnce(async (b) => {
      await new Promise<void>((r) => (arrive = r));
      return save(b);
    });
    await start();
    await waitFor(() => expect(api.saveTypedTable).toHaveBeenCalledOnce());
    await remove();
    await goTo("t_2");
    await new Promise((r) => setTimeout(r, 50));
    expect(puts("t_1")).toEqual([]); // it would be overwritten by the older save
    arrive();
    await waitFor(() => expect(puts("t_1")).toHaveLength(1));
    expect(puts("t_1")[0][0].table.extraAnalyses).toEqual([]);
  });

  it("tries a failed save again, and no other table's save hides the warning", async () => {
    await start();
    await ready();
    api.putTypedTable.mockImplementation(async (r) => {
      if (r.id === "t_1") throw new Error("disk full");
      return r;
    });
    await remove();
    await goTo("t_2");
    const warning = await screen.findByText(/“Mine”.*disk full/);
    await fireEvent.input(screen.getByPlaceholderText("my_table"), { target: { value: "Renamed" } });
    await waitFor(() => expect(puts("t_2").length).toBeGreaterThan(0), LONG);
    expect(warning.isConnected).toBe(true);
    api.putTypedTable.mockImplementation(async (r) => r);
    const before = puts("t_1").length;
    await waitFor(() => expect(puts("t_1").length).toBeGreaterThan(before), { timeout: 8000 });
    expect(puts("t_1").at(-1)![0].table.extraAnalyses).toEqual([]);
    await waitFor(() => expect(screen.queryByText(/disk full/)).toBeNull());
  }, 15000);

  it("a definition save that fails after the switch is repeated for its own table only", async () => {
    await start();
    await ready();
    let fail: (e: Error) => void = () => {};
    api.putTypedTable.mockImplementationOnce(() => new Promise((_, reject) => (fail = reject)));
    await remove();
    await waitFor(() => expect(puts("t_1")).toHaveLength(1), LONG);
    await goTo("t_2");
    fail(new Error("engine busy"));
    await waitFor(() => expect(puts("t_1")).toHaveLength(2), { timeout: 5000 });
    expect(puts("t_1")[1][0].table.extraAnalyses).toEqual([]);
    expect(puts("t_2")).toEqual([]);
  }, 10000);

  it("still saves the table when the engine refuses its cells", async () => {
    await start();
    await ready();
    api.saveTypedTable.mockRejectedValue(new Error("'x' is not a number"));
    await fireEvent.input(document.querySelector('[data-r="0"][data-c="0"]')!, { target: { value: "x" } });
    await waitFor(() => expect(screen.getByText("'x' is not a number")).toBeTruthy(), LONG);
    await waitFor(() => expect(puts("t_1").length).toBeGreaterThan(0), LONG);
    expect(lastPut().table.rows[0][0]).toBe("x");
    expect(lastPut().table.extraAnalyses).toHaveLength(1);
    expect(within(card("One-Sample t-Test")).getByText("Out of date")).toBeTruthy();
  });

  it("opens with the unsaved state when the user comes back to the page", async () => {
    const view = await start();
    await ready();
    api.putTypedTable.mockRejectedValue(new Error("disk full"));
    await remove();
    view.unmount();
    await waitFor(() => expect(puts("t_1")).toHaveLength(1));
    render(TablesPage); // the engine still has the old definition
    await waitFor(() => expect((picker() as HTMLSelectElement).value).toBe("t_1"));
    expect(screen.queryByRole("heading", { name: "One-Sample t-Test" })).toBeNull();
  });

  it("makes one dataset when the first two saves overlap", async () => {
    const save = api.saveTypedTable.getMockImplementation()!;
    let arrive: () => void = () => {};
    api.saveTypedTable.mockImplementationOnce(async (b) => {
      await new Promise<void>((r) => (arrive = r));
      return save(b);
    });
    open(table({ datasetId: null }));
    await waitFor(() => expect(api.saveTypedTable).toHaveBeenCalledOnce());
    await fireEvent.input(document.querySelector('[data-r="0"][data-c="0"]')!, { target: { value: "9" } });
    await new Promise((r) => setTimeout(r, 800));
    arrive();
    await waitFor(() => expect(api.saveTypedTable).toHaveBeenCalledTimes(2), LONG);
    expect(api.saveTypedTable.mock.calls[1][0].dataset_id).toBe("tt");
  });

  it("loads with what was typed when a save never returns, and says so", async () => {
    const view = await start();
    await ready();
    api.putTypedTable.mockImplementation(() => new Promise(() => {}));
    await remove();
    view.unmount();
    await waitFor(() => expect(puts("t_1")).toHaveLength(1));
    render(TablesPage);
    expect(screen.getByText(/Loading your tables/)).toBeTruthy();
    expect(screen.queryByRole("combobox", { name: "Saved data table" })).toBeNull(); // nothing to type into yet
    await waitFor(() => expect((picker() as HTMLSelectElement).value).toBe("t_1"), { timeout: 6000 });
    expect(screen.queryByRole("heading", { name: "One-Sample t-Test" })).toBeNull();
    expect(screen.getByText(/“Mine”.*not in the project store yet/)).toBeTruthy();
  }, 12000);

  it("offers to try again instead of a starter table when the tables cannot be read", async () => {
    stored = [first()];
    api.getTypedTables.mockRejectedValueOnce(new Error("engine down"));
    render(TablesPage);
    expect(await screen.findByText(/engine down/)).toBeTruthy();
    expect(screen.queryByRole("combobox", { name: "Saved data table" })).toBeNull();
    expect(api.putTypedTable).not.toHaveBeenCalled();
    await fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    await waitFor(() => expect((picker() as HTMLSelectElement).value).toBe("t_1"));
  });
});

describe("deleting a table", () => {
  const picker = () => screen.getByRole("combobox", { name: "Saved data table" }) as HTMLSelectElement;
  const names = () => [...picker().options].map((o) => o.textContent);
  const remove = async () => {
    localStorage.setItem("statsdesk.dataTables.lastTable", "t_1");
    open(table(), table({ id: "t_2", name: "Second table", datasetId: "tt2" }));
    await waitFor(() => expect(picker().value).toBe("t_1"));
    await fireEvent.click(screen.getByRole("button", { name: /^Delete/ }));
    await fireEvent.click(screen.getByRole("button", { name: /delete/i }));
  };

  it("puts the table away at once, so an edit cannot bring it back", async () => {
    let finish: () => void = () => {};
    api.deleteTypedTable.mockImplementation(() => new Promise<void>((r) => (finish = r)));
    await remove();
    await waitFor(() => expect(api.deleteTypedTable).toHaveBeenCalledOnce());
    expect(names()).toEqual(["Second table"]);
    const before = api.putTypedTable.mock.calls.length + api.saveTypedTable.mock.calls.length;
    await fireEvent.input(document.querySelector('[data-r="0"][data-c="0"]')!, { target: { value: "9" } });
    finish();
    await waitFor(() => expect(api.deleteDataset).toHaveBeenCalledWith("tt"));
    await new Promise((r) => setTimeout(r, 800));
    const later = [...api.putTypedTable.mock.calls.map(([r]) => r.id), ...api.saveTypedTable.mock.calls.map(([r]) => r.table_id)];
    expect(later.length).toBeGreaterThan(before);
    expect(later.slice(-1)).toEqual(["t_2"]);
    expect(names()).toEqual(["Second table"]);
  });

  it("keeps the table, its dataset and its edits, and says so, when the delete fails", async () => {
    api.deleteTypedTable.mockRejectedValue(new Error("locked"));
    await remove();
    expect(await screen.findByText(/“Mine” could not be deleted.*locked/)).toBeTruthy();
    expect(names()).toContain("Mine");
    expect(api.putTypedTable.mock.calls.some(([r]) => r.id === "t_1")).toBe(true); // its last state is saved again
    expect(api.deleteDataset).not.toHaveBeenCalled();
  });
});
