// @vitest-environment jsdom
// Opening and saving a project while data tables still have saves on their way.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/svelte";

const api = vi.hoisted(() => ({
  putTypedTable: vi.fn(),
  importProject: vi.fn(),
  exportProject: vi.fn(),
  getProjectContents: vi.fn(),
  setAutosave: vi.fn(),
  getProjectNotes: vi.fn(),
  getAutosave: vi.fn(),
  getTests: vi.fn(),
}));
const saveBlob = vi.hoisted(() => vi.fn());
vi.mock("../../api", async (importActual) => ({
  ...(await importActual<typeof import("../../api")>()),
  ...api,
}));
vi.mock("../../download", async (importActual) => ({
  ...(await importActual<typeof import("../../download")>()),
  saveBlob,
}));
vi.mock("plotly.js-dist-min", () => ({ default: {} })); // needs a real canvas

import OutputPage from "../OutputPage.svelte";
import { newTable, type StoredTable } from "../../dataTables";
import { forgetTableSaves, saveTableDefinition } from "../../tableSaves";
import { runs } from "../../stores";
import type { RunEntry } from "../../types";

const version = (name: string): StoredTable => ({ ...newTable("column", name), id: "t_1" });
const sent = () => api.putTypedTable.mock.calls.map(([r]) => r.name);
const pause = (ms: number) => new Promise((r) => setTimeout(r, ms));
const imported = { datasets: {}, missing_builtin: [], entries: [], manifest: {}, notes: "", reports: [] };
function deferred<T>() {
  let resolve!: (v: T) => void;
  let reject!: (e: Error) => void;
  const promise = new Promise<T>((a, b) => ([resolve, reject] = [a, b]));
  return { promise, resolve, reject };
}
const openFile = () =>
  fireEvent.change(document.querySelector('input[type="file"]')!, {
    target: { files: [new File(["x"], "study.mishkah")] },
  });
let confirm: ReturnType<typeof vi.spyOn>;

beforeEach(() => {
  vi.resetAllMocks();
  forgetTableSaves();
  localStorage.clear();
  runs.set([]);
  api.getProjectNotes.mockResolvedValue("");
  api.getAutosave.mockResolvedValue(null);
  api.getTests.mockResolvedValue([]);
  api.putTypedTable.mockImplementation(async (r) => r);
  api.importProject.mockResolvedValue(imported);
  api.getProjectContents.mockResolvedValue({ empty: true, used: [], unused: [] });
  api.exportProject.mockResolvedValue({ blob: new Blob(["x"]), filename: "study.mishkah" });
  saveBlob.mockResolvedValue(true);
  confirm = vi.spyOn(window, "confirm").mockReturnValue(true);
});
afterEach(() => {
  confirm.mockRestore();
  forgetTableSaves();
});

describe("opening a project", () => {
  it("never sends a retry of the old workspace during or after the import", async () => {
    render(OutputPage);
    api.putTypedTable.mockRejectedValueOnce(new Error("busy"));
    await saveTableDefinition(version("old"));
    const opening = deferred<typeof imported>();
    api.importProject.mockReturnValue(opening.promise);
    await openFile();
    await waitFor(() => expect(api.importProject).toHaveBeenCalledOnce());
    await pause(2300); // the retry is due after 2 s
    expect(sent()).toEqual(["old"]);
    opening.resolve(imported);
    await screen.findByText(/Opened study.mishkah/);
    await pause(300);
    expect(sent()).toEqual(["old"]);
  }, 10000);

  it("lets the save in flight finish first and drops the one queued behind it", async () => {
    render(OutputPage);
    const slow = deferred<unknown>();
    api.putTypedTable.mockReturnValueOnce(slow.promise);
    void saveTableDefinition(version("first"));
    void saveTableDefinition(version("second"));
    await waitFor(() => expect(sent()).toEqual(["first"]));
    await openFile();
    await pause(50);
    expect(api.importProject).not.toHaveBeenCalled();
    slow.resolve({ id: "t_1", name: "first" });
    await screen.findByText(/Opened study.mishkah/);
    await pause(50);
    expect(sent()).toEqual(["first"]);
  });

  it("saves a table of the new project afterwards, also under the same id", async () => {
    render(OutputPage);
    await openFile();
    await screen.findByText(/Opened study.mishkah/);
    await saveTableDefinition(version("new"));
    expect(sent()).toEqual(["new"]);
  });

  it("still saves the old workspace's edits when the import fails", async () => {
    render(OutputPage);
    const slow = deferred<unknown>();
    api.putTypedTable.mockReturnValueOnce(slow.promise);
    void saveTableDefinition(version("first"));
    void saveTableDefinition(version("second"));
    await waitFor(() => expect(sent()).toEqual(["first"]));
    const opening = deferred<typeof imported>();
    api.importProject.mockReturnValue(opening.promise);
    await openFile();
    slow.resolve({ id: "t_1", name: "first" });
    await waitFor(() => expect(api.importProject).toHaveBeenCalledOnce());
    expect(sent()).toEqual(["first"]);
    opening.reject(new Error("Not a Mishkah Stats project file"));
    await screen.findByText(/Not a Mishkah Stats project file/);
    await waitFor(() => expect(sent()).toEqual(["first", "second"]));
  });
});

