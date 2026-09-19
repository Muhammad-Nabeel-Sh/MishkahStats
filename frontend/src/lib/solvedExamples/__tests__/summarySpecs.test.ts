import { describe, it, expect } from "vitest";
import { SUMMARY_TESTS, summarySpecFor, engineExampleToResult } from "../comp/summarySpecs";
import type { SolvedExampleResult } from "../../api";

const ENGINE: SolvedExampleResult = {
  steps: [
    { header: "Step 1: State the hypotheses", formula: "H_0: \\mu = 9" },
    { header: "Step 2: Compute the standard error", formula: "SE = 0.4", subresult: "n = 25" },
  ],
  summary: { metrics: ["t", "p-value"], values: ["2.5000", "0.019654"] },
  tables: [{ columns: ["a", "b"], data: [[1, 2]] }],
  csv_data: { content: "Metric,Value\nt,2.5", filename: "ttest_results.csv" },
};

describe("summarySpecs", () => {
  it("exposes summary variants only for the summary-capable tests", () => {
    for (const id of ["one_sample_ttest", "one_sample_z_test", "independent_ttest", "welch_ttest", "paired_ttest"]) {
      expect(summarySpecFor(id), id).toBeDefined();
    }
    expect(summarySpecFor("kruskal_wallis")).toBeUndefined();
    expect(summarySpecFor("permutation_test")).toBeUndefined();
  });

  it("maps dialog fields to the engine's parameter names", () => {
    const t = summarySpecFor("one_sample_ttest")!;
    expect(t.toEngineParams({ xbar: 10, s: 2, n: 25, mu: 9 })).toEqual({ xbar: 10, s: 2, n: 25, mu0: 9 });

    const ind = summarySpecFor("independent_ttest")!;
    expect(ind.toEngineParams({ n1: 20, m1: 5, s1: 1.5, n2: 22, m2: 6, s2: 1.8 })).toEqual({
      n1: 20,
      mean1: 5,
      s1: 1.5,
      n2: 22,
      mean2: 6,
      s2: 1.8,
    });

    const paired = summarySpecFor("paired_ttest")!;
    expect(paired.toEngineParams({ dbar: 1, sd: 2, n: 25 })).toEqual({ mean_diff: 1, sd_diff: 2, n: 25 });
  });

  it("builds an Output-shaped result from the engine response", () => {
    const def = summarySpecFor("one_sample_ttest")!;
    const values: Record<string, number> = { xbar: 10, s: 2, n: 25, mu: 9 };
    const result = engineExampleToResult("One-sample t-test", def, values, ENGINE);
    expect(result.test_id).toBe("one_sample_ttest");
    expect(result.dataset_id).toBeNull();
    expect(result.blocks.some((b) => b.type === "info")).toBe(true);
    expect(result.blocks.some((b) => b.type === "table" && b.title === "Results")).toBe(true);
    expect(result.blocks.some((b) => b.type === "table" && b.title === "Details")).toBe(true);
    const texts = result.blocks.filter((b) => b.type === "text") as { type: "text"; content: string }[];
    expect(texts.length).toBe(2);
    expect(texts[0].content).toContain("**Step 1: State the hypotheses**");
    expect(texts[0].content).toContain("$$H_0: \\mu = 9$$");
    expect(texts[1].content).toContain("n = 25");
  });

  it("every summary variant maps its defaults to a non-empty engine payload", () => {
    const expectedKeys: Record<string, string[]> = {
      one_sample_ttest: ["xbar", "s", "n", "mu0"],
      one_sample_z_test: ["xbar", "n", "mu0", "sigma"],
      independent_ttest: ["n1", "mean1", "s1", "n2", "mean2", "s2"],
      welch_ttest: ["n1", "mean1", "s1", "n2", "mean2", "s2"],
      paired_ttest: ["mean_diff", "sd_diff", "n"],
    };
    for (const [id, def] of Object.entries(SUMMARY_TESTS)) {
      const values: Record<string, number> = {};
      for (const f of def.fields) values[f.key] = f.default;
      const payload = def.toEngineParams(values);
      expect(Object.keys(payload).sort(), id).toEqual(expectedKeys[id].sort());
      for (const v of Object.values(payload)) expect(Number.isFinite(v), id).toBe(true);
    }
  });
});
