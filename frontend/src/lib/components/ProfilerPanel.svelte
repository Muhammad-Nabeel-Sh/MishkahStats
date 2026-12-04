<script lang="ts">
  // Prediction profiler (JMP style) for Linear and Generalized Linear Models results:
  // the predicted response as each predictor moves, the others held at the settings below.
  import Plotly from "plotly.js-dist-min";
  import { engineBase, engineFetch } from "../api";

  let { testId, datasetId, params }: { testId: string; datasetId: string; params: Record<string, unknown> } = $props();

  type Trace = { name: string; type: "covariate" | "factor"; x: (number | string)[]; fit: number[]; low: number[]; high: number[] };
  let traces = $state<Trace[]>([]);
  let settings = $state<Record<string, number | string>>({});
  let current = $state<{ fit: number[]; low: number[]; high: number[] } | null>(null);
  let scale = $state("response");
  let error = $state("");
  let timer: ReturnType<typeof setTimeout> | null = null;
  const charts: Record<string, HTMLDivElement> = {};

  async function load() {
    error = "";
    try {
      const res = await engineFetch(`${engineBase()}/api/analyze/profile`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ test_id: testId, dataset_id: datasetId, params: { ...params, settings } }),
      });
      if (!res.ok) throw new Error((await res.json()).detail ?? res.statusText);
      const out = await res.json();
      traces = out.traces;
      settings = out.settings;
      current = out.current;
      scale = out.scale;
      queueMicrotask(draw);
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
    }
  }

  function draw() {
    for (const t of traces) {
      const el = charts[t.name];
      if (!el) continue;
      const at = settings[t.name];
      const data = [
        { x: t.x, y: t.high, mode: "lines", line: { width: 0 }, showlegend: false, hoverinfo: "skip" },
        { x: t.x, y: t.low, mode: "lines", fill: "tonexty", fillcolor: "rgba(77,163,255,0.2)", line: { width: 0 },
          showlegend: false, hoverinfo: "skip" },
        { x: t.x, y: t.fit, mode: t.type === "factor" ? "lines+markers" : "lines", line: { color: "#4da3ff" },
          showlegend: false },
      ];
      const layout = {
        template: "plotly_dark", height: 220, margin: { l: 50, r: 10, t: 24, b: 36 }, title: { text: t.name, font: { size: 12 } },
        shapes: at !== undefined ? [{ type: "line", x0: at, x1: at, yref: "paper", y0: 0, y1: 1, line: { dash: "dot", color: "#e45756" } }] : [],
        paper_bgcolor: "rgba(0,0,0,0)", plot_bgcolor: "rgba(0,0,0,0)",
      };
      Plotly.react(el, data as never, layout as never, { displayModeBar: false, responsive: true });
    }
  }

  function changed() {
    if (timer) clearTimeout(timer);
    timer = setTimeout(load, 250);
  }

  $effect(() => {
    void load();
  });
</script>

<div class="profiler">
  {#if error}<div class="sec sec-error">{error}</div>{/if}
  {#if current}
    <p class="now">
      Predicted {scale}: <strong>{current.fit[0].toFixed(4)}</strong>
      (95% CI {current.low[0].toFixed(4)} to {current.high[0].toFixed(4)})
    </p>
  {/if}
  <div class="traces">
    {#each traces as t (t.name)}
      <div class="trace">
        <div bind:this={charts[t.name]}></div>
        {#if t.type === "covariate"}
          <input type="range" min={Math.min(...(t.x as number[]))} max={Math.max(...(t.x as number[]))}
            step={((Math.max(...(t.x as number[])) - Math.min(...(t.x as number[]))) / 200) || 1}
            bind:value={settings[t.name]} oninput={changed} aria-label={`Setting for ${t.name}`} />
          <span class="val">{Number(settings[t.name]).toFixed(3)}</span>
        {:else}
          <select bind:value={settings[t.name]} onchange={changed} aria-label={`Level of ${t.name}`}>
            {#each t.x as lv}<option value={lv}>{lv}</option>{/each}
          </select>
        {/if}
      </div>
    {/each}
  </div>
</div>

<style>
  .traces { display: grid; grid-template-columns: repeat(auto-fill, minmax(240px, 1fr)); gap: 10px; }
  .trace { display: grid; gap: 4px; }
  .trace input[type="range"] { width: 100%; }
  .val { font-size: 0.8rem; opacity: 0.8; }
  .now { margin: 4px 0 8px; }
</style>
