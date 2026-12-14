import { get } from "svelte/store";
import { beforeEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({
  saved: [] as unknown[],
  puts: [] as unknown[],
}));
vi.mock("../api", () => ({
  getReports: vi.fn(async () => api.saved),
  putReport: vi.fn(async (doc: unknown) => {
    api.puts.push(doc);
  }),
}));

import { newDoc } from "./model";
import {
  addTablesFromResult,
  adoptReports,
  history,
  insertBlocks,
  moveBlockTo,
  redo,
  report,
  setTitle,
  startReportSync,
  undo,
  updateBlock,
} from "./store";

const table = (title: string) => ({
  type: "table",
  title,
  columns: [{ name: "x" }],
  data: [[1]],
  footnote: "fn",
});

beforeEach(() => {
  adoptReports([newDoc()]);
});

describe("report edits", () => {
  it("adds every table of a result with a complete source and the result's citations", () => {
    const n = addTablesFromResult(
      { blocks: [table("Table 1. A"), { type: "text" }, table("B")], citations: ["Ref A"], test_id: "t_test", dataset_id: "d1" },
      { kind: "output", label: "run", outputEntryId: "e1", params: { dv: "x" } },
    );
    expect(n).toBe(2);
    const [a, b] = get(report).blocks;
    expect(a.kind === "table" && a.caption).toBe("A");
    expect(a.kind === "table" && a.source).toEqual({
      kind: "output", label: "run", outputEntryId: "e1", params: { dv: "x" }, testId: "t_test", datasetId: "d1", blockIndex: 0,
    });
    expect(b.kind === "table" && b.source.blockIndex).toBe(1);
    expect(a.kind === "table" && a.citations).toEqual(["Ref A"]);
  });

  it("undoes typing in one field as a single step, and redoes it", () => {
    insertBlocks([{ kind: "text", id: "t", text: "" }]);
    updateBlock("t", { text: "H" });
    updateBlock("t", { text: "He" });
    updateBlock("t", { text: "Hel" });
    setTitle("New");
    expect(get(history).canUndo).toBe(true);
    undo(); // the title
    expect(get(report).title).toBe("Report");
    undo(); // all the typing
    const blk = get(report).blocks[0];
    expect(blk.kind === "text" && blk.text).toBe("");
    undo(); // the insert
    expect(get(report).blocks).toEqual([]);
    redo();
    redo();
    const again = get(report).blocks[0];
    expect(again.kind === "text" && again.text).toBe("Hel");
  });

  it("moves a block to any position", () => {
    insertBlocks(["a", "b", "c", "d"].map((id) => ({ kind: "pagebreak" as const, id })));
    moveBlockTo("a", 2);
    expect(get(report).blocks.map((b) => b.id)).toEqual(["b", "c", "a", "d"]);
    moveBlockTo("d", 0);
    expect(get(report).blocks.map((b) => b.id)).toEqual(["d", "b", "c", "a"]);
  });
});

describe("saving", () => {
  it("keeps blocks added before the saved report loaded, after the saved ones, then saves", async () => {
    vi.useFakeTimers();
    adoptReports(undefined);
    insertBlocks([{ kind: "pagebreak", id: "early" }]);
    api.saved = [{ ...newDoc(), title: "Saved", blocks: [{ kind: "heading", id: "h", level: 1, text: "Hi" }] }];
    await startReportSync();
    expect(get(report).title).toBe("Saved");
    expect(get(report).blocks.map((b) => b.id)).toEqual(["h", "early"]);
    await vi.advanceTimersByTimeAsync(600);
    expect(api.puts.length).toBe(1);
    expect((api.puts[0] as { blocks: unknown[] }).blocks.length).toBe(2);
    vi.useRealTimers();
  });
});
