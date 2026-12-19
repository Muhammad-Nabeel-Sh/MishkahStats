import { describe, expect, it } from "vitest";
import { withoutWebGL } from "../webglFallback";

const splom = {
  type: "splom",
  name: "g",
  dimensions: [
    { label: "a", values: [1, 2, 3] },
    { label: "b", values: [4, 5, 6] },
    { label: "c", values: [7, 8, 9] },
  ],
  marker: { color: "red" },
};

describe("withoutWebGL", () => {
  it("leaves figures alone when WebGL works", () => {
    const data = [splom];
    expect(withoutWebGL(data, {}, true).data).toBe(data);
  });

  it("turns a splom into a scatter grid with histograms on the diagonal", () => {
    const { data, layout } = withoutWebGL<any[], any>([splom], { xaxis: { gridcolor: "#333" } }, false);
    expect(data).toHaveLength(9);
    expect(data.some((t) => t.type === "splom")).toBe(false);
    const diag = data.filter((t) => t.type === "histogram");
    expect(diag.map((t) => t.x)).toEqual([[1, 2, 3], [4, 5, 6], [7, 8, 9]]);
    // Row 1 (b), column 0 (a): x is a, y is b, on the 4th axis pair.
    const cell = data[3];
    expect(cell).toMatchObject({ type: "scatter", x: [1, 2, 3], y: [4, 5, 6], xaxis: "x4", yaxis: "y4" });
    expect((layout as any).xaxis4.anchor).toBe("y4");
    expect((layout as any).xaxis7.title.text).toBe("a");
    expect((layout as any).yaxis4.title.text).toBe("b");
    expect((layout as any).xaxis.gridcolor).toBe("#333");
  });

  it("draws WebGL scatters as ordinary scatters", () => {
    const { data } = withoutWebGL<any[], any>([{ type: "scattergl", x: [1] }, { type: "bar" }], {}, false);
    expect(data.map((t) => t.type)).toEqual(["scatter", "bar"]);
  });
});
