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

  it("never invents a step for numeric-looking text", () => {
    expect(extendSeries([".5"], 2, { toggle: true })).toEqual([".5", ".5"]);
    expect(extendSeries([".5", ".6"], 2)).toEqual([".5", ".6"]);
    expect(extendSeries(["1e3"], 2)).toEqual(["1e3", "1e3"]);
    expect(extendSeries(["1,5"], 2)).toEqual(["1,5", "1,5"]);
    expect(extendSeries(["v1.5"], 2)).toEqual(["v1.5", "v1.5"]);
    expect(extendSeries(["2026-02-30"], 2)).toEqual(["2026-02-30", "2026-02-30"]);
    expect(extendSeries(["10:00"], 2)).toEqual(["10:00", "10:00"]);
  });

  it("keeps zero padding on integer IDs", () => {
    expect(extendSeries(["001", "002"], 2)).toEqual(["003", "004"]);
    expect(extendSeries(["007"], 2, { toggle: true })).toEqual(["008", "009"]);
    expect(extendSeries(["007"], 2)).toEqual(["007", "007"]);
    expect(extendSeries(["Item 01", "Item 02"], 2)).toEqual(["Item 03", "Item 04"]);
  });

  it("handles descending, negative, empty and zero counts", () => {
    expect(extendSeries(["5", "3"], 2)).toEqual(["1", "-1"]);
    expect(extendSeries(["-3", "-2"], 2)).toEqual(["-1", "0"]);
    expect(extendSeries(["1", "3"], 0)).toEqual([]);
    expect(extendSeries(["1", "3"], -2)).toEqual([]);
    expect(extendSeries(["1", ""], 3)).toEqual(["1", "", "1"]);
    expect(extendSeries([""], 2)).toEqual(["", ""]);
  });

  it("continues three month-end dates", () => {
    expect(extendSeries(["2026-01-31", "2026-02-28", "2026-03-31"], 2)).toEqual([
      "2026-04-30",
      "2026-05-31",
    ]);
  });

  it("toggle on text and dates", () => {
    expect(extendSeries(["Week 1", "Week 2"], 2, { toggle: true })).toEqual(["Week 1", "Week 2"]);
    expect(extendSeries(["Week 1"], 2, { toggle: true })).toEqual(["Week 1", "Week 1"]);
    expect(extendSeries(["2026-01-30", "2026-01-31"], 2, { toggle: true })).toEqual([
      "2026-01-30",
      "2026-01-31",
    ]);
  });

  it("a single date continues by day; Ctrl copies", () => {
    expect(extendSeries(["2026-01-31"], 2)).toEqual(["2026-02-01", "2026-02-02"]);
    expect(extendSeries(["2026-01-31"], 2, { toggle: true })).toEqual(["2026-01-31", "2026-01-31"]);
  });
});
