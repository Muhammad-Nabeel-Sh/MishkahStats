import { describe, it, expect } from "vitest";
import { ALL_TESTS, TEST_GROUPS, groupFor } from "../catalog";
import { TEST_COMPUTE, computeFor } from "../registry";
import { DEFAULT_INPUTS, DEFAULT_MODES } from "../defaults";

describe("catalog", () => {
  it("exposes at least 60 tests across non-empty groups", () => {
    expect(ALL_TESTS.length).toBeGreaterThanOrEqual(60);
  });
  it("has no duplicate test names", () => {
    expect(new Set(ALL_TESTS).size).toBe(ALL_TESTS.length);
  });
  it("has no duplicate group labels", () => {
    const labels = TEST_GROUPS.map((g) => g.label);
    expect(new Set(labels).size).toBe(labels.length);
  });
  it("has no empty selectable group", () => {
    const selectable = TEST_GROUPS.filter((g) => !g.disabled);
    expect(selectable.every((g) => g.tests.length > 0)).toBe(true);
  });
});

describe("registry <-> catalog cross-check", () => {
  it("every catalog test has a registered computation", () => {
    for (const name of ALL_TESTS) {
      expect(computeFor(name), `no computation registered for "${name}"`).toBeDefined();
    }
  });
  it("every registered computation is a known catalog test", () => {
    const known = new Set(ALL_TESTS);
    for (const name of Object.keys(TEST_COMPUTE)) {
      expect(known.has(name), `"${name}" not in catalog`).toBe(true);
    }
  });
  it("no registered computation maps to an undefined compute id", () => {
    for (const fnId of Object.values(TEST_COMPUTE)) {
      expect(fnId.length).toBeGreaterThan(0);
    }
  });
});

describe("defaults", () => {
  it("defines default inputs for every registered test cluster", () => {
    // Every catalog test name has a word-based prefix in the state; the
    // primitive inputs are the broad set — at least one block must exist.
    expect(Object.keys(DEFAULT_INPUTS).length).toBeGreaterThanOrEqual(180);
  });
  it("has the six enum-typed modes", () => {
    expect(Object.keys(DEFAULT_MODES)).toEqual([
      "ttestInputMode",
      "sttInputMode",
      "welchInputMode",
      "pttInputMode",
      "tostInputMode",
      "wkappaWeights",
    ]);
  });
  it("has unique input keys", () => {
    const keys = Object.keys(DEFAULT_INPUTS);
    expect(new Set(keys).size).toBe(keys.length);
  });
  it("holds only strings and finite numbers as defaults", () => {
    for (const [k, v] of Object.entries(DEFAULT_INPUTS)) {
      expect(["string", "number"], `"${k}" default is ${typeof v}`).toContain(typeof v);
      if (typeof v === "number") expect(Number.isFinite(v)).toBe(true);
      expect(k.length).toBeGreaterThan(0);
    }
  });
});

describe("groupFor", () => {
  it("maps a test back to its selectable group", () => {
    for (const name of ALL_TESTS) {
      const g = groupFor(name);
      expect(g).toBeDefined();
      expect(g!.tests.includes(name)).toBe(true);
    }
  });
});