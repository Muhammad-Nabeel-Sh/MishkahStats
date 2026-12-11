import { describe, expect, it } from "vitest";
import { chartIllustration, hasIllustration } from "../chartIllustrations";
import { FALLBACK_CATALOG } from "../chartInfo";

const names = [...new Set(FALLBACK_CATALOG.flatMap((c) => c.charts))];

describe("chart illustrations", () => {
  it("every catalog chart has its own drawing", () => {
    for (const n of names) expect(hasIllustration(n), n).toBe(true);
    expect(new Set(names.map((n) => chartIllustration(n, "#4da3ff"))).size).toBe(87);
  });
  it("returns an svg in the given colour", () => {
    const s = chartIllustration("Histogram", "#123456");
    expect(s.startsWith("<svg")).toBe(true);
    expect(s).toContain('viewBox="0 0 120 72"');
    expect(s).toContain("#123456");
  });
  it("unknown chart gets the placeholder, still an svg", () => {
    expect(hasIllustration("Zz Plot")).toBe(false);
    expect(chartIllustration("Zz Plot", "#4da3ff").startsWith("<svg")).toBe(true);
  });
});
