import { describe, it, expect } from "vitest";
import {
  parseNums,
  fmt,
  rankdata,
  comb,
  normalCDF,
  normalInvCDF,
  chi2CDF,
  chi2PPF,
  fCDF,
  tCDF,
  tPPF,
  binomCDF,
  gammaln,
  effectSizeLabel,
  toCsv,
} from "../math";

describe("parseNums", () => {
  it("parses comma-separated numbers and ignores whitespace", () => {
    expect(parseNums("1, 2,3 ,4")).toEqual([1, 2, 3, 4]);
  });
  it("drops non-numeric tokens", () => {
    expect(parseNums("1, abc, 2.5, , 7")).toEqual([1, 2.5, 7]);
  });
  it("returns empty array for empty input", () => {
    expect(parseNums("")).toEqual([]);
  });
});

describe("fmt", () => {
  it("formats to 4 decimals by default", () => {
    expect(fmt(0.5)).toBe("0.5000");
    expect(fmt(Math.PI, 2)).toBe("3.14");
  });
});

describe("rankdata", () => {
  it("assigns average ranks for ties", () => {
    expect(rankdata([10, 20, 20, 30])).toEqual([1, 2.5, 2.5, 4]);
  });
  it("returns original order", () => {
    expect(rankdata([3, 1, 2])).toEqual([3, 1, 2]);
  });
});

describe("comb", () => {
  it("computes binomial coefficients", () => {
    expect(comb(5, 2)).toBe(10);
    expect(comb(5, 0)).toBe(1);
    expect(comb(5, 5)).toBe(1);
    expect(comb(10, 3)).toBe(120);
  });
});

describe("normalCDF", () => {
  it("is ~0.5 at zero (within approximation tolerance)", () => {
    expect(normalCDF(0)).toBeCloseTo(0.5, 8);
  });
  it("is ~0.975 at 1.96", () => {
    expect(normalCDF(1.96)).toBeCloseTo(0.975, 3);
  });
  it("is symmetric for negative tail", () => {
    expect(normalCDF(-1.96)).toBeCloseTo(0.025, 3);
  });
});

describe("normalInvCDF", () => {
  it("inverts normalCDF", () => {
    expect(normalInvCDF(0.975)).toBeCloseTo(1.96, 2);
    expect(normalInvCDF(0.5)).toBeCloseTo(0, 6);
  });
});

describe("chi2CDF / chi2PPF", () => {
  it("matches the 0.95 critical value for df=1 (3.841)", () => {
    expect(chi2CDF(3.841, 1)).toBeCloseTo(0.95, 3);
    expect(chi2PPF(0.95, 1)).toBeCloseTo(3.841, 2);
  });
});

describe("tCDF / tPPF", () => {
  it("is 0.5 at zero", () => {
    expect(tCDF(0, 10)).toBeCloseTo(0.5, 10);
  });
  it("matches 0.95 one-sided critical value for df=10 (~1.812)", () => {
    expect(tCDF(1.812, 10)).toBeCloseTo(0.95, 3);
    expect(tPPF(0.95, 10)).toBeCloseTo(1.812, 2);
  });
});

describe("fCDF", () => {
  it("matches the 0.95 critical value for F(2,30) (~3.316)", () => {
    expect(fCDF(3.316, 2, 30)).toBeCloseTo(0.95, 3);
  });
});

describe("binomCDF", () => {
  it("matches cumulative Bin(10, 0.5) at k=3", () => {
    expect(binomCDF(3, 10, 0.5)).toBeCloseTo(176 / 1024, 8);
  });
});

describe("gammaln", () => {
  it("matches ln(4!) = ln(24)", () => {
    expect(gammaln(5)).toBeCloseTo(Math.log(24), 6);
  });
});

describe("effectSizeLabel", () => {
  it("labels by absolute magnitude", () => {
    expect(effectSizeLabel(0.1)).toBe("negligible");
    expect(effectSizeLabel(0.3)).toBe("small");
    expect(effectSizeLabel(0.6)).toBe("medium");
    expect(effectSizeLabel(0.9)).toBe("large");
    expect(effectSizeLabel(-0.6)).toBe("medium");
  });
});

describe("toCsv", () => {
  it("joins header and rows", () => {
    expect(toCsv(["a", "b"], [[1, 2]])).toBe("a,b\n1,2");
  });
  it("escapes commas and quotes", () => {
    expect(toCsv(["x"], [['a,b'], ['q"t']])).toBe('x\n"a,b"\n"q""t"');
  });
});