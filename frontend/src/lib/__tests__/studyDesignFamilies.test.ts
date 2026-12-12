import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { designBlurb, designMatches, familyOf, familySize } from "../studyDesignFamilies";

const read = (p: string) =>
  JSON.parse(readFileSync(fileURLToPath(new URL(p, import.meta.url)), "utf8"));
const designs = read("../../../../engine/data/study_designs.json");
const families = read("../../../../engine/data/study_design_families.json");

describe("designBlurb", () => {
  it("takes the first sentence and drops markdown and LaTeX", () => {
    expect(designBlurb("A **cohort** study follows people. It has $x$ more.")).toBe(
      "A cohort study follows people. It has more.",
    );
    expect(
      designBlurb(
        "A prospective cohort study follows a group of individuals forward in time, measuring exposures. Then more.",
      ),
    ).toBe(
      "A prospective cohort study follows a group of individuals forward in time, measuring exposures.",
    );
  });

  it("adds the second sentence when the first is very short", () => {
    expect(designBlurb("Uses only cases. Each person is their own control. Third.")).toBe(
      "Uses only cases. Each person is their own control.",
    );
  });

  it("does not split at abbreviations like e.g.", () => {
    const b = designBlurb(
      "People who seek care for a syndrome (e.g., acute respiratory illness) are tested for the pathogen and compared. Next.",
    );
    expect(b).toContain("e.g., acute respiratory illness");
  });

  it("gives every real design a non-empty summary under the limit", () => {
    for (const d of designs) {
      const b = designBlurb(d.sections.definition);
      expect(b.length, d.id).toBeGreaterThan(20);
      expect(b.length, d.id).toBeLessThanOrEqual(230);
    }
  });
});

describe("designMatches", () => {
  it("finds designs by name, alias and definition text", () => {
    const hits = (q: string) => designs.filter((d: any) => designMatches(d, q)).map((d: any) => d.id);
    expect(hits("sccs")).toContain("self-controlled-case-series-sccs");
    expect(hits("TND")).toContain("test-negative-design");
    // "vaccine" is only in the test-negative design's definition, not its name.
    expect(hits("vaccine")).toContain("test-negative-design");
    expect(hits("zzzz-no-design")).toEqual([]);
  });
});

describe("families", () => {
  it("place every design in exactly one group", () => {
    const ids = families.flatMap((f: any) => f.groups.flatMap((g: any) => g.ids));
    expect(new Set(ids).size).toBe(ids.length);
    expect(ids.slice().sort()).toEqual(designs.map((d: any) => d.id).sort());
    expect(families.reduce((n: number, f: any) => n + familySize(f), 0)).toBe(designs.length);
    expect(familyOf(families, "case-control-study")?.group).toBe("Case-control designs");
    expect(familyOf(families, "nope")).toBeNull();
  });
});
