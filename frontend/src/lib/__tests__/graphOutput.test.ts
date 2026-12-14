import { describe, expect, it } from "vitest";
import { graphRunEntry } from "../graphOutput";
import type { FigureBlock } from "../types";

const fig = { type: "figure", title: "Scatter Plot", plotly: { data: [], layout: {} } } as FigureBlock;
const base = { datasetId: "d1", chartType: "Scatter Plot", params: { x: "age" } };

describe("graphRunEntry", () => {
  it("builds a graph entry with one figure block", () => {
    const e = graphRunEntry(fig, { ...base, title: " Age vs BP " });
    expect(e.testId).toBe("graph");
    expect(e.id).toMatch(/^graph-\d+-[a-z0-9]{1,5}$/);
    expect(e.title).toBe("Age vs BP");
    expect(e.datasetId).toBe("d1");
    expect(e.params).toEqual({ x: "age" });
    expect(e.result.test_id).toBe("graph");
    expect(e.result.dataset_id).toBe("d1");
    expect(e.result.blocks).toEqual([fig]);
    expect(e.result.citations).toEqual([]);
    expect(e.result.steps).toEqual([]);
  });
  it("falls back to the chart type when the title is blank", () => {
    expect(graphRunEntry(fig, { ...base, title: "  " }).title).toBe("Scatter Plot");
    expect(graphRunEntry(fig, base).result.title).toBe("Scatter Plot");
  });
  it("carries the python code as syntax", () => {
    const e = graphRunEntry(fig, { ...base, syntax: "print(1)" });
    expect(e.result.syntax).toEqual({ language: "python", code: "print(1)" });
    expect(graphRunEntry(fig, base).result.syntax).toBeUndefined();
  });
  it("gives different ids per call", () => {
    expect(graphRunEntry(fig, base).id).not.toBe(graphRunEntry(fig, base).id);
  });
});
