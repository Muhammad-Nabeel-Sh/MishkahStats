import { describe, expect, it } from "vitest";
import { fieldHidden, unmetRequirement } from "../runRequirements";
import type { SpecField } from "../types";

const cols: SpecField = { name: "cols", label: "Columns to stack", kind: "variables_multi" };
const groups: SpecField = { name: "groups", label: "Variable groups", kind: "variable_groups" };
const names: SpecField = { name: "names_to", label: "Name", kind: "text" };
const index: SpecField = { name: "index_name", label: "Index", kind: "text" };
const g1 = [{ name: "A", columns: ["a1"] }];

describe("hidden fields do not block running", () => {
  const all = [cols, groups, names, index];
  it("groups defined + empty cols can run", () => {
    expect(unmetRequirement([cols], [groups, names, index], { cols: [], groups: g1 }, all)).toBe("");
    expect(fieldHidden(all, cols, { groups: g1 })).toBe(true);
  });
  it("no groups + empty cols keeps today's message", () => {
    expect(unmetRequirement([cols], [groups], { cols: [], groups: [] }, all)).toBe(
      "Select at least 1 variable for “Columns to stack”.",
    );
  });
  it("a dialog without variable_groups is unchanged", () => {
    expect(fieldHidden([cols, names], cols, {})).toBe(false);
    expect(unmetRequirement([cols], [], { cols: [] }, [cols])).toBe(
      "Select at least 1 variable for “Columns to stack”.",
    );
  });
  it("required single fields still report", () => {
    const req: SpecField = { name: "x", label: "X", kind: "variable", required: true };
    expect(unmetRequirement([req], [], {}, [req])).toBe("“X” is required.");
  });
});
