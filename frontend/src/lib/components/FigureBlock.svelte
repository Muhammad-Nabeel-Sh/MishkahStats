<script lang="ts">
  import { saveDataUrl } from "../download";
  import Plotly from "plotly.js-dist-min";
  import { withoutWebGL } from "../webglFallback";
  import type { FigureBlock } from "../types";
  import type { SourceRef } from "../report/model";
  import { cachePng, plotlyPngCache } from "../plotlyCache";
  import { createFocusTrap } from "../focus-trap";
  import { selectedRows } from "../stores";
  import InlineText from "./InlineText.svelte";
  import PublicationExportDialog from "./PublicationExportDialog.svelte";

  let {
    block,
    cacheKey = "",
    bare = false,
    plain = false,
    pythonCode,
    linkDataset,
    reportSource,
    minPlotWidth,
  }: {
    block: FigureBlock;
    cacheKey?: string;
    bare?: boolean;
    plain?: boolean;
    pythonCode?: string;
    /** Points carry dataset rows (customdata[0]): selecting them selects those rows everywhere. */
    linkDataset?: string;
    /** Where the figure came from when added to the report (default: this figure's title). */
    reportSource?: SourceRef;
    /** Below this width (px) the plot keeps its size and scrolls sideways
     *  inside the card instead of being squeezed; the header stays put. */
    minPlotWidth?: number;
  } = $props();

  let el = $state<HTMLDivElement | undefined>(undefined);
  let menuWrap = $state<HTMLDivElement | undefined>(undefined);

  $effect(() => {
    if (!menuOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") menuOpen = false;
    };
    const onDown = (e: PointerEvent) => {
      const t = e.target as Element | null;
      if (t && menuWrap?.contains(t)) return;
      menuOpen = false;
    };
    document.addEventListener("keydown", onKey);
    document.addEventListener("pointerdown", onDown);
    return () => {
      document.removeEventListener("keydown", onKey);
      document.removeEventListener("pointerdown", onDown);
    };
  });
  let menuOpen = $state(false);
  let copied = $state(false);
  let expanded = $state(false);
  let publishing = $state(false);

  // Drag the modal by its title bar.
  function makeDrag(handle: HTMLElement, modal: HTMLElement): () => void {
    let x0 = 0, y0 = 0, l0 = 0, t0 = 0, dragging = false;
    const down = (e: MouseEvent) => {
      if ((e.target as HTMLElement).closest("button, select, input")) return;
      dragging = true;
      const r = modal.getBoundingClientRect();
      x0 = e.clientX; y0 = e.clientY; l0 = r.left; t0 = r.top;
      document.body.style.userSelect = "none";
      window.addEventListener("mousemove", move);
      window.addEventListener("mouseup", up);
    };
    const move = (e: MouseEvent) => {
      if (!dragging) return;
      modal.style.left = `${Math.max(0, l0 + e.clientX - x0)}px`;
      modal.style.top = `${Math.max(0, t0 + e.clientY - y0)}px`;
    };
    const up = () => {
      dragging = false;
      document.body.style.userSelect = "";
      window.removeEventListener("mousemove", move);
      window.removeEventListener("mouseup", up);
    };
    handle.style.cursor = "move";
    handle.addEventListener("mousedown", down);
    return () => {
      handle.removeEventListener("mousedown", down);
      window.removeEventListener("mousemove", move);
      window.removeEventListener("mouseup", up);
    };
  }

  // Resize the modal by dragging its corner grip.
  function makeResize(grip: HTMLElement, modal: HTMLElement, chart: HTMLElement): () => void {
    let x0 = 0, y0 = 0, w0 = 0, h0 = 0, resizing = false;
    const down = (e: MouseEvent) => {
      e.preventDefault();
      e.stopPropagation();
      resizing = true;
      const r = modal.getBoundingClientRect();
      x0 = e.clientX; y0 = e.clientY; w0 = r.width; h0 = r.height;
      document.body.style.userSelect = "none";
      window.addEventListener("mousemove", move);
      window.addEventListener("mouseup", up);
    };
    const move = (e: MouseEvent) => {
      if (!resizing) return;
      modal.style.width = `${Math.max(360, w0 + e.clientX - x0)}px`;
      modal.style.height = `${Math.max(260, h0 + e.clientY - y0)}px`;
    };
    const up = () => {
      resizing = false;
      document.body.style.userSelect = "";
      window.removeEventListener("mousemove", move);
      window.removeEventListener("mouseup", up);
      Plotly.Plots.resize(chart);
    };
    grip.addEventListener("mousedown", down);
    return () => {
      grip.removeEventListener("mousedown", down);
      window.removeEventListener("mousemove", move);
      window.removeEventListener("mouseup", up);
    };
  }

  // Portal a floating, draggable, resizable modal to <body>. Rendering it on
  // document.body escapes any transformed/filtered ancestor that would
  // otherwise confine position:fixed (and clip/freeze the chart overlay).
  $effect(() => {
    if (!expanded) return;

    const root = document.createElement("div");
    root.className = "expand-overlay";

    const modal = document.createElement("div");
    modal.className = "expand-modal";

    const head = document.createElement("div");
    head.className = "expand-modal-head";
    const title = document.createElement("h4");
    title.textContent = block.title ?? "Chart";
    const close = document.createElement("button");
    close.className = "ghost small";
    close.textContent = "Close";
    close.onclick = () => (expanded = false);
    head.append(title, close);

    const body = document.createElement("div");
    body.className = "expand-modal-body";
    const chart = document.createElement("div");
    chart.className = "expand-chart";
    body.appendChild(chart);

    const grip = document.createElement("div");
    grip.className = "expand-grip";
    grip.title = "Resize";

    modal.append(head, body, grip);
    root.appendChild(modal);
    document.body.appendChild(root);

    const data = JSON.parse(JSON.stringify(block.plotly.data ?? []));
    const layout = JSON.parse(JSON.stringify(chartLayout()));
    try {
      const fig = withoutWebGL(data, layout);
      Plotly.react(chart, fig.data, fig.layout, { responsive: true, displaylogo: false });
    } catch (e) {
      console.error("overlay render failed", e);
    }
    // Re-measure once the modal is laid out at its default size so the plot
    // fills the floating window on first launch (not just after a manual
    // resize).
    requestAnimationFrame(() => {
      try {
        Plotly.Plots.resize(chart);
      } catch {
        /* ignore */
      }
    });

    const stopDrag = makeDrag(head, modal);
    const stopResize = makeResize(grip, modal, chart);
    const focusTrap = createFocusTrap(modal);
    const onClick = (e: MouseEvent) => {
      if (e.target === root) expanded = false;
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") expanded = false;
    };
    root.addEventListener("click", onClick);
    window.addEventListener("keydown", onKey);
    close.focus();

    return () => {
      root.removeEventListener("click", onClick);
      window.removeEventListener("keydown", onKey);
      focusTrap.detach();
      stopDrag();
      stopResize();
      Plotly.purge(chart);
      root.remove();
    };
  });

  // Every chart in the app renders through this component, so forcing a
  // transparent paper/plot background here makes the glassmorphism card show
  // through (legacy test modules otherwise emit an opaque dark background).
  // A shallow clone keeps the source block.plotly.layout untouched.
  //
  // In `plain` mode (the script console) we keep the figure's own styling — the
  // standard white plotly background — so charts look like ordinary console
  // output rather than blending into the dark UI.
  function themeLayout(input: Record<string, unknown>): Record<string, unknown> {
    const layout = { ...input };
    if (plain) return layout;
    layout.paper_bgcolor = "rgba(0,0,0,0)";
    layout.plot_bgcolor = "rgba(0,0,0,0)";
    // The plotly_dark template leaves hover labels light-on-light, which is
    // unreadable over the app's dark cards. Enforce a dark label with light
    // text so every trace's tooltip stays legible.
    const prevHl = layout.hoverlabel as Record<string, unknown> | undefined;
    layout.hoverlabel = {
      ...(prevHl ?? {}),
      bgcolor: "rgba(35,38,58,0.98)",
      bordercolor: "rgba(77,81,106,0.9)",
      font: { ...((prevHl?.font as Record<string, unknown>) ?? {}), color: "#ffffff", size: 12 },
    };
    return layout;
  }

  function chartLayout() {
    return themeLayout((block.plotly.layout ?? {}) as Record<string, unknown>);
  }

  // Re-render whenever the block's plotly data/layout change (Re-run replaces
  // the block with a freshly parsed result, but the run card keeps a stable
  // key, so a mount-only render would leave the chart stale while tables
  // refresh). The payload is computed in a $derived (which is memoized on the
  // deep-reactive plotly state), so the effect only ever re-runs when the
  // serialized data actually differs — never as a self-scheduling loop.
  const renderPayload = $derived.by(() => {
    const data = block?.plotly?.data;
    if (!data) return null;
    return JSON.stringify({ d: data, l: block.plotly.layout ?? {} });
  });

  $effect(() => {
    const sig = renderPayload;
    if (!el || sig === null) return;
    const parsed = JSON.parse(sig) as {
      d: unknown;
      l: Record<string, unknown>;
    };
    const fig = withoutWebGL(parsed.d, themeLayout(parsed.l));
    Plotly.react(el, fig.data, fig.layout, {
      responsive: true,
      displaylogo: false,
    }).then(() => {
      if (!linkDataset || !el) return;
      const node = el as unknown as { on: (ev: string, fn: (e: unknown) => void) => void; removeAllListeners?: (ev: string) => void };
      node.removeAllListeners?.("plotly_selected");
      node.removeAllListeners?.("plotly_deselect");
      node.on("plotly_selected", (e) => {
        const pts = (e as { points?: { customdata?: unknown[] }[] } | undefined)?.points ?? [];
        const rows = pts.map((pt) => Number(pt.customdata?.[0])).filter((r) => Number.isFinite(r));
        selectedRows.set(rows.length ? { datasetId: linkDataset, rows } : null);
      });
      node.on("plotly_deselect", () => selectedRows.set(null));
      applySelection($selectedRows);
    });
  });

  // Highlight the shared selection in this figure (only for the same dataset).
  function applySelection(sel: { datasetId: string; rows: number[] } | null) {
    if (!el || !linkDataset) return;
    const data = (el as unknown as { data?: { customdata?: unknown[][] }[] }).data ?? [];
    const pick = sel && sel.datasetId === linkDataset ? new Set(sel.rows) : null;
    const selected = data.map((t) => (pick && t.customdata
      ? t.customdata.map((c, i) => (pick.has(Number(c?.[0])) ? i : -1)).filter((i) => i >= 0)
      : null));
    Plotly.restyle(el, { selectedpoints: selected } as never);
  }

  $effect(() => {
    applySelection($selectedRows);
  });

  function safeTitle(): string {
    return (block?.title ?? "chart").replace(/[^\w-]+/g, "_");
  }

  function downloadDataUrl(dataUrl: string, filename: string) {
    saveDataUrl(dataUrl, filename).catch((e) => console.error("export failed", e));
  }

  async function exportImage(format: "png" | "svg" | "jpeg", scale: number) {
    if (!el) return;
    try {
      const dataUrl = await Plotly.toImage(el, {
        format,
        width: 1100 * scale,
        height: 620 * scale,
        scale,
      });
      if (format === "png" && cacheKey && scale === 2) cachePng(cacheKey, dataUrl);
      downloadDataUrl(dataUrl, `${safeTitle()}.${format}`);
    } catch (e) {
      console.error("image export failed", e);
    } finally {
      menuOpen = false;
    }
  }

  function exportHtml() {
    if (!el) return;
    try {
      // JSON embedded into a <script> element must not emit a literal
      // "</script" — escape "<" so untrusted dataset text cannot break out.
      const jsonForScript = (o: unknown) =>
        JSON.stringify(o).replace(/</g, "\\u003c");
      const data = jsonForScript(block.plotly.data ?? []);
      const layout = jsonForScript(chartLayout() ?? {});
      const pageBg = plain ? "#ffffff" : "#111";
      const figBg = plain ? "#ffffff" : "rgba(0,0,0,0)";
      const html = `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>${(block.title ?? "chart").replace(/</g, "&lt;")}</title>
<script src="https://cdn.plot.ly/plotly-2.35.2.min.js"><\/script>
<style>html,body{margin:0;padding:0;background:${pageBg}};</style>
</head>
<body>
<div id="chart"></div>
<script>
  const data = ${data};
  const layout = Object.assign(${layout}, {paper_bgcolor:"${figBg}", plot_bgcolor:"${figBg}"});
  Plotly.newPlot("chart", data, layout, {responsive:true, displaylogo:false});
<\/script>
</body>
</html>`;
      downloadDataUrl(
        "data:text/html;charset=utf-8," + encodeURIComponent(html),
        `${safeTitle()}.html`,
      );
    } catch (e) {
      console.error("html export failed", e);
    } finally {
      menuOpen = false;
    }
  }

  function exportCsv() {
    try {
      const traces = (block.plotly.data ?? []) as Record<string, unknown>[];
      if (!traces.length) return;
      const maxLen = Math.max(...traces.map((t) => {
        const y = t.y ?? t.values ?? [];
        return Array.isArray(y) ? y.length : 0;
      }));
      if (maxLen === 0) return;
      const headers: string[] = [];
      const cols: unknown[][] = [];
      traces.forEach((t, i) => {
        const base = (t.name as string) ?? `trace_${i}`;
        const x = t.x;
        const y = t.y ?? t.values;
        if (Array.isArray(x)) {
          headers.push(`${base}_x`);
          cols.push(x);
        }
        if (Array.isArray(y)) {
          headers.push(`${base}_y`);
          cols.push(y);
        }
      });
      const rows: string[] = [headers.join(",")];
      for (let r = 0; r < maxLen; r++) {
        rows.push(cols.map((c) => {
          const v = c[r];
          if (v == null) return "";
          const s = String(v);
          return s.includes(",") || s.includes('"') || s.includes("\n")
            ? `"${s.replace(/"/g, '""')}"`
            : s;
        }).join(","));
      }
      downloadDataUrl(
        "data:text/csv;charset=utf-8," + encodeURIComponent(rows.join("\n")),
        `${safeTitle()}.csv`,
      );
    } catch (e) {
      console.error("csv export failed", e);
    } finally {
      menuOpen = false;
    }
  }

  const plotlyTraces = $derived(
    Array.isArray(block.plotly.data)
      ? (block.plotly.data as unknown as Array<Record<string, unknown>>)
      : [],
  );

  const srTable = $derived.by(() => {
    const traces = plotlyTraces;
    const labels = traces.map((t) => String(t.name ?? t.type ?? "series"));
    const len = Math.min(
      50,
      Math.max(0, ...traces.map((t) => (Array.isArray(t.y) ? (t.y as unknown[]).length : 0))),
    );
    const rows: string[][] = [];
    for (let i = 0; i < len; i++) {
      const cells: string[] = [];
      for (const t of traces) {
        const y = Array.isArray(t.y) ? (t.y as unknown[]) : [];
        cells.push(y[i] == null ? "" : String(y[i]));
      }
      rows.push(cells);
    }
    return { labels, rows };
  });

  const chartA11yLabel = $derived(
    `${block.title ?? "Figure"} — ${String(
      plotlyTraces[0]?.type ?? "chart",
    )} chart with ${plotlyTraces.length} series${srTable.rows.length ? `; first ${srTable.rows.length} data points in the table below` : ""}`,
  );

  function copyPython() {
    try {
      const code = pythonCode ?? (() => {
        const data = JSON.stringify(block.plotly.data ?? [], null, 2);
        const layout = JSON.stringify(chartLayout() ?? {}, null, 2);
        const bg = plain ? "#ffffff" : "rgba(0,0,0,0)";
        return `import plotly.graph_objects as go

data = ${data}

layout = ${layout}

fig = go.Figure(data=data, layout=layout)
fig.update_layout(paper_bgcolor="${bg}", plot_bgcolor="${bg}")
fig.show()`;
      })();
      navigator.clipboard?.writeText(code).then(
        () => {
          copied = true;
          setTimeout(() => (copied = false), 1600);
          menuOpen = false;
        },
        () => console.error("clipboard write failed"),
      );
    } catch (e) {
      console.error("python code copy failed", e);
    }
  }
