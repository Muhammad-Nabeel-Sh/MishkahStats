/**
 * Publication export: restyle any Plotly figure for print.
 *
 * The app's figures are designed for a dark screen. A journal figure is the
 * opposite: white background, black ink, a serif face, and — the part people
 * get wrong — text sized for the *physical* size the figure will be printed
 * at. So the user gives a width and height (mm / cm / in, or pixels) and a
 * resolution; the figure is laid out at that physical size with type set in
 * points, then rasterised at the requested DPI. An 85 mm single-column figure
 * and a 175 mm double-column one therefore both come out with readable 8–10 pt
 * text instead of the same layout shrunk or stretched.
 *
 * Everything here is pure (no DOM, no Plotly) so it can be unit-tested; the
 * dialog component does the rendering.
 */

export type LengthUnit = "mm" | "cm" | "in" | "px";

export interface PublicationSettings {
  width: number;
  height: number;
  unit: LengthUnit;
  /** Output resolution in dots per inch (raster formats and px sizes). */
  dpi: number;
  /** Base text size in points, or null to pick one from the figure width. */
  fontPt: number | null;
  fontFamily: string;
  includeTitle: boolean;
}

export const PUBLICATION_FONTS: { label: string; family: string }[] = [
  { label: "Times New Roman (serif)", family: '"Times New Roman", Times, "Liberation Serif", serif' },
  { label: "Georgia (serif)", family: 'Georgia, "Times New Roman", serif' },
  { label: "Palatino (serif)", family: '"Palatino Linotype", Palatino, "Book Antiqua", serif' },
  { label: "Cambria (serif)", family: 'Cambria, Georgia, serif' },
  { label: "Arial / Helvetica (sans)", family: 'Arial, Helvetica, "Liberation Sans", sans-serif' },
];

export const PUBLICATION_PRESETS: { label: string; width: number; height: number; unit: LengthUnit }[] = [
  { label: "Single column (85 × 65 mm)", width: 85, height: 65, unit: "mm" },
  { label: "1.5 column (120 × 85 mm)", width: 120, height: 85, unit: "mm" },
  { label: "Double column (175 × 110 mm)", width: 175, height: 110, unit: "mm" },
  { label: "Square (85 × 85 mm)", width: 85, height: 85, unit: "mm" },
  { label: "Slide 16:9 (254 × 143 mm)", width: 254, height: 143, unit: "mm" },
];

export const DEFAULT_PUBLICATION_SETTINGS: PublicationSettings = {
  width: 120,
  height: 85,
  unit: "mm",
  dpi: 300,
  fontPt: null,
  fontFamily: PUBLICATION_FONTS[0].family,
  includeTitle: true,
};

const CSS_DPI = 96; // CSS pixels per inch: the unit Plotly lays figures out in
const INK = "#111111";

export function toInches(value: number, unit: LengthUnit, dpi: number): number {
  if (unit === "mm") return value / 25.4;
  if (unit === "cm") return value / 2.54;
  if (unit === "in") return value;
  return value / dpi; // px: output pixels at the chosen resolution
}

/**
 * Base type size for a figure of this width. Journals ask for roughly 8 pt in
 * a single column up to 10 pt across a page; larger canvases (slides,
 * posters) scale up in proportion so the text keeps its share of the figure.
 */
export function autoFontPt(widthIn: number): number {
  if (widthIn <= 3.7) return 8;
  if (widthIn <= 5.5) return 9;
  if (widthIn <= 8) return 10;
  return Math.min(36, Math.round((10 * widthIn) / 8));
}

export interface PublicationGeometry {
  /** Figure size in CSS pixels — what Plotly lays out. */
  cssWidth: number;
  cssHeight: number;
  /** Multiplier from CSS pixels to output pixels. */
  scale: number;
  /** Raster output size. */
  pixelWidth: number;
  pixelHeight: number;
  widthIn: number;
  heightIn: number;
  fontPt: number;
  /** Base font size in CSS pixels. */
  fontPx: number;
}

