import { describe, expect, it } from "vitest";
import { defaultSets, fieldHidden, mrSetIssue, unmetRequirement } from "../runRequirements";
import type { MrSet } from "../mrSets";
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

describe("multiple-response set fields", () => {
  const set: SpecField = { name: "set", label: "Rows", kind: "mr_set", required: true };
  const by: SpecField = { name: "by", label: "Columns: a variable", kind: "variable", one_of: "columns" };
  const bySet: SpecField = { name: "by_set", label: "Columns: another set", kind: "mr_set", one_of: "columns" };
  const roles = [set, by, bySet];
  const media: MrSet = { name: "media", label: "Media", type: "category", variables: ["a", "b"], counted_value: null };
  const broken: MrSet = { ...media, name: "old", problem: "The counted value no longer fits." };
  const unmet = (p: Record<string, unknown>) => unmetRequirement(roles, [], p, roles);

  it("needs exactly one of the column fields", () => {
    const both = "“Columns: a variable” or “Columns: another set”";
    expect(unmet({ set: "media" })).toBe(`Choose ${both}.`);
    expect(unmet({ set: "media", by: "", by_set: "" })).toBe(`Choose ${both}.`);
    expect(unmet({ set: "media", by: "sex", by_set: "media" })).toBe(`Choose only one of ${both}.`);
    expect(unmet({ set: "media", by: "sex" })).toBe("");
    expect(unmet({ set: "media", by_set: "media" })).toBe("");
  });
  it("says to define a set first when there is none", () => {
    expect(mrSetIssue(roles, {}, [])).toBe("Define a multiple-response set in Variable View first.");
    expect(mrSetIssue([by], {}, [])).toBe("");
  });
  it("says nothing while the sets are being read", () => {
    expect(mrSetIssue(roles, {}, null)).toBe("");
  });
  it("blocks a set with a problem, and one that is gone", () => {
    expect(mrSetIssue(roles, { set: "old" }, [broken])).toBe("old: The counted value no longer fits.");
    expect(mrSetIssue(roles, { set: "media" }, [broken])).toBe("There is no multiple-response set named media.");
    expect(mrSetIssue(roles, { set: "media", by: "sex" }, [media])).toBe("");
  });
  it("pre-selects the first usable set for a required field only", () => {
    expect(defaultSets(roles, {}, [broken, media])).toEqual({ set: "media" });
    expect(defaultSets(roles, { set: "old" }, [broken, media])).toEqual({});
    expect(defaultSets(roles, {}, [broken])).toEqual({});
  });
});
