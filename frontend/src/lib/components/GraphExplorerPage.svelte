<script lang="ts">
  import { onMount } from "svelte";
  import type { DatasetInfo, FigureBlock as FigureBlockType } from "../types";
  import {
    getDatasets,
    getExplorerCatalog,
    renderExplorerGraph,
    type ExplorerCatalog,
  } from "../api";
  import { activeDatasetId } from "../stores";
  import FigureBlock from "./FigureBlock.svelte";

  let catalog = $state<ExplorerCatalog | null>(null);
  let activeCategory = $state<string>("");
  let activeGraphId = $state<string>("");
  let activeGraph = $state<
    ExplorerCatalog["categories"][number]["graphs"][number] | null
  >(null);
  let controls = $state<Record<string, unknown>>({});
  let prop = $state<null | {
    plotly: { data: unknown[]; layout: Record<string, unknown> };
  }>(null);
  let error = $state<string>("");
  let busy = $state<boolean>(false);
  let datasets = $state<DatasetInfo[]>([]);
  let useDataset = $state<boolean>(false);
  let datasetId = $state<string | null>(null);

  function graphById(id: string) {
    for (const c of catalog?.categories ?? []) {
      for (const g of c.graphs) if (g.id === id) return g;
    }
    return null;
  }

  function selectGraph(id: string) {
    activeGraphId = id;
    const g = graphById(id);
    activeGraph = g;
    if (!g) {
      prop = null;
      return;
    }
    controls = {};
    for (const c of g.controls) {
      controls[c.name] = c.default ?? defaultValue(c.kind);
    }
    activeCategory = g.controls.length ? activeCategory : activeCategory;
    void render();
  }

  function selectCategory(cat: string) {
    activeCategory = cat;
  }

  function defaultValue(kind: string): unknown {
    if (kind === "number") return 50;
    if (kind === "boolean") return true;
    return undefined;
  }

  function labelize(name: string): string {
    return name.replace(/_/g, " ").replace(/\b\w/g, (m) => m.toUpperCase());
  }

  async function render() {
    if (!activeGraphId) return;
    error = "";
    busy = true;
    try {
      const clean: Record<string, unknown> = {};
      for (const [k, v] of Object.entries(controls)) {
        if (v !== undefined && v !== null && v !== "") clean[k] = v;
      }
      const res = await renderExplorerGraph(
        activeGraphId,
        clean,
        useDataset && datasetId ? datasetId : undefined,
      );
      prop = res;
    } catch (e) {
      error = String(e);
      prop = null;
    } finally {
      busy = false;
    }
  }

  function onControl(
    c: ExplorerCatalog["categories"][number]["graphs"][number]["controls"][number],
    value: unknown,
  ) {
    controls[c.name] = value;
    void render();
  }

  function figureBlock(): FigureBlockType {
    return {
      type: "figure",
      title: activeGraph?.name ?? "Graph",
      plotly: prop
        ? (prop.plotly as FigureBlockType["plotly"])
        : { data: [], layout: {} },
    };
  }

  const HELP_BOXES: { key: string; label: string; tone: string }[] = [
    { key: "interpretation", label: "Interpretation", tone: "info" },
    { key: "when_to_use", label: "When to Use", tone: "success" },
    { key: "tests", label: "Associated Tests", tone: "warning" },
    { key: "mistake", label: "Common Mistake", tone: "danger" },
  ];

  function helpItems(key: string): string[] {
    const h = activeGraph?.help ?? {};
    const v = h[key];
    return Array.isArray(v) ? v : v ? [v] : [];
  }

  function cats(): ExplorerCatalog["categories"] {
    return catalog?.categories ?? [];
  }
  function visibleGraphs() {
    if (activeCategory) {
      const c = cats().find((x) => x.category === activeCategory);
      return c?.graphs ?? [];
    }
    return cats().flatMap((c) => c.graphs);
  }

  onMount(async () => {
    try {
      catalog = await getExplorerCatalog();
      try {
        datasets = await getDatasets();
        datasetId =
          $activeDatasetId ?? (datasets.length ? datasets[0].id : null);
      } catch {
        datasets = [];
      }
      const first = cats()[0];
      if (first?.graphs?.length) selectGraph(first.graphs[0].id);
    } catch (e) {
      error = String(e);
    }
  });
