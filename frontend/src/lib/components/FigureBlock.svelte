<script lang="ts">
  import { onMount } from "svelte";
  import Plotly from "plotly.js-dist-min";
  import type { FigureBlock } from "../../types";
  import { plotlyPngCache } from "../plotlyCache";

  let {
    block,
    cacheKey = "",
  }: { block: FigureBlock; cacheKey?: string } = $props();

  let el = $state<HTMLDivElement | undefined>(undefined);

  onMount(() => {
    if (el) {
      Plotly.react(el, block.plotly.data, block.plotly.layout, {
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

<div class="card">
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
</style>
