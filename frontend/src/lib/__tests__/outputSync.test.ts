import { describe, it, expect, vi, beforeEach } from "vitest";
import { get } from "svelte/store";
import type { RunEntry } from "../types";

// The Output log is mirrored to the engine: saved entries load on start, then
// adds / edits / removals / reorders are sent as individual calls.

const api = vi.hoisted(() => ({
  getOutputEntries: vi.fn(),
  putOutputEntry: vi.fn(async (_entry: RunEntry, _position?: number) => {}),
  deleteOutputEntry: vi.fn(async (_id: string) => {}),
  orderOutputEntries: vi.fn(async (_ids: string[]) => ({ ordered: 0 })),
}));
vi.mock("../api", () => api);

function entry(id: string): RunEntry {
  return {
    id, ts: 1, title: id, datasetId: "d", testId: "t", params: {},
    result: { test_id: "t", title: id, blocks: [] } as unknown as RunEntry["result"],
  };
}

async function settle() {
  await vi.advanceTimersByTimeAsync(400);
}

beforeEach(() => {
  vi.resetModules();
  vi.useFakeTimers();
  Object.values(api).forEach((f) => f.mockClear());
});

describe("output sync", () => {
  it("loads the saved log, keeps unsaved results, and mirrors changes", async () => {
    const { runs } = await import("../stores");
    const { startOutputSync } = await import("../outputSync");
    api.getOutputEntries.mockResolvedValue({ entries: [entry("a"), entry("b")] });
    runs.set([entry("early")]); // produced before the saved log arrived

    await startOutputSync();
    expect(get(runs).map((e) => e.id)).toEqual(["a", "b", "early"]);
    await settle();
    expect(api.putOutputEntry).toHaveBeenCalledTimes(1); // only the unsaved one
    expect(api.putOutputEntry.mock.calls[0][0].id).toBe("early");

    runs.update((r) => [...r, entry("c")]);
    await settle();
    expect(api.putOutputEntry.mock.calls.at(-1)?.[0].id).toBe("c");

    runs.update((r) => r.filter((e) => e.id !== "a"));
    await settle();
    expect(api.deleteOutputEntry).toHaveBeenCalledWith("a");

    runs.update((r) => [...r].reverse());
    await settle();
    expect(api.orderOutputEntries).toHaveBeenLastCalledWith(["c", "early", "b"]);
    expect(api.putOutputEntry).toHaveBeenCalledTimes(2); // reordering re-sends nothing
  });

  it("does not start until the engine answers", async () => {
    const { startOutputSync } = await import("../outputSync");
    api.getOutputEntries.mockRejectedValueOnce(new Error("offline"));
    await startOutputSync();
    api.getOutputEntries.mockResolvedValue({ entries: [] });
    await startOutputSync(); // retried when the engine comes online
    expect(api.getOutputEntries).toHaveBeenCalledTimes(2);
  });

  it("adopts an opened project's log without re-sending it", async () => {
    const { runs } = await import("../stores");
    const { startOutputSync, adoptOutput } = await import("../outputSync");
    api.getOutputEntries.mockResolvedValue({ entries: [] });
    await startOutputSync();
    await settle();
    adoptOutput([entry("p1"), entry("p2")]);
    await settle();
    expect(get(runs).map((e) => e.id)).toEqual(["p1", "p2"]);
    expect(api.putOutputEntry).not.toHaveBeenCalled();
  });
});
