import { get } from "svelte/store";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { DatasetInfo } from "../types";

async function fresh() {
  vi.resetModules();
  const launch = await import("../launch");
  const stores = await import("../stores");
  return { ...launch, ...stores };
}
const ds = (id: string, label: string, d = false): DatasetInfo =>
  ({ id, label, n: 1, source: "x", default: d }) as DatasetInfo;

describe("launch flow", () => {
  beforeEach(() => vi.resetModules());

  it("returns to the prompt when the picker closes unchanged", async () => {
    const m = await fresh();
    m.choosePicker();
    expect(get(m.launchStage)).toBe("picker");
    m.datasetPickerOpen.set(false);
    expect(get(m.launchStage)).toBe("prompt");
  });
  it("closes when a dataset was picked", async () => {
    const m = await fresh();
    m.choosePicker();
    m.datasetPicked.update((n) => n + 1);
    m.datasetPickerOpen.set(false);
    expect(get(m.launchStage)).toBe("closed");
  });
  it("handles import", async () => {
    const m = await fresh();
    const f = new File(["a"], "a.csv");
    m.chooseImport(f);
    expect(get(m.pendingImportFile)).toBe(f);
    expect(get(m.launchStage)).toBe("import");
    m.endImport(true);
    expect(get(m.launchStage)).toBe("prompt");
    m.chooseImport(f);
    m.endImport(false);
    expect(get(m.launchStage)).toBe("closed");
  });
  it("ignores endImport outside the import stage", async () => {
    const m = await fresh();
    m.endImport(true);
    expect(get(m.launchStage)).toBe("closed");
  });
  it("finishCreate activates the dataset and resets the draft", async () => {
    const m = await fresh();
    m.defineDraft.update((d) => ({ ...d, name: "x" }));
    m.finishCreate("s");
    expect(get(m.activeDatasetId)).toBe("s");
    expect(get(m.openSpreadsheet)).toBe(1);
    expect(get(m.defineDraft).name).toBe("");
    expect(get(m.launchStage)).toBe("closed");
  });
  it("lastTimeLabel", async () => {
    const m = await fresh();
    const list = [ds("a", "A"), ds("b", "B", true)];
    expect(m.lastTimeLabel(list, "a")).toBe("A");
    expect(m.lastTimeLabel(list, "zzz")).toBe("B");
    expect(m.lastTimeLabel([], "a")).toBeNull();
  });
});
