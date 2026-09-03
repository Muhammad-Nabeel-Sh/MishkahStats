<script lang="ts">
  import { onMount } from "svelte";
  import Plotly from "plotly.js-dist-min";
  import type { FigureBlock } from "../types";
  import { plotlyPngCache } from "../plotlyCache";

  let {
    block,
    cacheKey = "",
    bare = false,
  }: { block: FigureBlock; cacheKey?: string; bare?: boolean } = $props();

  let el = $state<HTMLDivElement | undefined>(undefined);
  let menuOpen = $state(false);
  let copied = $state(false);

  // Every chart in the app renders through this component, so forcing a
  // transparent paper/plot background here makes the glassmorphism card show
  // through (legacy test modules otherwise emit an opaque dark background).
  // A shallow clone keeps the source block.plotly.layout untouched.
  function chartLayout() {
    const layout = { ...(block.plotly.layout ?? {}) };
    layout.paper_bgcolor = "rgba(0,0,0,0)";
    layout.plot_bgcolor = "rgba(0,0,0,0)";
    return layout;
  }

  onMount(() => {
    if (el) {
      Plotly.react(el, block.plotly.data, chartLayout(), {
        responsive: true,
        displaylogo: false,
      });
    }
  });

  function safeTitle(): string {
    return (block?.title ?? "chart").replace(/[^\w-]+/g, "_");
  }

  function downloadDataUrl(dataUrl: string, filename: string) {
    const a = document.createElement("a");
    a.href = dataUrl;
    a.download = filename;
    a.click();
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
      if (format === "png" && cacheKey && scale === 2) plotlyPngCache.set(cacheKey, dataUrl);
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
      const data = JSON.stringify(block.plotly.data ?? []);
      const layout = JSON.stringify(chartLayout() ?? {});
      const html = `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>${(block.title ?? "chart").replace(/</g, "&lt;")}</title>
<script src="https://cdn.plot.ly/plotly-2.35.2.min.js"><\/script>
<style>html,body{margin:0;padding:0;background:#111};</style>
</head>
<body>
<div id="chart"></div>
<script>
  const data = ${data};
  const layout = Object.assign(${layout}, {paper_bgcolor:"rgba(0,0,0,0)", plot_bgcolor:"rgba(0,0,0,0)"});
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

  function copyPython() {
    try {
      const data = JSON.stringify(block.plotly.data ?? [], null, 2);
      const layout = JSON.stringify(chartLayout() ?? {}, null, 2);
      const py = `import plotly.graph_objects as go

data = ${data}

layout = ${layout}

fig = go.Figure(data=data, layout=layout)
fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
fig.show()
`;
      navigator.clipboard?.writeText(py).then(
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
    <h4>{block.title}</h4>
    <div class="export-wrap">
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
          <button class="menu-btn" onclick={copyPython}>{copied ? "Copied ✓" : "Copy Python code"}</button>
        </div>
      {/if}
    </div>
  </div>
  <div bind:this={el}></div>
</div>

<style>
  .block-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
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
    color: var(--muted);
    text-transform: uppercase;
    font-size: 10px;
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
