import { get } from "svelte/store";
import { beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("../api", () => ({
  getReports: vi.fn(async () => []),
  putReport: vi.fn(async () => {}),
}));

import { addBlocksToReport, headingBlock, tableBlock, tablesFromResult, textBlock } from "./blocks";
import { collectCitations, newDoc } from "./model";
import { adoptReports, report } from "./store";

beforeEach(() => adoptReports([newDoc()]));

describe("report blocks helpers", () => {
  it("headingBlock defaults to level 2", () => {
    expect(headingBlock("H").level).toBe(2);
    expect(headingBlock("H", 1).level).toBe(1);
  });

  it("textBlock keeps citations and drops an empty list", () => {
    expect(textBlock("x", ["A"]).citations).toEqual(["A"]);
    expect("citations" in textBlock("x", [])).toBe(false);
    expect("source" in textBlock("x")).toBe(false);
    const source = { kind: "other", label: "x" } as const;
    expect(textBlock("x", undefined, source).source).toEqual(source);
  });

  it("collectCitations reads text blocks and de-duplicates across kinds", () => {
    const t = textBlock("p", ["Ref A", "Ref B"]);
    const tb = tableBlock({ title: "T", columns: [], data: [] } as any, { kind: "other", label: "x" }, { citations: ["Ref A"] });
    expect(collectCitations([t, tb])).toEqual(["Ref A", "Ref B"]);
  });

  it("a saved text block without citations still collects nothing", () => {
    expect(collectCitations([{ kind: "text", id: "1", text: "p" } as any])).toEqual([]);
  });

  it("addBlocksToReport appends and returns the count", () => {
    expect(addBlocksToReport([headingBlock("A"), textBlock("b")])).toBe(2);
    expect(get(report).blocks).toHaveLength(2);
    expect(addBlocksToReport([])).toBe(0);
  });

  it("tablesFromResult keeps blockIndex and the result's citations", () => {
    const tbl = (title: string) => ({ type: "table", title, columns: [{ name: "x" }], data: [[1]] });
    const out = tablesFromResult(
      { blocks: [tbl("One"), { type: "text", text: "t" }, tbl("Two")], citations: ["C"], test_id: "ttest" },
      { kind: "analysis", label: "L" },
    );
    expect(out).toHaveLength(2);
    expect(out.map((b) => b.source.blockIndex)).toEqual([0, 1]);
    expect(out[0].source.testId).toBe("ttest");
    expect(out[1].citations).toEqual(["C"]);
  });
});