</script>

<div class="figure {bare ? 'bare' : 'card'}">
  <div class="block-head">
    <h4><InlineText text={block.title} /></h4>
    <div class="head-actions">
      <button class="ghost small expand-btn" title="Expand" aria-label="Expand figure" onclick={() => (expanded = true)}>
        <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2"
          stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path d="M8 3H5a2 2 0 0 0-2 2v3" />
          <path d="M21 8V5a2 2 0 0 0-2-2h-3" />
          <path d="M3 16v3a2 2 0 0 0 2 2h3" />
          <path d="M16 21h3a2 2 0 0 0 2-2v-3" />
        </svg>
      </button>
      <button class="ghost small" title="White page, serif type, sized for print"
        onclick={() => (publishing = true)}>
        Publication figure
      </button>
      <div class="export-wrap" bind:this={menuWrap}>
        <button class="ghost small" onclick={() => (menuOpen = !menuOpen)}>
          Export ▾
        </button>
      {#if menuOpen}
        <div class="export-menu">
          <div class="export-row">
            <span>PNG</span>
            {#each [1, 2, 3, 4] as s (s)}
              <button class="tiny" onclick={() => exportImage("png", s)}>{s}×</button>
            {/each}
          </div>
          <div class="export-row">
            <span>JPEG</span>
            {#each [1, 2, 3, 4] as s (s)}
              <button class="tiny" onclick={() => exportImage("jpeg", s)}>{s}×</button>
            {/each}
          </div>
          <div class="export-row">
            <span>SVG</span>
            {#each [1, 2, 3, 4] as s (s)}
              <button class="tiny" onclick={() => exportImage("svg", s)}>{s}×</button>
            {/each}
          </div>
          <button class="menu-btn" onclick={exportHtml}>Export as HTML</button>
          <button class="menu-btn" onclick={exportCsv}>Download CSV</button>
          <button class="menu-btn" onclick={copyPython}>{copied ? "Copied ✓" : "Copy Python code"}</button>
        </div>
      {/if}
      </div>
    </div>
  </div>
    {#if minPlotWidth}
      <div class="plot-scroll">
        <div
          bind:this={el}
          role="img"
          aria-label={chartA11yLabel}
          style="min-width: {minPlotWidth}px"
        ></div>
      </div>
    {:else}
      <div bind:this={el} role="img" aria-label={chartA11yLabel}></div>
    {/if}
    {#if srTable.rows.length}
      <div class="sr-only">
        <table aria-label={`Data for ${block.title ?? "figure"}`}>
          <thead>
            <tr>
              {#each srTable.labels as l, li (l + li)}
                <th scope="col">{l || "Series"}</th>
              {/each}
            </tr>
          </thead>
          <tbody>
            {#each srTable.rows as r, ri (ri)}
              <tr>
                {#each r as c, ci (ci)}
                  <td>{c}</td>
                {/each}
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
    {/if}
  </div>

{#if publishing}
  <PublicationExportDialog
    data={block.plotly.data ?? []}
    layout={block.plotly.layout ?? {}}
    title={block.title ?? "figure"}
    reportSource={reportSource ?? { kind: "figure", label: block.title ?? "Figure" }}
    onclose={() => (publishing = false)}
  />
{/if}

<style>
  .sr-only {
    position: absolute;
    width: 1px;
    height: 1px;
    padding: 0;
    margin: -1px;
    overflow: hidden;
    clip: rect(0 0 0 0);
    white-space: nowrap;
    border: 0;
  }
  .plot-scroll {
    overflow-x: auto;
  }
  /* In a narrow card the buttons move under the title as a row, each on
     one line, instead of squeezing into two-line buttons beside it. */
  .block-head {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 6px 10px;
  }
  .head-actions {
    display: flex;
    align-items: center;
    gap: 8px;
    margin-left: auto;
  }
  .head-actions :global(button) {
    white-space: nowrap;
  }
  .expand-btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    line-height: 0;
    padding: 5px 7px;
  }

  /* Portal modal is created with document.createElement on <body>, so these
     must be global (not scoped) selectors. */
  :global(.expand-overlay) {
    position: fixed;
    inset: 0;
    z-index: 2000;
    background: rgba(10, 11, 15, 0.72);
    backdrop-filter: blur(20px);
    -webkit-backdrop-filter: blur(20px);
    padding-top: var(--chrome-top, 0px);
  }
  :global(.expand-modal) {
    position: fixed;
    left: 12%;
    top: 10%;
    width: 76%;
    height: 80%;
    min-width: 360px;
    min-height: 260px;
    z-index: 2001;
    display: flex;
    flex-direction: column;
    background: rgba(24, 27, 36, 0.94);
    border: 1px solid var(--border-soft);
    border-radius: 12px;
    box-shadow: 0 24px 70px rgba(0, 0, 0, 0.55);
    overflow: hidden;
  }
  :global(.expand-modal-head) {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 10px 14px;
    border-bottom: 1px solid var(--border-soft);
    cursor: move;
    user-select: none;
    background: rgba(255, 255, 255, 0.03);
  }
  :global(.expand-modal-head h4) {
    margin: 0;
    font-size: 14px;
    color: var(--text);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  :global(.expand-modal-body) {
    flex: 1;
    min-height: 0;
    padding: 10px;
  }
  :global(.expand-chart) {
    width: 100%;
    height: 100%;
  }
  :global(.expand-grip) {
    position: absolute;
    right: 6px;
    bottom: 6px;
    width: 18px;
    height: 18px;
    cursor: nwse-resize;
    z-index: 5;
  }
  :global(.expand-grip::after) {
    content: "";
    position: absolute;
    right: 3px;
    bottom: 3px;
    width: 10px;
    height: 10px;
    border-right: 2px solid var(--muted);
    border-bottom: 2px solid var(--muted);
  }

  .small {
    padding: 4px 10px;
    font-size: 12px;
  }

  .figure.bare {
    margin-bottom: 18px;
  }

  .figure.bare .block-head {
    margin-bottom: 6px;
  }

  .figure.bare h4 {
    margin: 0;
  }

  .export-wrap {
    position: relative;
  }
  .export-menu {
    position: absolute;
    right: 0;
    top: 100%;
    z-index: 50;
    width: 220px;
    margin-top: 6px;
    padding: 10px;
    border-radius: 10px;
    background: rgba(32, 35, 46, 0.96);
    border: 1px solid var(--border-soft);
    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.4);
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .export-row {
    display: flex;
    align-items: center;
    gap: 6px;
    font-size: 12px;
  }
  .export-row span {
    width: 52px;
    color: #c6cbd8;
    text-transform: uppercase;
    font-size: 11px;
    letter-spacing: 0.06em;
  }
  .tiny {
    flex: 1;
    padding: 4px 0;
    font-size: 11px;
    border-radius: 6px;
    background: rgba(255, 255, 255, 0.06);
    border: 1px solid var(--border-soft);
    color: var(--text);
  }
  .tiny:hover {
    background: rgba(255, 255, 255, 0.12);
  }
  .menu-btn {
    padding: 6px 8px;
    font-size: 12px;
    text-align: left;
    border-radius: 6px;
    background: rgba(255, 255, 255, 0.06);
    border: 1px solid var(--border-soft);
    color: var(--text);
  }
  .menu-btn:hover {
    background: rgba(255, 255, 255, 0.12);
  }
</style>
