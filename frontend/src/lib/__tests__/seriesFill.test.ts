import { describe, expect, it } from "vitest";
import { extendSeries } from "../seriesFill";

describe("extendSeries", () => {
  it("continues linear numbers", () => {
    expect(extendSeries(["1", "3"], 2)).toEqual(["5", "7"]);
    expect(extendSeries(["0.5", "1"], 2)).toEqual(["1.5", "2"]);
    expect(extendSeries(["0.1", "0.2"], 1)).toEqual(["0.3"]);
  });

  it("continues text with a trailing integer", () => {
    expect(extendSeries(["Week 1", "Week 2"], 2)).toEqual(["Week 3", "Week 4"]);
    expect(extendSeries(["Week 1"], 2)).toEqual(["Week 2", "Week 3"]);
  });

  it("copies a single number", () => {
    expect(extendSeries(["7"], 2)).toEqual(["7", "7"]);
  });

  it("continues dates by day and by month", () => {
    expect(extendSeries(["2026-01-30", "2026-01-31"], 2)).toEqual(["2026-02-01", "2026-02-02"]);
    expect(extendSeries(["2026-01-31", "2026-02-28"], 1)).toEqual(["2026-03-31"]);
    expect(extendSeries(["2026-01-15", "2026-03-15"], 1)).toEqual(["2026-05-15"]);
  });

  it("copies cyclically when there is no clear step", () => {
    expect(extendSeries(["1", "2", "4"], 3)).toEqual(["1", "2", "4"]);
    expect(extendSeries(["a", "1"], 3)).toEqual(["a", "1", "a"]);
  });

  it("swaps series and copy with toggle", () => {
    expect(extendSeries(["1", "3"], 2, { toggle: true })).toEqual(["1", "3"]);
    expect(extendSeries(["7"], 2, { toggle: true })).toEqual(["8", "9"]);
  });

  it("repeat is a plain cyclic copy", () => {
    expect(extendSeries(["1", "3"], 2, { repeat: true })).toEqual(["1", "3"]);
  });
});
