import { describe, expect, it } from "vitest";
import {
  describeSet,
  emptyDraft,
  listMode,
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
  it("sends the typed counted value as text, so a text code like 01 survives", () => {
    const d = { ...emptyDraft(), name: "n", variables: ["a", "b"], counted: " 01 " };
    expect(toSet(d).counted_value).toBe("01");
    const open = toDraft({ ...media, counted_value: "01" });
    expect(toSet(open).counted_value).toBe("01");
    expect(toSet(toDraft(media)).counted_value).toBe("1"); // the engine turns it back into 1
    expect(toSet(toDraft({ ...media, counted_value: true })).counted_value).toBe("true");
  });

  it("opening and saving a set unchanged sends the same text, without the problem note", () => {
    const s: MrSet = { ...media, counted_value: "Yes", problem: "no longer fits" };
    const sent = toSet(toDraft(s));
    expect(sent.counted_value).toBe("Yes");
    expect("problem" in sent).toBe(false);
  });

  it("does not offer editing when the sets could not be read", () => {
    expect(listMode(false, false, 0)).toBe("loading");
    expect(listMode(true, true, 0)).toBe("failed");
    expect(listMode(false, true, 3)).toBe("failed");
    expect(listMode(true, false, 0)).toBe("empty");
    expect(listMode(true, false, 2)).toBe("list");
  });

  it("builds the stored set from a draft", () => {
    const d = { ...emptyDraft(), name: " media ", variables: ["a", "b"], counted: "1" };
    expect(toSet(d)).toEqual({ ...media, label: "media", counted_value: "1" });
    expect("original_name" in toSet(d)).toBe(false); // a new set has no original
    const c = { ...d, type: "category" as const };
    expect(toSet(c).counted_value).toBeNull();
  });

  it("round-trips a set through a draft", () => {
    const s: MrSet = { ...media, label: "Media use", counted_value: "yes" };
    expect(toSet(toDraft(s))).toEqual({ ...s, counted_value: "yes", original_name: "media" });
    expect(toDraft(media).label).toBe("");
  });

  it("sends the original name when a set is renamed", () => {
    const d = { ...toDraft(media), name: "media2" };
    expect(toSet(d).name).toBe("media2");
    expect(toSet(d).original_name).toBe("media");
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
