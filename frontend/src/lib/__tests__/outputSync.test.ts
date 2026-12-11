import { describe, it, expect, vi, beforeEach } from "vitest";
import { get } from "svelte/store";
import type { RunEntry } from "../types";

// The Output log is mirrored to the engine. Each launch starts empty: the
// engine sets the previous log aside, and the user can import it back. Adds /
// edits / removals / reorders are sent as individual calls.

const api = vi.hoisted(() => ({
  archiveOutput: vi.fn(async () => ({ archived: 0, autosavePaused: null as string | null })),
  getOutputArchiveCount: vi.fn(async () => ({ count: 0 })),
  restoreOutputArchive: vi.fn(async () => ({ entries: [] as RunEntry[] })),
  deleteOutputArchive: vi.fn(async () => {}),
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
  it("starts empty, keeps results made before the engine answered, and mirrors changes", async () => {
    const { runs } = await import("../stores");
    const { startOutputSync, earlierOutput } = await import("../outputSync");
    api.archiveOutput.mockResolvedValueOnce({ archived: 2, autosavePaused: "C:\\p.mishkah" });
    api.getOutputArchiveCount.mockResolvedValueOnce({ count: 5 });
    runs.set([entry("early")]);

    await startOutputSync();
    expect(api.archiveOutput).toHaveBeenCalledTimes(1);
    expect(get(earlierOutput)).toEqual({ count: 5, autosavePaused: "C:\\p.mishkah" });
    expect(get(runs).map((e) => e.id)).toEqual(["early"]);
    await settle();
    expect(api.putOutputEntry.mock.calls[0][0].id).toBe("early");

    runs.update((r) => [...r, entry("c")]);
    await settle();
    expect(api.putOutputEntry.mock.calls.at(-1)?.[0].id).toBe("c");

    runs.update((r) => [...r].reverse());
    await settle();
    expect(api.orderOutputEntries).toHaveBeenLastCalledWith(["c", "early"]);
    expect(api.putOutputEntry).toHaveBeenCalledTimes(2); // reordering re-sends nothing

    runs.update((r) => r.filter((e) => e.id !== "early"));
    await settle();
    expect(api.deleteOutputEntry).toHaveBeenCalledWith("early");
  });

  it("does not start until the engine answers", async () => {
    const { startOutputSync } = await import("../outputSync");
    api.archiveOutput.mockRejectedValueOnce(new Error("offline"));
    await startOutputSync();
    await startOutputSync(); // retried when the engine comes online
    expect(api.archiveOutput).toHaveBeenCalledTimes(2);
  });

  it("imports earlier output after saving pending changes, without re-sending it", async () => {
    const { runs } = await import("../stores");
    const { startOutputSync, restoreEarlierOutput, earlierOutput } = await import("../outputSync");
    api.getOutputArchiveCount.mockResolvedValueOnce({ count: 2 });
    await startOutputSync();
    runs.set([entry("new")]); // not yet written: the restore must write it first
    const order: string[] = [];
    api.putOutputEntry.mockImplementationOnce(async () => void order.push("put"));
    api.restoreOutputArchive.mockImplementationOnce(async () => {
      order.push("restore");
      return { entries: [entry("old1"), entry("old2"), entry("new")] };
    });

    expect(await restoreEarlierOutput()).toBe(2);
    expect(order).toEqual(["put", "restore"]);
    expect(get(runs).map((e) => e.id)).toEqual(["old1", "old2", "new"]);
    expect(get(earlierOutput).count).toBe(0);
    await settle();
    expect(api.putOutputEntry).toHaveBeenCalledTimes(1);
  });

  it("deletes earlier output on request", async () => {
    const { startOutputSync, discardEarlierOutput, earlierOutput } = await import("../outputSync");
    api.getOutputArchiveCount.mockResolvedValueOnce({ count: 3 });
    await startOutputSync();
    await discardEarlierOutput();
    expect(api.deleteOutputArchive).toHaveBeenCalledTimes(1);
    expect(get(earlierOutput).count).toBe(0);
  });

  it("adopts an opened project's log without re-sending it", async () => {
    const { runs } = await import("../stores");
    const { startOutputSync, adoptOutput } = await import("../outputSync");
    await startOutputSync();
    await settle();
    adoptOutput([entry("p1"), entry("p2")]);
    await settle();
    expect(get(runs).map((e) => e.id)).toEqual(["p1", "p2"]);
    expect(api.putOutputEntry).not.toHaveBeenCalled();
  });
});
