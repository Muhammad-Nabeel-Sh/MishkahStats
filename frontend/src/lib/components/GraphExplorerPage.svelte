<script lang="ts">
  import { onMount } from "svelte";
  import type { FigureBlock as FigureBlockType } from "../types";
  import {
    getExplorerCatalog,
    renderExplorerGraph,
    type ExplorerCatalog,
  } from "../api";
  import FigureBlock from "./FigureBlock.svelte";
  import ExplorerControls from "./ExplorerControls.svelte";
  import RichText from "./RichText.svelte";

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
  let abortCtrl = $state<AbortController | null>(null);

  let controlTimer: ReturnType<typeof setTimeout> | null = null;
  let search = $state<string>("");

  function graphById(id: string) {
    for (const c of catalog?.categories ?? []) {
      for (const g of c.graphs) if (g.id === id) return g;
    }
    return null;
  }

  function selectGraph(id: string) {
    activeGraphId = id;
    prop = null; // a different graph: do not show the old one while loading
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

  async function render() {
    if (!activeGraphId) return;
    abortCtrl?.abort();
    const ctrl = new AbortController();
    abortCtrl = ctrl;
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
        undefined,
        ctrl.signal,
      );
      if (!ctrl.signal.aborted) prop = res;
    } catch (e) {
      if (e instanceof DOMException && e.name === "AbortError") return;
      error = String(e);
      prop = null;
    } finally {
      if (!ctrl.signal.aborted) busy = false;
    }
  }

  function cancelRender() {
    abortCtrl?.abort();
    busy = false;
  }

  function onControl(
    c: ExplorerCatalog["categories"][number]["graphs"][number]["controls"][number],
    value: unknown,
  ) {
    controls[c.name] = value;
    if (controlTimer) clearTimeout(controlTimer);
    controlTimer = setTimeout(() => void render(), 400);
  }

  function figureBlock(): FigureBlockType {
    return {
      type: "figure",
      title: activeGraph?.name ?? "Graph",
      // uirevision keeps the user's zoom/pan while controls change the data.
      plotly: prop
        ? ({
            data: prop.plotly.data,
            layout: { ...prop.plotly.layout, uirevision: activeGraphId },
          } as FigureBlockType["plotly"])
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
    const pool = activeCategory
      ? (cats().find((x) => x.category === activeCategory)?.graphs ?? [])
      : cats().flatMap((c) => c.graphs);
    const q = search.trim().toLowerCase();
    return q ? pool.filter((g) => g.name.toLowerCase().includes(q)) : pool;
  }
  // The category the open graph belongs to (not the active filter tab).
  function graphCategory(): string {
    return cats().find((c) => c.graphs.some((g) => g.id === activeGraphId))?.category ?? "";
  }
  function resetControls() {
    if (!activeGraph) return;
    for (const c of activeGraph.controls) controls[c.name] = c.default ?? defaultValue(c.kind);
    void render();
  }

  onMount(async () => {
    try {
      catalog = await getExplorerCatalog();
      const first = cats()[0];
      if (first?.graphs?.length) selectGraph(first.graphs[0].id);
    } catch (e) {
      error = String(e);
    }
  });
</script>

<div class="explorer-wrap">
<div class="explorer">
  <div class="rail">
    <h3>Graph Explorer</h3>
    <div class="cat-tabs" role="group" aria-label="Graph categories">
      <button class:active={!activeCategory} onclick={() => selectCategory("")}
        >All ({cats().reduce((n, c) => n + c.graphs.length, 0)})</button
      >
      {#each cats() as c (c.category)}
        <button
          class:active={activeCategory === c.category}
          aria-pressed={activeCategory === c.category}
          onclick={() => selectCategory(c.category)}
          >{c.category} ({c.graphs.length})</button
        >
      {/each}
    </div>
    <input
      class="search"
      type="search"
      placeholder="Search graphs…"
      aria-label="Search graphs"
      bind:value={search}
    />
    <div class="graph-list">
      {#if !visibleGraphs().length}
        <div class="empty">No graphs match “{search}”.</div>
      {/if}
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

  <div class="chart-area">
    {#if activeGraph}
      <div class="chart-row">
        <div class="center">
          <div class="heading">
            <div>
              <h4>{activeGraph.name}</h4>
              <span class="cat">{graphCategory()}</span>
            </div>
            {#if activeGraph.controls.length}
              <button class="reset" onclick={resetControls}>Reset controls</button>
            {/if}
          </div>
          <div class="canvas">
            {#if error}
              <div class="status error">{error}</div>
            {:else if prop}
              <!-- Keep the current figure on screen while a control change
                   re-renders, instead of flashing a placeholder. -->
              {#if busy}<div class="updating" aria-live="polite">Updating…</div>{/if}
              <FigureBlock block={figureBlock()} bare />
            {:else if busy}
              <div class="status">Rendering…</div>
            {:else}
              <div class="status muted">No graph selected.</div>
            {/if}
          </div>
        </div>
        <div class="sidebar">
          {#if activeGraph.controls.length}
            <ExplorerControls
              controls={activeGraph.controls}
              values={controls}
              onchange={onControl}
            />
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
                      <li><RichText text={item} /></li>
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
</div>

<style>
  .explorer-wrap {
    container: explorer / inline-size;
    height: 100%;
  }

  .explorer {
    display: flex;
    gap: 18px;
    height: 100%;
    overflow: hidden;
  }

  .rail {
    width: clamp(220px, 26%, 300px);
    flex-shrink: 0;
    padding: 18px;
    border-radius: 14px;
    background: rgba(30, 32, 42, 0.4);
    border: 1px solid var(--border-soft);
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
    font-size: 11px;
    color: var(--muted);
    white-space: nowrap;
  }

  .chart-area {
    container: chartarea / inline-size;
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 12px;
    overflow-y: auto;
  }
  /* The area scrolls; its rows keep their natural height instead of being
     squeezed into it (which made the guidance slide under the heading). */
  .chart-area > * {
    flex-shrink: 0;
  }
  .chart-row {
    display: flex;
    gap: 18px;
  }
  .center {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 12px;
  }
  .search {
    margin-bottom: 10px;
    padding: 7px 9px;
    border-radius: 8px;
    background: rgba(255, 255, 255, 0.05);
    border: 1px solid var(--border-soft);
    color: var(--text);
    font-size: 13px;
  }
  .empty {
    padding: 10px;
    font-size: 12px;
    color: var(--muted);
  }
  .reset {
    padding: 6px 10px;
    border-radius: 8px;
    border: 1px solid var(--border-soft);
    background: rgba(255, 255, 255, 0.05);
    color: var(--text);
    font-size: 12px;
    cursor: pointer;
  }
  .heading {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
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

  .sidebar {
    width: clamp(220px, 30%, 320px);
    flex-shrink: 0;
    display: flex;
    flex-direction: column;
    /* gap: 12px; */
    overflow-y: auto;
    /* padding: 18px; */
    /* border-radius: 14px; */
    /* background: rgba(30, 32, 42, 0.4); */
    /* border: 1px solid var(--border-soft); */
  }

  .canvas {
    flex: 1;
    min-width: 0;
    min-height: 0;
    padding: 18px;
    border-radius: 14px;
    background: rgba(30, 32, 42, 0.25);
    border: 1px solid var(--border-soft);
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
  .updating {
    position: absolute;
    top: 10px;
    right: 14px;
    z-index: 2;
    padding: 3px 9px;
    border-radius: 999px;
    background: rgba(20, 23, 32, 0.85);
    border: 1px solid var(--border-soft);
    color: var(--muted);
    font-size: 11px;
    pointer-events: none;
  }
  .status.error {
    color: #ff6b6b;
  }

  /* Narrow chart area: controls go under the chart at full width. */
  @container chartarea (max-width: 700px) {
    .chart-row {
      flex-direction: column;
    }
    .sidebar {
      width: auto;
      overflow: visible;
    }
  }

  /* Narrow page: the graph list sits above the chart instead of beside it. */
  @container explorer (max-width: 760px) {
    .explorer {
      flex-direction: column;
      overflow-y: auto;
    }
    .rail {
      width: auto;
      height: 380px;
    }
    .cat-tabs {
      flex-direction: row;
      flex-wrap: wrap;
      max-height: none;
      overflow: visible;
    }
    .cat-tabs button {
      border: 1px solid var(--border-soft);
      border-radius: 999px;
      padding: 3px 10px;
    }
    .chart-area {
      overflow: visible;
    }
  }

  .guidance {
    padding: 16px 18px;
    border-radius: 14px;
    background: rgba(30, 32, 42, 0.3);
    border: 1px solid var(--border-soft);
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
    transition:
      transform 0.18s ease,
      box-shadow 0.18s ease,
      border-color 0.18s ease;
  }
  .guide-box:hover {
    transform: translateY(-2px);
    border-color: var(--g-glow);
    box-shadow:
      0 6px 18px rgba(0, 0, 0, 0.35),
      0 0 14px var(--g-glow);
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