describe("what opening a project reports", () => {
  it("shows the engine's warnings about the opened datasets", async () => {
    api.importProject.mockResolvedValue({ ...imported, warnings: ["d_imputed is multiply imputed, but..."] });
    render(OutputPage);
    await openFile();
    expect(await screen.findByText(/d_imputed is multiply imputed/)).toBeTruthy();
  });
});

describe("saving a project", () => {
  beforeEach(() => {
    runs.set([
      { id: "r", ts: 1, title: "T", datasetId: "d", testId: "x", params: {}, result: { title: "T", blocks: [] } },
    ] as unknown as RunEntry[]);
  });
  const save = () => fireEvent.click(screen.getByRole("button", { name: "Save project…" }));

  it("waits for a table save on its way", async () => {
    render(OutputPage);
    const slow = deferred<unknown>();
    api.putTypedTable.mockReturnValueOnce(slow.promise);
    void saveTableDefinition(version("first"));
    await save();
    await pause(50);
    expect(api.exportProject).not.toHaveBeenCalled();
    slow.resolve({ id: "t_1", name: "first" });
    await screen.findByText("Saved study.mishkah.");
    expect(confirm).not.toHaveBeenCalled();
  });

  const unused = [{ id: "d_sample", label: "d_sample", n: 10 }, { id: "ds2", label: "Salaries", n: 1 }];

  it("asks about datasets that nothing uses, and includes only the ticked ones", async () => {
    api.getProjectContents.mockResolvedValue({ empty: false, used: ["d"], unused });
    render(OutputPage);
    await save();
    const dialog = await screen.findByRole("dialog");
    expect(dialog.textContent).toContain("d_sample");
    expect(dialog.textContent).toContain("Salaries (ds2)");
    expect(api.exportProject).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Save without them" })).toBeTruthy();
    await fireEvent.click(screen.getByRole("checkbox", { name: /d_sample/ }));
    await fireEvent.click(screen.getByRole("button", { name: "Save with 1 dataset" }));
    await screen.findByText("Saved study.mishkah. Not included: Salaries.");
    expect(api.exportProject).toHaveBeenCalledExactlyOnceWith(["d_sample"]);
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("saves without them, or not at all", async () => {
    api.getProjectContents.mockResolvedValue({ empty: false, used: ["d"], unused });
    render(OutputPage);
    await save();
    await fireEvent.click(await screen.findByRole("button", { name: "Cancel" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(api.exportProject).not.toHaveBeenCalled();
    await save();
    await fireEvent.click(await screen.findByRole("button", { name: "Save without them" }));
    await screen.findByText("Saved study.mishkah. Not included: d_sample, Salaries.");
    expect(api.exportProject).toHaveBeenCalledExactlyOnceWith([]);
  });

  it("can save whenever there is something to save, also without results", async () => {
    runs.set([]);
    const button = () => screen.getByRole("button", { name: "Save project…" }) as HTMLButtonElement;
    const { unmount } = render(OutputPage);
    await pause(20);
    expect(button().disabled).toBe(true);
    unmount();
    api.getProjectContents.mockResolvedValue({ empty: false, used: [], unused });
    render(OutputPage);
    await waitFor(() => expect(button().disabled).toBe(false));
  });

  it("autosave does not ask, and says what it leaves out", async () => {
    api.getProjectContents.mockResolvedValue({ empty: false, used: ["d"], unused });
    api.setAutosave.mockResolvedValue("C:/a.mishkah");
    render(OutputPage);
    await fireEvent.input(screen.getByLabelText("Autosave file"), { target: { value: "C:/a.mishkah" } });
    await fireEvent.click(screen.getByRole("button", { name: "Autosave here" }));
    await screen.findByText(/Autosaving to C:\/a.mishkah. Not in that file, because nothing uses them: d_sample, Salaries/);
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("tries a failed save again at once", async () => {
    render(OutputPage);
    api.putTypedTable.mockRejectedValueOnce(new Error("busy"));
    await saveTableDefinition(version("edit"));
    await save();
    await screen.findByText("Saved study.mishkah.", {}, { timeout: 1000 });
    expect(sent()).toEqual(["edit", "edit"]);
  });

  it("writes no project without an edit unless the user agrees, and says so", async () => {
    render(OutputPage);
    api.putTypedTable.mockRejectedValue(new Error("busy"));
    await saveTableDefinition(version("Doses"));
    confirm.mockReturnValue(false);
    await save();
    await waitFor(() => expect(confirm).toHaveBeenCalledOnce());
    expect(String(confirm.mock.calls[0][0])).toMatch(/“Doses”/);
    await screen.findByText(/not saved/i);
    expect(api.exportProject).not.toHaveBeenCalled();
    confirm.mockReturnValue(true);
    await save();
    await screen.findByText(/Saved study.mishkah without the last changes to “Doses”/);
  });
});
