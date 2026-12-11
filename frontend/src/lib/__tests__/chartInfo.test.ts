import { describe, expect, it } from "vitest";
import { FALLBACK_CATALOG, CHART_INFO, CATEGORY_COLORS, categoryColor, chartDescription, chartNeeds,
  needsLine, searchCharts, distinctChartCount, pickAction, hasChartSpecific } from "../chartInfo";
import type { BuilderCatalog } from "../api";

const cat: BuilderCatalog = { categories: FALLBACK_CATALOG };
const km: BuilderCatalog = { categories: FALLBACK_CATALOG, meta: { "Kaplan-Meier Plot": {
  required: ["x", "y"], optional: ["color"], labels: { x: "Time", y: "Event" },
  numeric: ["x"], hint: "Survival over time.", options: [] } } };

describe("fallback catalog", () => {
  it("mirrors the engine: 8 categories, 88 entries, 87 charts", () => {
    expect(FALLBACK_CATALOG.map((c) => c.category)).toEqual(["Distribution", "Comparison",
      "Relationship", "Composition", "Multivariate", "Time Series", "Clinical / Diagnostic", "Quality / SPC"]);
    expect(FALLBACK_CATALOG.flatMap((c) => c.charts)).toHaveLength(88);
    expect(distinctChartCount(cat)).toBe(87);
  });
  it("every chart has a description and keywords", () => {
    for (const n of FALLBACK_CATALOG.flatMap((c) => c.charts)) {
      expect(CHART_INFO[n]?.description, n).toBeTruthy();
      const k = CHART_INFO[n]?.keywords ?? [];
      expect(k.length, n).toBeGreaterThanOrEqual(2);
      expect(k.length, n).toBeLessThanOrEqual(4);
    }
  });
});

describe("chartNeeds", () => {
  it("table chart", () => expect(chartNeeds("Histogram", cat)).toEqual({ required: ["X variable"], optional: ["Color by"] }));
  it("extra optional roles", () => expect(chartNeeds("Box Plot", cat)).toEqual({ required: ["Y variable"], optional: ["X variable", "Color by", "Facet by"] }));
  it("multi-variable chart", () => expect(chartNeeds("Scatterplot Matrix (SPLOM)", cat).required).toEqual(["2+ numeric variables"]));
  it("engine meta wins", () => expect(chartNeeds("Kaplan-Meier Plot", km)).toEqual({ required: ["Time", "Event"], optional: ["Color by"] }));
  it("needsLine", () => expect(needsLine("Box Plot", cat)).toBe("Y variable · optional X variable, Color by, Facet by"));
});

describe("chartDescription", () => {
  it("unknown chart falls back to the engine hint", () => {
    const c: BuilderCatalog = { categories: [{ category: "New", charts: ["Zz Plot"] }],
      meta: { "Zz Plot": { required: [], optional: [], labels: {}, numeric: [], hint: "From engine.", options: [] } } };
    expect(chartDescription("Zz Plot", c)).toBe("From engine.");
    expect(chartDescription("Nope", null)).toBe("");
  });
});

describe("searchCharts", () => {
  it("matches name, ignoring case and spaces", () => {
    const r = searchCharts(cat, "  HISTO ");
    expect(r[0]).toEqual(expect.objectContaining({ category: "Distribution" }));
    expect(r[0].charts[0]).toBe("Histogram");
    expect(r.flatMap((g) => g.charts)).toContain("Capability Histogram");
  });
  it("matches keywords", () => expect(searchCharts(cat, "survival").flatMap((g) => g.charts)).toContain("Kaplan-Meier Plot"));
  it("matches category words", () => expect(searchCharts(cat, "spc").flatMap((g) => g.charts)).toContain("I-MR Chart"));
  it("empty query returns everything", () => expect(searchCharts(cat, "").flatMap((g) => g.charts)).toHaveLength(88));
  it("nonsense returns nothing", () => expect(searchCharts(cat, "qwxzv")).toEqual([]));
});

describe("pickAction", () => {
  it("same chart keeps the setup", () => expect(pickAction("Pareto Chart", "Pareto Chart")).toBe("keep"));
  it("different chart switches", () => expect(pickAction("Histogram", "Box Plot")).toBe("switch"));
  it("first pick switches", () => expect(pickAction("", "Histogram")).toBe("switch"));
});

it("unknown category colour", () => expect(categoryColor("Whatever")).toBe("#94a3b8"));

it("category colours are the mandated palette", () => expect(CATEGORY_COLORS).toEqual({
  Distribution: "#4da3ff", Comparison: "#21c354", Relationship: "#a78bfa", Composition: "#f472b6",
  Multivariate: "#2dd4bf", "Time Series": "#e9c46a", "Clinical / Diagnostic": "#ff7a59", "Quality / SPC": "#94a3b8",
}));

describe("hasChartSpecific", () => {
  it.each(["Histogram", "Marginal Plot", "Box Plot", "Violin Plot", "Pie Chart", "Hexbin Plot", "3D Scatter Plot",
    "Bubble Plot", "Line Plot", "Time Series Plot", "Area Chart", "Run Chart"])("hard-coded rows: %s", (name) => {
    expect(hasChartSpecific(name, null)).toBe(true);
  });
  it("no rows", () => { expect(hasChartSpecific("Scatter Plot", null)).toBe(false); expect(hasChartSpecific("Treemap", null)).toBe(false); });
  it("engine options only", () => expect(hasChartSpecific("Kaplan-Meier Plot",
    { required: [], optional: [], labels: {}, numeric: [], hint: "", options: [{ key: "ci", label: "CI", kind: "boolean", default: true }] } as never)).toBe(true));
});
