import { describe, it, expect } from "vitest";
import { SUMMARY_TESTS, summarySpecFor, summaryToResult } from "../comp/summarySpecs";

describe("summarySpecs", () => {
  it("exposes summary variants only for the summary-capable tests", () => {
    for (const id of ["one_sample_ttest", "one_sample_z_test", "independent_ttest", "welch_ttest", "paired_ttest"]) {
      expect(summarySpecFor(id), id).toBeDefined();
    }
    expect(summarySpecFor("kruskal_wallis")).toBeUndefined();
    expect(summarySpecFor("permutation_test")).toBeUndefined();
  });

  it("computes one-sample t from summary inputs", () => {
    const def = summarySpecFor("one_sample_ttest")!;
    const inputs = def.build({ xbar: 10, s: 2, n: 25, mu: 9 });
    expect(inputs).toEqual({ xbar: "10", s: "2", n: "25", mu: "9" });
    expect(def.compute(inputs).steps.length).toBeGreaterThan(0);
  });

  it("builds an Output-shaped result with a table and step blocks", () => {
    const def = summarySpecFor("independent_ttest")!;
    const values: Record<string, number> = { n1: 20, m1: 5, s1: 1.5, n2: 22, m2: 6, s2: 1.8 };
    const solved = def.compute(def.build(values));
    const result = summaryToResult("Student's t-test", def, values, solved);
    expect(result.test_id).toBe("independent_ttest");
    expect(result.dataset_id).toBeNull();
    expect(result.blocks.some((b) => b.type === "table")).toBe(true);
    expect(result.blocks.filter((b) => b.type === "text").length).toBeGreaterThan(0);
  });

  it("every summary variant runs on its defaults", () => {
    for (const [id, def] of Object.entries(SUMMARY_TESTS)) {
      const values: Record<string, number> = {};
      for (const f of def.fields) values[f.key] = f.default;
      const solved = def.compute(def.build(values));
      expect(solved.steps.length, id).toBeGreaterThan(0);
      expect(summaryToResult(id, def, values, solved).blocks.length, id).toBeGreaterThan(0);
    }
  });
});
