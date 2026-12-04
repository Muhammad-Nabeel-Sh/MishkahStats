import { describe, expect, it } from "vitest";
import {
  DEFAULT_PUBLICATION_SETTINGS,
  autoFontPt,
  inkColor,
  luminance,
  parseColor,
  publicationFigure,
  publicationGeometry,
  setPngDpi,
  setSvgPhysicalSize,
  type PublicationSettings,
} from "./publicationFigure";

const settings = (over: Partial<PublicationSettings> = {}): PublicationSettings => ({
  ...DEFAULT_PUBLICATION_SETTINGS,
  ...over,
});

const darkFigure = () => ({
  data: [
    {
      type: "scatter", x: [1, 2], y: [3, 4], name: "A",
      line: { color: "white" }, marker: { color: "#4C78A8" },
      textfont: { color: "#ffffff", size: 30 },
      hoverlabel: { bgcolor: "#23263a" },
      y2: { bdata: "AAAA", dtype: "f8" },
    },
  ],
  layout: {
    template: { layout: { paper_bgcolor: "rgb(17,17,17)", font: { color: "#f2f5fa" } } },
    paper_bgcolor: "rgba(0,0,0,0)",
    title: { text: "My title", font: { color: "#FFFFFF", size: 18, family: "Arial" } },
    xaxis: {
      title: { text: "Dose", font: { color: "#CCCCCC" } },
      tickfont: { color: "#AAAAAA" },
      linecolor: "rgba(255,255,255,0.2)",
    },
    yaxis: { title: "Response" },
    yaxis2: { gridcolor: "#283442" },
    legend: { bgcolor: "rgba(20,23,32,0.72)", font: { color: "#CCCCCC" }, orientation: "h", y: 1.12 },
    annotations: [
      { text: "y = 2x", font: { color: "orange", size: 11 }, bgcolor: "rgba(0,0,0,0.5)", bordercolor: "orange" },
    ],
    shapes: [{ type: "line", line: { color: "cyan" } }, { type: "line", line: { color: "#d62728" } }],
    margin: { l: 60, r: 30, t: 60, b: 60 },
    height: 550,
    uirevision: "x",
  },
});

describe("publicationGeometry", () => {
  it("lays the figure out at its physical size and rasterises at the DPI", () => {
    const g = publicationGeometry(settings({ width: 85, height: 65, unit: "mm", dpi: 300 }));
    expect(g.cssWidth).toBe(Math.round((85 / 25.4) * 96));
    expect(g.pixelWidth).toBe(Math.round(g.cssWidth * (300 / 96)));
    expect(g.pixelWidth).toBeGreaterThan(1000);
    expect(g.fontPt).toBe(8);
    expect(g.fontPx).toBeCloseTo((8 * 96) / 72);
  });

  it("treats px as output pixels at the chosen resolution", () => {
    const g = publicationGeometry(settings({ width: 1800, height: 1200, unit: "px", dpi: 300 }));
    expect(g.widthIn).toBeCloseTo(6);
    expect(g.pixelWidth).toBe(1800);
    expect(g.pixelHeight).toBe(1200);
  });

  it("units agree", () => {
    const mm = publicationGeometry(settings({ width: 254, height: 127, unit: "mm" }));
    const cm = publicationGeometry(settings({ width: 25.4, height: 12.7, unit: "cm" }));
    const inch = publicationGeometry(settings({ width: 10, height: 5, unit: "in" }));
    expect(mm.cssWidth).toBe(cm.cssWidth);
    expect(mm.cssWidth).toBe(inch.cssWidth);
  });

  it("text grows with the figure but never drops below journal minimums", () => {
    expect(autoFontPt(3.35)).toBe(8);
    expect(autoFontPt(4.7)).toBe(9);
    expect(autoFontPt(6.9)).toBe(10);
    expect(autoFontPt(16)).toBe(20);
    const sizes = [2, 3.5, 5, 7, 10, 20].map(autoFontPt);
    expect([...sizes].sort((a, b) => a - b)).toEqual(sizes);
  });

  it("an explicit text size wins over the automatic one", () => {
    expect(publicationGeometry(settings({ fontPt: 12 })).fontPt).toBe(12);
  });
});

