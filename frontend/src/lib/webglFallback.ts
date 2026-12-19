// Plotly draws some trace types only with WebGL (splom, scattergl, scatterpolargl).
// Virtual machines, remote desktops and machines without a working graphics driver
// often have no WebGL, and Plotly then shows "WebGL is not supported" instead of the
// chart. withoutWebGL() swaps those traces for their SVG equivalents; a splom becomes
// a grid of scatter plots with histograms on the diagonal.

type Trace = Record<string, any>;
type Layout = Record<string, any>;

let cached: boolean | undefined;

export function hasWebGL(): boolean {
  if (cached !== undefined) return cached;
  try {
    const c = document.createElement("canvas");
    cached = !!(c.getContext("webgl2") || c.getContext("webgl") || c.getContext("experimental-webgl"));
  } catch {
    cached = false;
  }
  return cached;
}

const SVG_TYPE: Record<string, string> = { scattergl: "scatter", scatterpolargl: "scatterpolar" };

const axisName = (k: number, letter: "x" | "y") => (k === 1 ? letter : `${letter}${k}`);
const axisKey = (k: number, letter: "x" | "y") => (k === 1 ? `${letter}axis` : `${letter}axis${k}`);

function splomToGrid(sploms: Trace[], others: Trace[], layout: Layout): { data: Trace[]; layout: Layout } {
  const dims: Trace[] = (sploms[0].dimensions ?? []).filter((d: Trace) => d.visible !== false);
  const n = dims.length;
  const gap = n > 1 ? 0.015 : 0;
  const out: Trace[] = [...others];
  const lay: Layout = { ...layout, barmode: "overlay" };
  const baseX = { ...(layout.xaxis ?? {}) };
  const baseY = { ...(layout.yaxis ?? {}) };
  for (const b of [baseX, baseY]) {
    delete b.domain;
    delete b.anchor;
    delete b.title;
  }
  for (const key of Object.keys(lay)) if (/^[xy]axis\d*$/.test(key)) delete lay[key];

  for (let i = 0; i < n; i++) {
    for (let j = 0; j < n; j++) {
      const k = i * n + j + 1;
      lay[axisKey(k, "x")] = {
        ...baseX,
        domain: [j / n + gap, (j + 1) / n - gap],
        anchor: axisName(k, "y"),
        ...(i === n - 1 ? { title: { text: dims[j].label ?? "" } } : {}),
      };
      lay[axisKey(k, "y")] = {
        ...baseY,
        domain: [1 - (i + 1) / n + gap, 1 - i / n - gap],
        anchor: axisName(k, "x"),
        ...(j === 0 ? { title: { text: dims[i].label ?? "" } } : {}),
      };
    }
  }

  sploms.forEach((t, ti) => {
    const tDims: Trace[] = (t.dimensions ?? []).filter((d: Trace) => d.visible !== false);
    const marker = { ...(t.marker ?? {}) };
    const group = t.name ?? `group ${ti + 1}`;
    for (let i = 0; i < n; i++) {
      for (let j = 0; j < n; j++) {
        const k = i * n + j + 1;
        const common = {
          xaxis: axisName(k, "x"),
          yaxis: axisName(k, "y"),
          legendgroup: group,
          name: t.name,
          showlegend: sploms.length > 1 && k === 1,
        };
        if (i === j) {
          out.push({
            ...common,
            type: "histogram",
            x: tDims[i]?.values ?? [],
            marker: { color: marker.color },
            opacity: sploms.length > 1 ? 0.55 : 0.75,
          });
        } else {
          out.push({
            ...common,
            type: "scatter",
            mode: "markers",
            x: tDims[j]?.values ?? [],
            y: tDims[i]?.values ?? [],
            marker,
          });
        }
      }
    }
  });
  return { data: out, layout: lay };
}

/** The figure, with WebGL-only traces replaced when this machine has no WebGL. */
export function withoutWebGL<D, L>(data: D, layout: L, webgl: boolean = hasWebGL()): { data: D; layout: L } {
  if (webgl || !Array.isArray(data)) return { data, layout };
  const traces = (data as Trace[]).map((t) => (t && SVG_TYPE[t.type] ? { ...t, type: SVG_TYPE[t.type] } : t));
  const sploms = traces.filter((t) => t?.type === "splom");
  if (!sploms.length) return { data: traces as D, layout };
  const others = traces.filter((t) => t?.type !== "splom");
  const grid = splomToGrid(sploms, others, (layout ?? {}) as Layout);
  return { data: grid.data as D, layout: grid.layout as L };
}
