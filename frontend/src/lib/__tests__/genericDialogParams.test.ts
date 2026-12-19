// @vitest-environment jsdom
// The dialog inside a data table's panel: it hands its params over and does nothing else.
import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/svelte";
import { get } from "svelte/store";
import type { TestInfo } from "../types";

const api = vi.hoisted(() => ({
  getMeta: vi.fn(),
  getLevels: vi.fn(),
  submitJob: vi.fn(),
  getJob: vi.fn(),
  previewPrep: vi.fn(),
  summaryCompute: vi.fn(),
}));
vi.mock("../api", async (importActual) => ({
  ...(await importActual<typeof import("../api")>()),
  ...api,
}));

import GenericDialog from "../components/dialogs/GenericDialog.svelte";
import { currentPage, datasetPickerOpen, pendingParams, runs } from "../stores";

const test = {
  id: "demo_test",
  name: "Demo test",
  category: "",
  group: "",
  kind: "r",
  params: {},
  spec: {
    roles: [
      { name: "dv", label: "Test variable", kind: "variable", numeric: true, required: true },
      { name: "group", label: "Grouping variable", kind: "variable", required: true },
    ],
    levels: [{ name: "level1", label: "Group 1", from: "group" }],
    options: [
      { name: "alpha", label: "Alpha", kind: "number", default: 0.05 },
      { name: "note", label: "Note", kind: "text" },
      { name: "save_fitted", label: "Save fitted values", kind: "checkbox", default: false },
    ],
  },
} as unknown as TestInfo;

const meta = {
  id: "tt",
  label: "tt",
  n: 4,
  variables: [
    { name: "value", label: "value", type: "DOUBLE", measure: "scale" },
    { name: "other", label: "other", type: "DOUBLE", measure: "scale" },
    { name: "group", label: "group", type: "VARCHAR", measure: "nominal" },
  ],
};

const select = (label: RegExp) => screen.getByLabelText(label) as HTMLSelectElement;

beforeEach(() => {
  vi.clearAllMocks();
  api.getMeta.mockResolvedValue(meta);
  api.getLevels.mockResolvedValue({ levels: ["A", "B"] });
  api.submitJob.mockRejectedValue(new Error("must not run"));
  runs.set([]);
  currentPage.set("tables");
  pendingParams.set(null);
});

describe("GenericDialog with onParams", () => {
  it("hands over the cleaned params and does not run, log or navigate", async () => {
    const onParams = vi.fn();
    render(GenericDialog, { test, datasetId: "tt", onParams });
    const add = screen.getByRole("button", { name: "Add to table" }) as HTMLButtonElement;
    expect(add.disabled).toBe(true); // the columns are still being read
    await waitFor(() => expect(add.disabled).toBe(false));
    await fireEvent.click(add);
    expect(onParams).toHaveBeenCalledExactlyOnceWith({ dv: "value", group: "group", level1: "A", alpha: 0.05 });
    expect(() => structuredClone(onParams.mock.calls[0][0])).not.toThrow();
    expect(api.submitJob).not.toHaveBeenCalled();
    expect(get(runs)).toEqual([]);
    expect(get(currentPage)).toBe("tables");
  });

  it("offers neither another dataset nor saving to the dataset", async () => {
    render(GenericDialog, { test, datasetId: "tt", onParams: vi.fn() });
    await waitFor(() => expect(select(/Test variable/).value).toBe("value"));
    expect(screen.queryByRole("button", { name: "Choose dataset" })).toBeNull();
    expect(screen.queryByLabelText(/Save fitted values/)).toBeNull();
    expect(screen.queryByRole("button", { name: "Run analysis" })).toBeNull();
    expect(get(datasetPickerOpen)).toBe(false);
  });

  it("leaves variables handed over for the Analyze page alone", async () => {
    pendingParams.set({ testId: "demo_test", params: { dv: "other" } });
    render(GenericDialog, { test, datasetId: "tt", onParams: vi.fn() });
    await waitFor(() => expect(select(/Test variable/).value).toBe("value"));
    expect(get(pendingParams)).not.toBeNull();
  });

  it("opens with saved params, the chosen level included", async () => {
    const onParams = vi.fn();
    const saved = { dv: "other", group: "group", level1: "B", alpha: 0.01 };
    render(GenericDialog, { test, datasetId: "tt", onParams, initialParams: saved });
    const save = screen.getByRole("button", { name: "Save changes" }) as HTMLButtonElement;
    await waitFor(() => expect(save.disabled).toBe(false));
    expect(select(/Test variable/).value).toBe("other");
    expect(select(/Group 1/).value).toBe("B");
    await fireEvent.click(save);
    expect(onParams).toHaveBeenCalledWith(saved);
  });

  it("names a saved column that is gone, and does not submit it", async () => {
    const onParams = vi.fn();
    const saved = { dv: "Height", group: "group", level1: "Z" };
    render(GenericDialog, { test, datasetId: "tt", onParams, initialParams: saved });
    await waitFor(() => expect(screen.getByText(/“Height” \(Test variable\)/)).toBeTruthy());
    expect(screen.getByText(/“Z” \(Group 1\)/)).toBeTruthy();
    const save = screen.getByRole("button", { name: "Save changes" }) as HTMLButtonElement;
    expect(save.disabled).toBe(true);
    await fireEvent.change(select(/Test variable/), { target: { value: "other" } });
    // the engine would pick a group by itself, so an empty one must be chosen first
    expect(await screen.findByText(/Choose “Group 1”/)).toBeTruthy();
    expect(save.disabled).toBe(true);
    await fireEvent.change(select(/Group 1/), { target: { value: "B" } });
    await waitFor(() => expect(save.disabled).toBe(false));
    await fireEvent.click(save);
    expect(onParams.mock.calls[0][0]).toMatchObject({ dv: "other", level1: "B" });
  });
});

describe("a group that was never chosen", () => {
  it("stays the engine's choice and does not block saving", async () => {
    const onParams = vi.fn();
    render(GenericDialog, { test, datasetId: "tt", onParams, initialParams: { dv: "value", group: "group" } });
    const save = screen.getByRole("button", { name: "Save changes" }) as HTMLButtonElement;
    await waitFor(() => expect(save.disabled).toBe(false));
    await fireEvent.click(save);
    expect(onParams.mock.calls[0][0].level1).toBeUndefined();
  });
});

describe("GenericDialog without onParams", () => {
  it("still runs the analysis and offers everything it did", async () => {
    render(GenericDialog, { test, datasetId: "tt" });
    const run = screen.getByRole("button", { name: "Run analysis" }) as HTMLButtonElement;
    await waitFor(() => expect(run.disabled).toBe(false));
    expect(screen.getByRole("button", { name: "Choose dataset" })).toBeTruthy();
    expect(screen.getByLabelText(/Save fitted values/)).toBeTruthy();
    await fireEvent.click(run);
    await waitFor(() => expect(api.submitJob).toHaveBeenCalledOnce());
    expect(api.submitJob.mock.calls[0][0].params.save_fitted).toBe(false);
  });
});
