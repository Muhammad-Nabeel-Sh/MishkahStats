import { describe, expect, it } from "vitest";
import {
  describeSet,
  emptyDraft,
  parseCounted,
  toDraft,
  toSet,
  validateDraft,
  withSet,
  type MrSet,
} from "../mrSets";

const media: MrSet = {
  name: "media", label: "media", type: "dichotomy", variables: ["a", "b"], counted_value: 1,
};

describe("mrSets", () => {
  it("parses a typed counted value as a number when it is one", () => {
    expect(parseCounted(" 1 ")).toBe(1);
    expect(parseCounted("0.5")).toBe(0.5);
    expect(parseCounted("yes")).toBe("yes");
    expect(parseCounted("")).toBe("");
  });

  it("builds the stored set from a draft", () => {
    const d = { ...emptyDraft(), name: " media ", variables: ["a", "b"], counted: "1" };
    expect(toSet(d)).toEqual({ ...media, label: "media" });
    const c = { ...d, type: "category" as const };
    expect(toSet(c).counted_value).toBeNull();
  });

  it("round-trips a set through a draft", () => {
    const s: MrSet = { ...media, label: "Media use", counted_value: "yes" };
    expect(toSet(toDraft(s))).toEqual(s);
    expect(toDraft(media).label).toBe("");
  });

  it("validates a draft", () => {
    const d = { ...emptyDraft(), name: "x", variables: ["a", "b"] };
    expect(validateDraft(d, [])).toBe("");
    expect(validateDraft({ ...d, name: " " }, [])).toMatch(/name/);
    expect(validateDraft({ ...d, name: "MEDIA" }, [media])).toMatch(/already exists/);
    expect(validateDraft({ ...d, variables: ["a"] }, [])).toMatch(/at least 2/);
    expect(validateDraft({ ...d, counted: " " }, [])).toMatch(/counted value/);
    expect(validateDraft({ ...d, counted: "", type: "category" }, [])).toBe("");
  });

  it("replaces or appends a set without changing the original list", () => {
    const list = [media];
    expect(withSet(list, -1, { ...media, name: "n" }).map((s) => s.name)).toEqual(["media", "n"]);
    expect(withSet(list, 0, { ...media, name: "z" })[0].name).toBe("z");
    expect(list[0].name).toBe("media");
  });

  it("describes a set", () => {
    expect(describeSet(media)).toBe("2 variables, counts 1");
    expect(describeSet({ ...media, type: "category", counted_value: null })).toBe("2 variables, categories");
  });
});
