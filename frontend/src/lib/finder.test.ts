import { describe, expect, it } from "vitest";
import { buildFinderDecision, buildFinderPayload } from "./finder";

describe("finder wizard helpers", () => {
  it("omits empty answers and includes the objective", () => {
    expect(
      buildFinderPayload(
        "Comparison",
        {
          dependent_var: "Continuous",
          independent_var: "Categorical",
          groups: "2",
          relation: "",
          distribution: "",
        },
        null,
      ),
    ).toEqual({
      objective: "Comparison",
      dependent_var: "Continuous",
      independent_var: "Categorical",
      groups: "2",
    });
  });

  it("adds an explicit refinement only when one is selected", () => {
    expect(
      buildFinderPayload("Comparison", {}, "All matches"),
    ).toMatchObject({ refinement: "All matches" });
    expect(buildFinderPayload("Comparison", {}, null)).not.toHaveProperty(
      "refinement",
    );
  });

  it("builds reproducible finder provenance", () => {
    const when = new Date("2026-11-14T10:00:00Z");
    const decision = buildFinderDecision(
      "Comparison",
      { dependent_var: "Continuous", groups: "2" },
      "Welch",
      "welch_ttest",
      when,
    );
    expect(decision).toEqual({
      schema_version: "2026-11-14",
      objective: "Comparison",
      answers: { dependent_var: "Continuous", groups: "2" },
      refinement: "Welch",
      test_id: "welch_ttest",
      selected_at: "2026-11-14T10:00:00.000Z",
    });
  });

  it("normalizes an empty refinement to null", () => {
    const decision = buildFinderDecision(
      "Comparison",
      {},
      "",
      "one_sample_ttest",
      new Date("2026-11-14T10:00:00Z"),
    );
    expect(decision.refinement).toBeNull();
  });
});
