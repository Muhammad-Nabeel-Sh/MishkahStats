// @vitest-environment jsdom
// The banner that offers to delete datasets left by the old Data Tables page.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/svelte";

const api = vi.hoisted(() => ({
  getTests: vi.fn(),
  getDatasets: vi.fn(),
  getMeta: vi.fn(),
  getSyntax: vi.fn(),
  getTypedTables: vi.fn(),
  putTypedTable: vi.fn(),
  saveTypedTable: vi.fn(),
  deleteDataset: vi.fn(),
  analyze: vi.fn(),
}));
vi.mock("../../api", async (importActual) => ({
  ...(await importActual<typeof import("../../api")>()),
  ...api,
}));
vi.mock("plotly.js-dist-min", () => ({ default: {} })); // needs a real canvas

import TablesPage from "../TablesPage.svelte";

const linkedTo = (datasetId: string) => ({
  id: "t_1", name: "Mine", datasetId, updatedAt: "2026-01-01",
  table: { name: "Mine", kind: "column", columns: ["A"], rows: [[""]] },
});
const deleted = () => api.deleteDataset.mock.calls.map(([id]) => id);
let confirm: ReturnType<typeof vi.spyOn>;

beforeEach(() => {
  vi.resetAllMocks();
  localStorage.clear();
  api.getDatasets.mockResolvedValue([
    { id: "my_table", label: "my_table", n: 8, source: "imported" },
    { id: "my_table_2", label: "my_table_2", n: 12, source: "imported" },
  ]);
  api.getTypedTables.mockResolvedValue([linkedTo("live")]);
  api.getMeta.mockImplementation(async (id: string) => ({
    id, label: id, n: 8, variables: [{ name: "group" }, { name: "value" }],
  }));
  api.getSyntax.mockImplementation(async (id: string) => [{ op: "script", syntax: `* Script output: ${id}`, ts: "" }]);
  api.putTypedTable.mockImplementation(async (r) => r);
  api.deleteDataset.mockResolvedValue({ deleted: "" });
  confirm = vi.spyOn(window, "confirm").mockReturnValue(true);
});
afterEach(() => confirm.mockRestore());

const deleteButton = () => screen.findByRole("button", { name: "Delete old datasets" });

describe("deleting old generated datasets", () => {
  it("names each dataset with its row count, then deletes them", async () => {
    render(TablesPage);
    await fireEvent.click(await deleteButton());
    await waitFor(() => expect(deleted()).toEqual(["my_table", "my_table_2"]));
    const question = String(confirm.mock.calls[0][0]);
    expect(question).toMatch(/my_table \(8 rows\)/);
    expect(question).toMatch(/my_table_2 \(12 rows\)/);
    expect(await screen.findByText(/Deleted 2 old datasets/)).toBeTruthy();
  });

  it("keeps one that a table came to use after the page loaded", async () => {
    render(TablesPage);
    const button = await deleteButton();
    api.getTypedTables.mockResolvedValue([linkedTo("my_table")]);
    await fireEvent.click(button);
    await waitFor(() => expect(deleted()).toEqual(["my_table_2"]));
    expect(String(confirm.mock.calls[0][0])).not.toMatch(/my_table \(/);
  });

  it("keeps one that a table came to use while the question was open", async () => {
    render(TablesPage);
    const button = await deleteButton();
    confirm.mockImplementation(() => {
      api.getTypedTables.mockResolvedValue([linkedTo("my_table_2")]);
      return true;
    });
    await fireEvent.click(button);
    await waitFor(() => expect(deleted()).toEqual(["my_table"]));
    expect(await screen.findByText(/Deleted 1 old dataset/)).toBeTruthy();
  });

  it("deletes nothing when the saved tables cannot be read", async () => {
    render(TablesPage);
    const button = await deleteButton();
    api.getTypedTables.mockRejectedValue(new Error("engine down"));
    await fireEvent.click(button);
    expect(await screen.findByText(/Nothing was deleted.*engine down/)).toBeTruthy();
    expect(confirm).not.toHaveBeenCalled();
    expect(deleted()).toEqual([]);
  });

  it("says which ones could not be deleted and keeps them listed", async () => {
    api.deleteDataset.mockImplementation(async (id: string) => {
      if (id === "my_table") throw new Error("locked");
      return { deleted: id };
    });
    render(TablesPage);
    await fireEvent.click(await deleteButton());
    expect(await screen.findByText(/my_table: locked/)).toBeTruthy();
    expect(screen.getByRole("option", { name: /my_table \(my_table, 8 rows\)/ })).toBeTruthy();
  });
});
