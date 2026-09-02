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

  async function downloadPng() {
    if (!el) return;
    try {
      const dataUrl = await Plotly.toImage(el, {
        format: "png",
        width: 1100,
        height: 620,
      });
      if (cacheKey) plotlyPngCache.set(cacheKey, dataUrl);
      const a = document.createElement("a");
      a.href = dataUrl;
      a.download = `${block.title.replace(/[^\w-]+/g, "_")}.png`;
      a.click();
    } catch (e) {
      console.error("png export failed", e);
    }
  }
</script>

<div class="figure {bare ? 'bare' : 'card'}">
  <div class="block-head">
    <h4>{block.title}</h4>
    <button class="ghost small" onclick={downloadPng}>Download PNG</button>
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
</style>