</script>

<div class="explorer">
  <div class="rail">
    <h3>Graph Explorer</h3>
    <div class="cat-tabs">
      <button class:active={!activeCategory} onclick={() => selectCategory("")}
        >All ({cats().reduce((n, c) => n + c.graphs.length, 0)})</button
      >
      {#each cats() as c (c.category)}
        <button
          class:active={activeCategory === c.category}
          onclick={() => selectCategory(c.category)}
          >{c.category} ({c.graphs.length})</button
        >
      {/each}
    </div>
    <div class="graph-list">
      {#each visibleGraphs() as g (g.id)}
        <button
          class="graph-card"
          class:active={g.id === activeGraphId}
          onclick={() => selectGraph(g.id)}
        >
          <span class="gname">{g.name}</span>
          <span class="gcount"
            >{g.controls.length} control{g.controls.length === 1
              ? ""
              : "s"}</span
          >
        </button>
      {/each}
    </div>
  </div>

  <div class="main">
    {#if activeGraph}
      <div class="heading">
        <div>
          <h4>{activeGraph.name}</h4>
          <span class="cat">{activeCategory || "All graphs"}</span>
        </div>
      </div>
      <div class="dataset-bar">
        <label class="ctl row">
          <span class="ctl-label">Use current dataset</span>
          <input
            type="checkbox"
            checked={useDataset}
            onchange={(e) => {
              useDataset = (e.target as HTMLInputElement).checked;
              void render();
            }}
          />
        </label>
        {#if useDataset}
          <select
            value={datasetId ?? ""}
            onchange={(e) => {
              datasetId = (e.target as HTMLSelectElement).value;
              void render();
            }}
          >
            {#each datasets as d (d.id)}
              <option value={d.id}>{d.label}</option>
            {/each}
          </select>
        {/if}
        {#if useDataset}
          <span class="dataset-hint"
            >Uses columns from the selected dataset instead of synthetic data.</span
          >
        {/if}
      </div>
      <div class="body">
        {#if activeGraph.controls.length}
          <div class="controls">
            <div class="opt-title">Controls</div>
            {#each activeGraph.controls as c (c.name)}
              {#if c.kind === "number"}
                <label class="ctl">
                  <span class="ctl-label">{labelize(c.name)}</span>
                  <input
                    type="number"
                    min={c.min}
                    max={c.max}
                    step={c.step ?? 1}
                    value={String(controls[c.name] ?? "")}
                    oninput={(e) =>
                      onControl(
                        c,
                        Number((e.target as HTMLInputElement).value),
                      )}
                  />
                  {#if c.help}<small>{c.help}</small>{/if}
                </label>
              {:else if c.kind === "boolean"}
                <label class="ctl row">
                  <span class="ctl-label">{labelize(c.name)}</span>
                  <input
                    type="checkbox"
                    checked={!!controls[c.name]}
                    onchange={(e) =>
                      onControl(c, (e.target as HTMLInputElement).checked)}
                  />
                </label>
              {:else if c.kind === "select" || c.kind === "select_slider"}
                <label class="ctl">
                  <span class="ctl-label">{labelize(c.name)}</span>
                  <select
                    value={String(controls[c.name] ?? "")}
                    onchange={(e) => {
                      const raw = (e.target as HTMLSelectElement).value;
                      onControl(
                        c,
                        typeof c.options?.[0] === "number" ? Number(raw) : raw,
                      );
                    }}
                  >
                    {#each c.options ?? [] as o (String(o))}
                      <option value={String(o)}>{String(o)}</option>
                    {/each}
                  </select>
                  {#if c.help}<small>{c.help}</small>{/if}
                </label>
              {/if}
            {/each}
          </div>
        {/if}
        <div class="canvas">
          {#if busy}
            <div class="status">Rendering…</div>
          {:else if error}
            <div class="status error">{error}</div>
          {:else if prop}
            <FigureBlock block={figureBlock()} bare />
          {:else}
            <div class="status muted">No graph selected.</div>
          {/if}
        </div>
      </div>
      {#if HELP_BOXES.some((b) => helpItems(b.key).length)}
        <div class="guidance">
          <div class="opt-title">Interpretation & Guidance</div>
          <div class="guide-grid">
            {#each HELP_BOXES as b (b.key)}
              {#if helpItems(b.key).length}
                <div class="guide-box {b.tone}">
                  <div class="guide-label">{b.label}</div>
                  <ul>
                    {#each helpItems(b.key) as item (item)}
                      <li>{item}</li>
                    {/each}
                  </ul>
                </div>
              {/if}
            {/each}
          </div>
        </div>
      {/if}
    {:else}
      <div class="hint">Loading graphs…</div>
    {/if}
  </div>
</div>

<style>
  .explorer {
    display: flex;
    gap: 18px;
    height: 100%;
    overflow: hidden;
  }

  .rail {
    width: 300px;
    flex-shrink: 0;
    padding: 18px;
    border-radius: 14px;
    background: rgba(30, 32, 42, 0.4);
    border: 1px solid var(--border-soft);
    -webkit-backdrop-filter: blur(18px) saturate(140%);
    backdrop-filter: blur(18px) saturate(140%);
    display: flex;
    flex-direction: column;
    overflow: hidden;
  }
  .rail h3 {
    margin: 0 0 12px;
    font-size: 16px;
  }

  .cat-tabs {
    display: flex;
    flex-direction: column;
    gap: 4px;
    margin-bottom: 12px;
    max-height: 30%;
    overflow-y: auto;
  }
  .cat-tabs button {
    text-align: left;
    padding: 6px 9px;
    border-radius: 7px;
    border: none;
    background: transparent;
    color: var(--muted);
    font-size: 12px;
    cursor: pointer;
  }
  .cat-tabs button.active {
    background: rgba(77, 163, 255, 0.15);
    color: var(--text);
  }

  .graph-list {
    flex: 1;
    overflow-y: auto;
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .graph-card {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 9px 11px;
    border-radius: 10px;
    border: 1px solid transparent;
    background: rgba(255, 255, 255, 0.03);
    cursor: pointer;
    text-align: left;
  }
  .graph-card:hover {
    background: rgba(255, 255, 255, 0.06);
  }
  .graph-card.active {
    background: rgba(77, 163, 255, 0.15);
    border-color: rgba(77, 163, 255, 0.35);
  }
  .gname {
    font-size: 13px;
    color: var(--text);
  }
  .gcount {
    font-size: 10px;
    color: var(--muted);
    white-space: nowrap;
  }

  .main {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 12px;
  }
  .heading {
    padding: 14px 18px;
    border-radius: 14px;
    background: rgba(30, 32, 42, 0.4);
    border: 1px solid var(--border-soft);
  }
  .heading h4 {
    margin: 0;
    font-size: 15px;
  }
  .heading .cat {
    font-size: 11px;
    color: var(--muted);
  }

  .body {
    flex: 1;
    display: flex;
    gap: 18px;
    min-height: 0;
  }
  .controls {
    width: 240px;
    flex-shrink: 0;
    padding: 16px;
    border-radius: 14px;
    background: rgba(30, 32, 42, 0.4);
    border: 1px solid var(--border-soft);
    overflow-y: auto;
    display: flex;
    flex-direction: column;
    gap: 12px;
  }
  .opt-title {
    font-size: 10px;
    text-transform: uppercase;
    letter-spacing: 0.1em;
    color: var(--muted);
  }
  .ctl {
    display: flex;
    flex-direction: column;
    gap: 4px;
    font-size: 13px;
  }
  .ctl.row {
    flex-direction: row;
    align-items: center;
    justify-content: space-between;
  }
  .ctl-label {
    font-size: 12px;
    color: var(--text);
  }
  .ctl small {
    font-size: 10px;
    color: var(--muted);
    line-height: 1.35;
  }
  .ctl input[type="number"],
  .ctl select {
    width: 100%;
    padding: 6px 8px;
    border-radius: 7px;
    background: rgba(255, 255, 255, 0.05);
    border: 1px solid var(--border-soft);
    color: var(--text);
    font-size: 13px;
  }
  .ctl input[type="checkbox"] {
    accent-color: #4da3ff;
  }

  .canvas {
    flex: 1;
    min-width: 0;
    padding: 18px;
    border-radius: 14px;
    background: rgba(30, 32, 42, 0.25);
    border: 1px solid var(--border-soft);
    -webkit-backdrop-filter: blur(18px);
    backdrop-filter: blur(18px);
    overflow: auto;
    position: relative;
  }
  .status,
  .hint {
    height: 100%;
    display: grid;
    place-items: center;
    color: var(--muted);
    font-size: 14px;
  }
  .status.error {
    color: #ff6b6b;
  }

  .guidance {
    padding: 16px 18px;
    border-radius: 14px;
    background: rgba(30, 32, 42, 0.3);
    border: 1px solid var(--border-soft);
  }

  .dataset-bar {
    display: flex;
    align-items: center;
    gap: 12px;
    flex-wrap: wrap;
    padding: 8px 16px;
    margin-bottom: 10px;
    border-radius: 10px;
    background: rgba(30, 32, 42, 0.25);
    border: 1px solid var(--border-soft);
  }
  .dataset-bar select {
    background: rgba(0, 0, 0, 0.45);
    color: var(--text);
    border: 1px solid var(--border-soft);
    border-radius: 8px;
    padding: 6px 8px;
    font-size: 12px;
  }
  .dataset-hint {
    font-size: 11px;
    color: var(--muted);
  }
  .guide-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
    gap: 12px;
    margin-top: 10px;
  }
  .guide-box {
    --g-glow: rgba(255, 255, 255, 0.08);
    padding: 12px 14px;
    border-radius: 10px;
    border: 1px solid var(--border-soft);
    background: rgba(255, 255, 255, 0.03);
    transition: transform 0.18s ease, box-shadow 0.18s ease, border-color 0.18s ease;
  }
  .guide-box:hover {
    transform: translateY(-2px);
    border-color: var(--g-glow);
    box-shadow: 0 6px 18px rgba(0, 0, 0, 0.35), 0 0 14px var(--g-glow);
  }
  .guide-box .guide-label {
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    margin-bottom: 6px;
  }
  .guide-box ul {
    margin: 0;
    padding-left: 16px;
    font-size: 12px;
    line-height: 1.45;
    color: var(--text);
  }
  .guide-box.info {
    background: rgba(108, 179, 255, 0.25);
    border-color: rgba(108, 179, 255, 0.3);
    --g-glow: rgba(108, 179, 255, 0.45);
  }
  .guide-box.success {
    background: rgba(103, 209, 138, 0.25);
    border-color: rgba(103, 209, 138, 0.3);
    --g-glow: rgba(103, 209, 138, 0.45);
  }
  .guide-box.warning {
    background: rgba(233, 196, 106, 0.25);
    border-color: rgba(233, 196, 106, 0.3);
    --g-glow: rgba(233, 196, 106, 0.45);
  }
  .guide-box.danger {
    background: rgba(255, 128, 128, 0.25);
    border-color: rgba(255, 128, 128, 0.3);
    --g-glow: rgba(255, 128, 128, 0.45);
  }
  .guide-box.info .guide-label {
    color: #6cb3ff;
  }
  .guide-box.success .guide-label {
    color: #67d18a;
  }
  .guide-box.warning .guide-label {
    color: #e9c46a;
  }
  .guide-box.danger .guide-label {
    color: #ff8080;
  }
</style>
