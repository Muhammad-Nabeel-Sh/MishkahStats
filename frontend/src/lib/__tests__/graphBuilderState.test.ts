import { beforeEach, describe, expect, it } from "vitest";
import {
  clearGraphBuilder,
  loadGraphBuilder,
  saveGraphBuilder,
  type GraphBuilderSnapshot,
} from "../graphBuilderState";

function snap(): GraphBuilderSnapshot {
  return {
    datasetId: "d1",
    category: "Relationship",
    chartType: "Scatter Plot",
    mapping: { x: "age", y: "bp", facet: ["a", "b"] },
    opts: { title: "T" } as GraphBuilderSnapshot["opts"],
    limits: { xmin: 1, xmax: null, ymin: null, ymax: 5 },
    extraOpts: { k: true },
    seriesMode: false,
    seriesRows: [{ x: "a", y: "b", z: "", name: "" }],
  };
}

describe("graphBuilderState", () => {
  beforeEach(() => clearGraphBuilder());

  it("returns an equal but separate copy", () => {
    const s = snap();
    saveGraphBuilder(s);
    const got = loadGraphBuilder(["d1"]);
    expect(got).toEqual(s);
    expect(got).not.toBe(s);
  });

  it("is not affected by later changes to the saved input", () => {
    const s = snap();
    saveGraphBuilder(s);
    s.chartType = "Other";
    (s.mapping.facet as string[]).push("c");
    expect(loadGraphBuilder(["d1"])?.chartType).toBe("Scatter Plot");
    expect(loadGraphBuilder(["d1"])?.mapping.facet).toEqual(["a", "b"]);
  });

  it("returns a fresh copy on every load", () => {
    saveGraphBuilder(snap());
    const a = loadGraphBuilder(["d1"])!;
    a.chartType = "Changed";
    expect(loadGraphBuilder(["d1"])?.chartType).toBe("Scatter Plot");
  });

  it("returns null when the dataset is no longer known", () => {
    saveGraphBuilder(snap());
    expect(loadGraphBuilder(["d2"])).toBeNull();
  });

  it("returns null when nothing is saved or after clear", () => {
    expect(loadGraphBuilder(["d1"])).toBeNull();
    saveGraphBuilder(snap());
    clearGraphBuilder();
    expect(loadGraphBuilder(["d1"])).toBeNull();
  });
});
