import { describe, expect, it } from "vitest";
import { nameMatches } from "../nameSearch";

const names = [
  "Multiple Response Frequencies",
  "Student's t-test (Independent)",
  "Fisher Exact Test",
  "Two-Way ANOVA",
  "Passing–Bablok Regression",
  "Restructure: Wide → Long",
  "A - B  Comparison",
];
const found = (q: string) => names.filter((n) => nameMatches(n, q));

describe("nameMatches", () => {
  it("treats hyphens and spaces as the same, in the query and in the name", () => {
    expect(found("multiple-response")).toEqual(["Multiple Response Frequencies"]);
    expect(found("t-test")).toContain("Student's t-test (Independent)");
    for (const [a, b] of [["t-test", "t test"], ["two-way", "two way"], ["multiple-response", "Multiple  Response"],
      ["passing-bablok", "passing–bablok"], ["passing bablok", "passing–bablok"]]) {
      expect(found(a)).toEqual(found(b));
      expect(found(a).length).toBeGreaterThan(0);
    }
  });
  it("still finds everything a plain substring search finds", () => {
    for (const n of names) {
      for (let i = 0; i < n.length; i++) {
        for (let j = i + 1; j <= n.length; j++) {
          const q = n.slice(i, j).trim().toLowerCase();
          if (q) expect(nameMatches(n, q), `${q} in ${n}`).toBe(true);
        }
      }
    }
  });
  it("ignores spaces around the query, and an empty query matches everything", () => {
    expect(found("  anova ")).toEqual(["Two-Way ANOVA"]);
    expect(found(" ")).toEqual(names);
    expect(found("zzz")).toEqual([]);
  });
});
