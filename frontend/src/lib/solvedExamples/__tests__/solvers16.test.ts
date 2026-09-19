import { describe, it, expect } from "vitest";
import {
  computeTwoPropC,
  computePermutationC,
  computeCMHC,
  computePermMANOVAC,
  computeClusterC,
} from "../comp/solvers16";

describe("solvers16 (preserved monolith-only solvers)", () => {
  it("two-sample proportion from label columns", () => {
    const r = computeTwoPropC({
      x: "yes,yes,yes,no,no,yes,yes,no,yes,no,no,yes",
      g: "g1,g1,g1,g1,g1,g1,g2,g2,g2,g2,g2,g2",
      success: "yes",
    });
    expect(r.steps.length).toBeGreaterThan(0);
    const p = r.summary!.data.find((d) => d[0] === "p-value");
    expect(typeof p?.[1]).toBe("string");
  });

  it("permutation test runs deterministically", () => {
    const r = computePermutationC({ x1: "1,2,3,4,5", x2: "6,7,8,9,10", iter: "200" });
    expect(r.steps.length).toBeGreaterThan(0);
  });

  it("Cochran-Mantel-Haenszel runs across strata", () => {
    const r = computeCMHC({
      o: "0,1,0,1,0,1,0,1",
      e: "0,0,1,1,0,0,1,1",
      s: "s1,s1,s1,s1,s2,s2,s2,s2",
    });
    expect(r.steps.length).toBeGreaterThan(0);
    expect(r.summary).not.toBeNull();
  });

  it("permutation MANOVA runs", () => {
    const r = computePermMANOVAC({
      rows: "1,2; 2,1; 5,6; 6,5; 9,9; 10,8",
      group: "a,a,b,b,c,c",
      iter: "100",
    });
    expect(r.steps.length).toBeGreaterThan(0);
  });

  it("k-means clustering runs on two variables", () => {
    const r = computeClusterC({
      rows: "1,1; 2,1; 1,2; 9,9; 10,9; 9,10",
      k: "2",
    });
    expect(r.steps.length).toBeGreaterThan(0);
    const total = r.summary!.data.find((d) => d[0] === "Total WSS");
    expect(typeof total?.[1]).toBe("string");
  });
});