export function publicationGeometry(s: PublicationSettings): PublicationGeometry {
  const dpi = clamp(s.dpi || 300, 72, 1200);
  const widthIn = Math.max(0.5, toInches(s.width, s.unit, dpi));
  const heightIn = Math.max(0.5, toInches(s.height, s.unit, dpi));
  const fontPt = s.fontPt && s.fontPt > 0 ? s.fontPt : autoFontPt(widthIn);
  const cssWidth = Math.round(widthIn * CSS_DPI);
  const cssHeight = Math.round(heightIn * CSS_DPI);
  const scale = dpi / CSS_DPI;
  return {
    cssWidth,
    cssHeight,
    scale,
    // Plotly truncates fractional output pixels, so report what it will write.
    pixelWidth: Math.floor(cssWidth * scale + 1e-6),
    pixelHeight: Math.floor(cssHeight * scale + 1e-6),
    widthIn,
    heightIn,
    fontPt,
    fontPx: (fontPt * CSS_DPI) / 72,
  };
}

function clamp(v: number, lo: number, hi: number): number {
  return Math.min(hi, Math.max(lo, v));
}

// ── colour handling ─────────────────────────────────────────────────────────

type RGBA = [number, number, number, number];

const NAMED: Record<string, RGBA> = {
  white: [255, 255, 255, 1], black: [0, 0, 0, 1], cyan: [0, 255, 255, 1], aqua: [0, 255, 255, 1],
  lime: [0, 255, 0, 1], yellow: [255, 255, 0, 1], gold: [255, 215, 0, 1], orange: [255, 165, 0, 1],
  gray: [128, 128, 128, 1], grey: [128, 128, 128, 1], lightgray: [211, 211, 211, 1],
  lightgrey: [211, 211, 211, 1], silver: [192, 192, 192, 1], magenta: [255, 0, 255, 1],
  red: [255, 0, 0, 1], green: [0, 128, 0, 1], blue: [0, 0, 255, 1],
};

export function parseColor(value: unknown): RGBA | null {
  if (typeof value !== "string") return null;
  const v = value.trim().toLowerCase();
  if (v in NAMED) return NAMED[v];
  let m = /^#([0-9a-f]{3,8})$/.exec(v);
  if (m) {
    const h = m[1];
    if (h.length === 3 || h.length === 4) {
      const c = h.split("").map((ch) => parseInt(ch + ch, 16));
      return [c[0], c[1], c[2], c.length === 4 ? c[3] / 255 : 1];
    }
    if (h.length === 6 || h.length === 8) {
      const c = [0, 2, 4, 6].filter((i) => i < h.length).map((i) => parseInt(h.slice(i, i + 2), 16));
      return [c[0], c[1], c[2], c.length === 4 ? c[3] / 255 : 1];
    }
    return null;
  }
  m = /^rgba?\(([^)]+)\)$/.exec(v);
  if (m) {
    const parts = m[1].split(",").map((p) => parseFloat(p));
    if (parts.length >= 3 && parts.slice(0, 3).every((n) => Number.isFinite(n))) {
      return [parts[0], parts[1], parts[2], Number.isFinite(parts[3]) ? parts[3] : 1];
    }
  }
  return null;
}