describe("colours", () => {
  it("parses the formats the engine emits", () => {
    expect(parseColor("#fff")).toEqual([255, 255, 255, 1]);
    expect(parseColor("#4C78A8")).toEqual([76, 120, 168, 1]);
    expect(parseColor("rgba(255,255,255,0.2)")).toEqual([255, 255, 255, 0.2]);
    expect(parseColor("cyan")).toEqual([0, 255, 255, 1]);
    expect(parseColor("not-a-colour")).toBeNull();
    expect(parseColor(["#fff"])).toBeNull();
  });

  it("darkens only colours that would vanish on white", () => {
    expect(inkColor("#d62728")).toBe("#d62728");
    expect(inkColor("#4C78A8")).toBe("#4C78A8");
    for (const light of ["white", "#FFFFFF", "cyan", "lime", "yellow", "rgba(255,255,255,0.2)", "#CCCCCC"]) {
      const out = parseColor(inkColor(light));
      expect(out, light).not.toBeNull();
      expect(luminance(out!), light).toBeLessThan(0.45);
    }
  });

  it("keeps the hue of light colours", () => {
    const [r, g, b] = parseColor(inkColor("cyan"))!;
    expect(r).toBeLessThan(g);
    expect(g).toBe(b);
  });
});

describe("publicationFigure", () => {
  it("does not modify the figure on screen", () => {
    const fig = darkFigure();
    const before = JSON.stringify(fig);
    publicationFigure(fig.data, fig.layout, settings());
    expect(JSON.stringify(fig)).toBe(before);
  });

  it("produces a white page with dark serif type at the requested size", () => {
    const fig = darkFigure();
    const { layout, geometry } = publicationFigure(fig.data, fig.layout, settings({ width: 85, height: 65 }));
    expect(layout.paper_bgcolor).toBe("#ffffff");
    expect(layout.plot_bgcolor).toBe("#ffffff");
    expect(layout.width).toBe(geometry.cssWidth);
    expect(layout.height).toBe(geometry.cssHeight);
    expect(layout.autosize).toBe(false);
    expect(layout.uirevision).toBeUndefined();
    expect(JSON.stringify(layout.template)).not.toContain("17,17,17");
    const font = layout.font as { family: string; size: number; color: string };
    expect(font.family).toContain("serif");
    expect(font.size).toBeCloseTo(geometry.fontPx, 1);
  });

  it("leaves no light text or light axis lines anywhere in the layout", () => {
    const fig = darkFigure();
    const { layout } = publicationFigure(fig.data, fig.layout, settings());
    const seen: string[] = [];
    const walk = (node: unknown, path: string): void => {
      if (Array.isArray(node)) {
        node.forEach((n, i) => walk(n, `${path}[${i}]`));
        return;
      }
      if (typeof node !== "object" || node === null) return;
      for (const [k, v] of Object.entries(node)) {
        const here = `${path}.${k}`;
        if (/font$/.test(k) && typeof v === "object" && v !== null) {
          const f = v as { color?: string; family?: string; size?: number };
          expect(f.family, here).toContain("serif");
          expect(f.size, here).toBeGreaterThan(6);
          const c = parseColor(f.color);
          expect(c, here).not.toBeNull();
          expect(luminance(c!), here).toBeLessThan(0.5);
          seen.push(here);
        } else if (k === "linecolor" || k === "tickcolor") {
          expect(luminance(parseColor(v)!), here).toBeLessThan(0.3);
        } else if (k !== "template") walk(v, here);
      }
    };
    walk(layout, "layout");
    expect(seen).toEqual(expect.arrayContaining([
      "layout.font", "layout.title.font", "layout.xaxis.title.font", "layout.xaxis.tickfont",
      "layout.yaxis.title.font", "layout.yaxis2.tickfont", "layout.legend.font", "layout.annotations[0].font",
    ]));
  });

  it("sizes type by role: title > axis titles > ticks", () => {
    const fig = darkFigure();
    const { layout } = publicationFigure(fig.data, fig.layout, settings());
    const title = (layout.title as any).font.size;
    const axis = (layout.xaxis as any).title.font.size;
    const tick = (layout.xaxis as any).tickfont.size;
    expect(title).toBeGreaterThan(axis);
    expect(axis).toBeGreaterThan(tick);
    expect((layout.yaxis as any).title.text).toBe("Response");
  });

  it("scales type with the figure", () => {
    const fig = darkFigure();
    const small = publicationFigure(fig.data, fig.layout, settings({ width: 85, height: 65 }));
    const large = publicationFigure(fig.data, fig.layout, settings({ width: 400, height: 250 }));
    expect((large.layout.font as any).size).toBeGreaterThan((small.layout.font as any).size);
    expect((large.layout.margin as any).l).toBeGreaterThan((small.layout.margin as any).l);
  });

  it("recolours reference lines and callouts for white paper", () => {
    const fig = darkFigure();
    const { layout } = publicationFigure(fig.data, fig.layout, settings());
    const shapes = layout.shapes as { line: { color: string } }[];
    expect(luminance(parseColor(shapes[0].line.color)!)).toBeLessThan(0.45);
    expect(shapes[1].line.color).toBe("#d62728");
    const ann = (layout.annotations as any[])[0];
    expect(luminance(parseColor(ann.bgcolor)!)).toBeGreaterThan(0.9);
    expect((layout.legend as any).bgcolor).toContain("255,255,255");
    expect((layout.xaxis as any).gridcolor).not.toBe("#283442");
    expect((layout.yaxis2 as any).gridcolor).not.toBe("#283442");
    expect((layout.xaxis as any).automargin).toBe(true);
  });

  it("can drop the title for a captioned figure", () => {
    const fig = darkFigure();
    const withTitle = publicationFigure(fig.data, fig.layout, settings({ includeTitle: true }));
    const without = publicationFigure(fig.data, fig.layout, settings({ includeTitle: false }));
    expect((withTitle.layout.title as any).text).toBe("My title");
    expect(without.layout.title).toBeUndefined();
    expect((without.layout.margin as any).t).toBeLessThan((withTitle.layout.margin as any).t);
  });

  it("restyles traces without touching their data", () => {
    const fig = darkFigure();
    const { data } = publicationFigure(fig.data, fig.layout, settings());
    const t = data[0] as any;
    expect(t.x).toEqual([1, 2]);
    expect(t.y2).toEqual({ bdata: "AAAA", dtype: "f8" });
    expect(t.marker.color).toBe("#4C78A8");
    expect(luminance(parseColor(t.line.color)!)).toBeLessThan(0.45);
    expect(t.textfont.family).toContain("serif");
    expect(t.textfont.color).toBeUndefined();
    expect(t.textfont.size).toBeLessThan(30);
    expect(t.hoverlabel).toBeUndefined();
  });

  it("handles an empty or axis-less figure", () => {
    const { layout, data } = publicationFigure(undefined, undefined, settings());
    expect(data).toEqual([]);
    expect((layout.xaxis as any).showline).toBe(true);
  });
});

