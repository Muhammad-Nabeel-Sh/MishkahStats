<script lang="ts">
  import { onMount } from "svelte";
  import Plotly from "plotly.js-dist-min";
  import type { FigureBlock } from "../../types";

  let { block }: { block: FigureBlock } = $props();
  let el: HTMLDivElement | undefined;

  onMount(() => {
    if (el) {
      Plotly.react(
        el,
        block.plotly.data,
        block.plotly.layout,
        { responsive: true, displaylogo: false }
      );
    }
  });
</script>

<div class="card">
  <h4>{block.title}</h4>
  <div bind:this={el}></div>
</div>
