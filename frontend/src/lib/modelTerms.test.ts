import { describe, expect, it } from "vitest";
import { fullFactorial, hasTerm, interactions, mainEffects, termName, toggleTerm } from "./modelTerms";

describe("model terms", () => {
  it("backticks names R could not read", () => {
    expect(termName("age")).toBe("age");
    expect(termName("weight (kg)")).toBe("`weight (kg)`");
    expect(termName("2nd")).toBe("`2nd`");
  });

  it("builds the common models", () => {
    expect(fullFactorial(["A", "B"], ["x"])).toBe("A * B + x");
    expect(fullFactorial([], ["x", "y"])).toBe("x + y");
    expect(mainEffects(["A", "my b"], ["x"])).toBe("A + `my b` + x");
  });

  it("lists interactions lowest order first", () => {
    expect(interactions(["A", "B", "C"])).toEqual(["A:B", "A:C", "B:C", "A:B:C"]);
    expect(interactions(["A"])).toEqual([]);
  });

  it("toggles a term without touching the others", () => {
    expect(toggleTerm("A + B", "A:B")).toBe("A + B + A:B");
    expect(toggleTerm("A + B + A:B", "A:B")).toBe("A + B");
    expect(toggleTerm("", "A")).toBe("A");
    expect(hasTerm("A + `x + y` + I(x + 1)", "`x + y`")).toBe(true);
    expect(hasTerm("A + `x + y` + I(x + 1)", "x")).toBe(false);
    expect(toggleTerm("A + I(x + 1)", "A")).toBe("I(x + 1)");
  });
});