/** Perceived brightness, 0 (black) to 1 (white). */
export function luminance([r, g, b]: RGBA): number {
  return (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255;
}

function fmt([r, g, b, a]: RGBA): string {
  const c = [r, g, b].map((n) => Math.round(clamp(n, 0, 255)));
  return a >= 1 ? `rgb(${c[0]},${c[1]},${c[2]})` : `rgba(${c[0]},${c[1]},${c[2]},${+a.toFixed(3)})`;
}

/**
 * Make a colour that was chosen to show up on a dark background legible on
 * white. Dark colours pass through. Light neutrals (white, pale grey) become
 * near-black; light hues (cyan, lime, yellow) keep their hue but darken.
 */
export function inkColor(value: unknown, threshold = 0.6): unknown {
  const c = parseColor(value);
  if (!c) return value;
  const lum = luminance(c);
  if (lum <= threshold) return value;
  const [r, g, b, a] = c;
  const alpha = a < 1 ? Math.max(a, 0.6) : 1;
  if (Math.max(r, g, b) - Math.min(r, g, b) < 40) return fmt([40, 40, 40, alpha]);
  const f = 0.38 / lum;
  return fmt([r * f, g * f, b * f, alpha]);
}

// ── layout transform ────────────────────────────────────────────────────────

type Obj = Record<string, unknown>;

function isObj(v: unknown): v is Obj {
  return typeof v === "object" && v !== null && !Array.isArray(v);
}

function sub(parent: Obj, key: string): Obj {
  if (!isObj(parent[key])) parent[key] = {};
  return parent[key] as Obj;
}

/** Plotly accepts `title: "text"`; normalise to `{ text }` so a font can be set. */
function titleObj(parent: Obj): Obj {
  if (typeof parent.title === "string") parent.title = { text: parent.title };
  return sub(parent, "title");
}

interface Sizes {
  base: number;
  title: number;
  axisTitle: number;
  tick: number;
  legend: number;
  note: number;
  traceText: number;
}

function sizesFor(fontPx: number): Sizes {
  const r = (k: number) => Math.round(fontPx * k * 10) / 10;
  return { base: r(1), title: r(1.2), axisTitle: r(1), tick: r(0.88), legend: r(0.88), note: r(0.88), traceText: r(0.82) };
}

const GRID = "#e2e2e2";
const ZERO = "#b0b0b0";

/** Recolour every colour-bearing key under a layout node for a white page. */
function recolorLayout(node: unknown, family: string, fontPx: number): void {
  if (Array.isArray(node)) {
    for (const item of node) recolorLayout(item, family, fontPx);
    return;
  }
  if (!isObj(node)) return;
  for (const [key, value] of Object.entries(node)) {
    if (key === "gridcolor" || key === "minorgridcolor") node[key] = GRID;
    else if (key === "zerolinecolor") node[key] = ZERO;
    else if (key === "linecolor" || key === "tickcolor" || key === "outlinecolor") node[key] = INK;
    else if (key === "backgroundcolor") node[key] = "#ffffff";
    else if (key === "bgcolor") {
      // Boxes drawn for a dark theme (legend, callouts) become paper-coloured.
      const c = parseColor(value);
      if (!c || luminance(c) < 0.7 || c[3] < 0.5) node[key] = "rgba(255,255,255,0.9)";
    } else if (key === "bordercolor") {
      const c = parseColor(value);
      node[key] = c && c[3] < 0.3 ? "rgba(0,0,0,0)" : "#8a8a8a";
    } else if (key === "color" || key === "arrowcolor") {
      node[key] = inkColor(value);
    } else if (key === "font" || key.endsWith("font")) {
      if (isObj(value)) {
        value.family = family;
        value.size = fontPx; // the specific roles (title, ticks, ...) are set after
        value.color = "color" in value ? inkColor(value.color, 0.45) : INK;
      }
    } else {
      recolorLayout(value, family, fontPx);
    }
  }
}

function recolorTrace(node: unknown, family: string, textPx: number, tickPx: number): void {
  if (Array.isArray(node)) {
    for (const item of node) recolorTrace(item, family, textPx, tickPx);
    return;
  }
  if (!isObj(node) || "bdata" in node) return;
  for (const [key, value] of Object.entries(node)) {
    if (key === "hoverlabel") {
      delete node[key];
    } else if (key === "font" || key.endsWith("font")) {
      if (isObj(value)) {
        value.family = family;
        value.size = key === "tickfont" ? tickPx : textPx;
        // Let Plotly pick black or white for labels drawn inside bars/sectors.
        delete value.color;
      }
    } else if (key === "color" && typeof value === "string") {
      node[key] = inkColor(value, 0.85); // only near-white lines/markers
    } else if (key === "outlinecolor" || key === "tickcolor") {
      node[key] = INK;
    } else if (key === "bgcolor" || key === "bordercolor") {
      delete node[key];
    } else {
      recolorTrace(value, family, textPx, tickPx);
    }
  }
}

const AXIS_KEY = /^[xy]axis\d*$/;

/**
 * Return a restyled deep copy of a figure for print. The input is not
 * modified.
 */
export function publicationFigure(
  data: unknown,
  layout: unknown,
  settings: PublicationSettings,
): { data: unknown[]; layout: Obj; geometry: PublicationGeometry } {
  const geometry = publicationGeometry(settings);
  const size = sizesFor(geometry.fontPx);
  const family = settings.fontFamily || PUBLICATION_FONTS[0].family;
  const outData = JSON.parse(JSON.stringify(Array.isArray(data) ? data : [])) as unknown[];
  const out = JSON.parse(JSON.stringify(isObj(layout) ? layout : {})) as Obj;

  const originalMargin = isObj(out.margin) ? (out.margin as Obj) : {};

  // The figure's own template is usually plotly_dark (several hundred dark
  // defaults); replace it outright so nothing dark leaks through.
  out.template = {
    layout: {
      colorway: ["#1f77b4", "#d62728", "#2ca02c", "#ff7f0e", "#9467bd", "#8c564b", "#17becf", "#7f7f7f", "#bcbd22", "#e377c2"],
      font: { family, size: size.base, color: INK },
    },
  };

  const printTemplate = out.template;
  delete out.template;
  recolorLayout(out, family, size.note);
  out.template = printTemplate;

  out.paper_bgcolor = "#ffffff";
  out.plot_bgcolor = "#ffffff";
  out.font = { family, size: size.base, color: INK };
  out.width = geometry.cssWidth;
  out.height = geometry.cssHeight;
  out.autosize = false;
  delete out.uirevision;
  delete out.hoverlabel;

  // Title
  const hasTitleText = isObj(out.title) ? !!(out.title as Obj).text : !!out.title;
  if (!settings.includeTitle || !hasTitleText) {
    delete out.title;
  } else {
    const t = titleObj(out);
    t.font = { family, size: size.title, color: INK };
    t.x = 0.5;
    t.xanchor = "center";
  }
  const showTitle = "title" in out;

  // Cartesian axes: black frame lines, outward ticks, light grid, room for labels.
  for (const key of Object.keys(out)) {
    if (!AXIS_KEY.test(key) || !isObj(out[key])) continue;
    const ax = out[key] as Obj;
    Object.assign(ax, {
      showline: true, linecolor: INK, linewidth: 1,
      ticks: ax.ticks === "inside" ? "inside" : "outside", tickcolor: INK, ticklen: Math.round(size.base * 0.35),
      tickwidth: 1, gridcolor: GRID, gridwidth: 0.6, zerolinecolor: ZERO, zerolinewidth: 0.8,
      automargin: true,
    });
    ax.tickfont = { family, size: size.tick, color: INK };
    const t = titleObj(ax);
    t.font = { family, size: size.axisTitle, color: INK };
    t.standoff = Math.round(size.base * 0.6);
  }
  if (!Object.keys(out).some((k) => AXIS_KEY.test(k))) {
    // Figures that never mention their axes still get the print styling.
    for (const key of ["xaxis", "yaxis"]) {
      out[key] = {
        showline: true, linecolor: INK, linewidth: 1, ticks: "outside", tickcolor: INK,
        gridcolor: GRID, zerolinecolor: ZERO, automargin: true,
        tickfont: { family, size: size.tick, color: INK },
        title: { font: { family, size: size.axisTitle, color: INK } },
      };
    }
  }

  // 3-D scenes and polar plots
  for (const key of Object.keys(out)) {
    if (/^scene\d*$/.test(key) && isObj(out[key])) {
      const scene = out[key] as Obj;
      for (const a of ["xaxis", "yaxis", "zaxis"]) {
        const ax = sub(scene, a);
        Object.assign(ax, { backgroundcolor: "#ffffff", gridcolor: "#cfcfcf", linecolor: INK, color: INK, showbackground: true });
        ax.tickfont = { family, size: size.tick, color: INK };
        titleObj(ax).font = { family, size: size.axisTitle, color: INK };
      }
    }
    if (/^polar\d*$/.test(key) && isObj(out[key])) {
      const polar = out[key] as Obj;
      polar.bgcolor = "#ffffff";
      for (const a of ["radialaxis", "angularaxis"]) {
        const ax = sub(polar, a);
        Object.assign(ax, { gridcolor: GRID, linecolor: INK, color: INK });
        ax.tickfont = { family, size: size.tick, color: INK };
      }
    }
    if (/^coloraxis\d*$/.test(key) && isObj(out[key])) {
      const bar = sub(out[key] as Obj, "colorbar");
      bar.tickfont = { family, size: size.tick, color: INK };
      bar.outlinecolor = INK;
      bar.thickness = Math.round(size.base * 1.1);
      titleObj(bar).font = { family, size: size.legend, color: INK };
    }
  }

  // Legend
  const legend = sub(out, "legend");
  legend.font = { family, size: size.legend, color: INK };
  legend.bgcolor = "rgba(255,255,255,0.85)";
  legend.bordercolor = "rgba(0,0,0,0)";
  if (isObj(legend.title)) (legend.title as Obj).font = { family, size: size.legend, color: INK };
  legend.tracegroupgap = Math.round(size.base * 0.3);

  // Notes: annotations (including subplot titles) and their callout boxes
  if (Array.isArray(out.annotations)) {
    for (const ann of out.annotations) {
      if (!isObj(ann)) continue;
      const font = sub(ann, "font");
      font.family = family;
      font.size = size.note;
      font.color = "color" in font ? inkColor(font.color, 0.45) : INK;
      if ("arrowwidth" in ann) ann.arrowwidth = 1;
    }
  }

  // Margins sized from the type, plus whatever axis labels need (automargin).
  const legendOnTop = legend.orientation === "h" && typeof legend.y === "number" && legend.y >= 1;
  const legendBelow = legend.orientation === "h" && typeof legend.y === "number" && legend.y < 0;
  const rightLabels = typeof originalMargin.r === "number" && originalMargin.r > 60;
  out.margin = {
    l: Math.round(size.base * 3.6),
    r: Math.round(rightLabels ? size.base * 6.5 : size.base * 1.2),
    t: Math.round(size.base * ((showTitle ? 2.6 : 0.9) + (legendOnTop && out.showlegend !== false ? 1.8 : 0))),
    b: Math.round(size.base * (3.2 + (legendBelow && out.showlegend !== false ? 1.8 : 0))),
    pad: 0,
  };

  for (const trace of outData) recolorTrace(trace, family, size.traceText, size.tick);

  return { data: outData, layout: out, geometry };
}

// ── file helpers ────────────────────────────────────────────────────────────

const CRC_TABLE = (() => {
  const table = new Uint32Array(256);
  for (let n = 0; n < 256; n++) {
    let c = n;
    for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
    table[n] = c >>> 0;
  }
  return table;
})();

function crc32(bytes: Uint8Array): number {
  let c = 0xffffffff;
  for (let i = 0; i < bytes.length; i++) c = CRC_TABLE[(c ^ bytes[i]) & 0xff] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
}

/**
 * Record the resolution inside a PNG (pHYs chunk) so layout software places
 * it at the intended physical size instead of assuming 72 or 96 dpi.
 */
export function setPngDpi(png: Uint8Array, dpi: number): Uint8Array {
  const sig = [137, 80, 78, 71, 13, 10, 26, 10];
  if (png.length < 33 || sig.some((b, i) => png[i] !== b)) return png;
  const ppm = Math.round(dpi / 0.0254);
  const chunk = new Uint8Array(21); // length(4) type(4) data(9) crc(4)
  const view = new DataView(chunk.buffer);
  view.setUint32(0, 9);
  chunk.set([112, 72, 89, 115], 4); // "pHYs"
  view.setUint32(8, ppm);
  view.setUint32(12, ppm);
  chunk[16] = 1; // unit: metre
  view.setUint32(17, crc32(chunk.subarray(4, 17)));
  const ihdrEnd = 8 + 8 + 13 + 4; // signature + IHDR header + IHDR data + crc
  const out = new Uint8Array(png.length + chunk.length);
  out.set(png.subarray(0, ihdrEnd), 0);
  out.set(chunk, ihdrEnd);
  out.set(png.subarray(ihdrEnd), ihdrEnd + chunk.length);
  return out;
}

/** Give an SVG its physical size so it imports at the size that was asked for. */
export function setSvgPhysicalSize(svg: string, widthIn: number, heightIn: number): string {
  const open = /<svg\b[^>]*>/.exec(svg);
  if (!open) return svg;
  const mm = (inches: number) => `${+(inches * 25.4).toFixed(2)}mm`;
  let tag = open[0];
  const w = /\swidth="([\d.]+)(?:px)?"/.exec(tag);
  const h = /\sheight="([\d.]+)(?:px)?"/.exec(tag);
  if (!w || !h) return svg;
  if (!/\sviewBox=/.test(tag)) tag = tag.replace(/>$/, ` viewBox="0 0 ${w[1]} ${h[1]}">`);
  tag = tag.replace(w[0], ` width="${mm(widthIn)}"`).replace(h[0], ` height="${mm(heightIn)}"`);
  return svg.replace(open[0], tag);
}
