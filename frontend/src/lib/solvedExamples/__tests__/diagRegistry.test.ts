import { describe, it, expect } from "vitest";
import { STEPS_TESTS, stepsTestFor, buildStepsInputs } from "../comp/registry";

// After the engine migration, the frontend registry only backs the assumptions
// diagnostics (every numeric test now returns engine-authored steps).
describe("diagnostics fallback registry", () => {
  it("only registers diagnostics entries", () => {
    const ids = Object.keys(STEPS_TESTS);
    expect(ids.length).toBeGreaterThan(0);
    for (const id of ids) {
      expect(STEPS_TESTS[id].mode, id).toBe("diag");
    }
    expect(stepsTestFor("shapiro_wilk")).toBeDefined();
    expect(stepsTestFor("independent_ttest")).toBeUndefined();
    expect(stepsTestFor("one_way_anova")).toBeUndefined();
  });

  it("builds CSV inputs and computes a diagnostic derivation", () => {
    const def = stepsTestFor("shapiro_wilk")!;
    const inputs = buildStepsInputs(
      def,
      { columns: ["dv"], rows: [[1], [2], [3], [4], [5], [6], [7], [8], [9], [10]] },
      { dv: "dv" },
    );
    expect(inputs.x).toBe("1, 2, 3, 4, 5, 6, 7, 8, 9, 10");
    expect(def.compute(inputs).steps.length).toBeGreaterThan(0);
  });
});
