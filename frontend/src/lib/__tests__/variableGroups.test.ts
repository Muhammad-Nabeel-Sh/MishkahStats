import { describe, expect, it } from "vitest";
import { validateGroups } from "../variableGroups";

const cols = ["a1", "a2", "a3", "b1", "b2", "b3"];

describe("validateGroups", () => {
  it("accepts no groups (the single-group Wide to Long path)", () => {
    expect(validateGroups([], cols)).toBeNull();
  });

  it("accepts equal-sized groups with distinct columns", () => {
    expect(
      validateGroups(
        [
          { name: "A", columns: ["a1", "a2", "a3"] },
          { name: "B", columns: ["b1", "b2", "b3"] },
        ],
        cols,
      ),
    ).toBeNull();
  });

  it("names the group whose size differs", () => {
    const msg = validateGroups(
      [
        { name: "A", columns: ["a1", "a2", "a3"] },
        { name: "B", columns: ["b1", "b2"] },
      ],
      cols,
    );
    expect(msg).toContain("B");
    expect(msg).toContain("2");
    expect(msg).toContain("3");
  });

  it("names a column that sits in two groups", () => {
    const msg = validateGroups(
      [
        { name: "A", columns: ["a1", "a2"] },
        { name: "B", columns: ["a2", "b1"] },
      ],
      cols,
    );
    expect(msg).toContain("a2");
  });

  it("names a column repeated inside one group", () => {
    expect(
      validateGroups([{ name: "A", columns: ["a1", "a1"] }], cols),
    ).toContain("a1");
  });

  it("rejects an empty group name", () => {
    expect(validateGroups([{ name: "  ", columns: ["a1"] }], cols)).toMatch(/name/i);
  });

  it("rejects duplicate group names", () => {
    const msg = validateGroups(
      [
        { name: "A", columns: ["a1"] },
        { name: "a", columns: ["b1"] },
      ],
      cols,
    );
    expect(msg).toMatch(/share the name/);
  });

  it("rejects a group with no columns, naming it", () => {
    expect(validateGroups([{ name: "A", columns: [] }], cols)).toContain("A");
  });

  it("rejects a column that is not in the dataset", () => {
    expect(validateGroups([{ name: "A", columns: ["zz"] }], cols)).toContain("zz");
  });
});
