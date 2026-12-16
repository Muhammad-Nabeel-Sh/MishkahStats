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
import { newTable, tableDefinition, type ExtraAnalysis, type StoredTable } from "../../dataTables";

const oneSample = {
  id: "one_sample_ttest", name: "One-Sample t-Test", category: "", group: "Compare Means", kind: "dataset", params: {},
  spec: {
    roles: [{ name: "dv", label: "Test variable", kind: "variable", numeric: true, required: true }],
    levels: [],
    options: [{ name: "mu", label: "Test value", kind: "number", default: 0 }],
  },
};
const tests = [
  oneSample,
  { ...oneSample, id: "other_test", name: "Other test" },
  { ...oneSample, id: "prep_filter", name: "Filter Cases", kind: "prep" },
];
const extra = (over: Partial<ExtraAnalysis> = {}): ExtraAnalysis => ({
  id: "a_1", test_id: "one_sample_ttest", title: "One-Sample t-Test", params: { dv: "value", mu: 0 }, ...over,
});
const text = (content: string) => ({ title: "T", blocks: [{ type: "info", content }] });
const engineFailure = (content: string) => ({ title: "Error", blocks: [{ type: "error", content }] });

let columns: string[];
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
const lastPut = () => api.putTypedTable.mock.calls.at(-1)![0];
const LONG = { timeout: 3000 };

beforeEach(() => {
  vi.resetAllMocks();
  localStorage.clear();
  runs.set([]);
  activeDatasetId.set(null);
  currentPage.set("tables");
  columns = ["group", "value"];
  api.getTests.mockResolvedValue(tests);
  api.getDatasets.mockResolvedValue([]);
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
    const add = screen.getAllByRole("button", { name: "Add analysis" })[0] as HTMLButtonElement;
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
    expect(lastPut().id).toBe("t_1");
    expect(lastPut().table.extraAnalyses).toEqual([]);
    // the other table has no undo step from this one
    expect((screen.getByRole("button", { name: "Undo" }) as HTMLButtonElement).disabled).toBe(true);
    view.unmount();
  });

  it("cannot add to a table without data, and says why", async () => {
    open(table({ datasetId: null, rows: [["", ""]] }));
    await waitFor(() => expect(api.getTypedTables).toHaveBeenCalled());
    const add = screen.getAllByRole("button", { name: "Add analysis" })[0] as HTMLButtonElement;
    expect(add.disabled).toBe(true);
    expect(add.title).toMatch(/enter/i);
  });

  it("Open in Analyze still goes to the Analyze page with the table's dataset", async () => {
    open(table());
    const button = screen.getAllByRole("button", { name: "Open in Analyze" })[0] as HTMLButtonElement;
    await waitFor(() => expect(button.disabled).toBe(false));
    await fireEvent.click(button);
    expect(get(activeDatasetId)).toBe("tt");
    expect(get(currentPage)).toBe("analyze");
  });
});