describe("file helpers", () => {
  // Smallest valid PNG: signature + IHDR + IDAT + IEND.
  const png = Uint8Array.from(
    atob("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="),
    (c) => c.charCodeAt(0),
  );

  it("writes the resolution into a PNG", () => {
    const out = setPngDpi(png, 300);
    expect(out.length).toBe(png.length + 21);
    expect(String.fromCharCode(...out.subarray(37, 41))).toBe("pHYs");
    const view = new DataView(out.buffer, out.byteOffset);
    expect(view.getUint32(41)).toBe(11811); // 300 dpi in pixels per metre
    expect(out[49]).toBe(1);
    expect(Array.from(out.subarray(0, 33))).toEqual(Array.from(png.subarray(0, 33)));
    expect(Array.from(out.subarray(out.length - 12))).toEqual(Array.from(png.subarray(png.length - 12)));
  });

  it("leaves non-PNG bytes alone", () => {
    const junk = new Uint8Array([1, 2, 3]);
    expect(setPngDpi(junk, 300)).toBe(junk);
  });

  it("gives an SVG its physical size and keeps it scalable", () => {
    const svg =
      '<svg class="main-svg" xmlns="http://www.w3.org/2000/svg" width="321" height="246" style="">' + "<g/></svg>";
    const out = setSvgPhysicalSize(svg, 85 / 25.4, 65 / 25.4);
    expect(out).toContain('width="85mm"');
    expect(out).toContain('height="65mm"');
    expect(out).toContain('viewBox="0 0 321 246"');
    expect(setSvgPhysicalSize("<div/>", 1, 1)).toBe("<div/>");
  });
});
