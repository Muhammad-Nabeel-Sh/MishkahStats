<script lang="ts">
  import { onMount, tick } from "svelte";
  import type { BuilderCatalog } from "../api";
  import {
    categoryColor,
    distinctChartCount,
    chartDescription,
    chartNeeds,
    needsLine,
    searchCharts,
  } from "../chartInfo";
  import { chartIllustration } from "../chartIllustrations";
  import { createFocusTrap } from "../focus-trap";

  interface Props {
    catalog: BuilderCatalog;
    current: string;
    currentCategory: string;
    onpick: (chart: string, category: string) => void;
    onclose: () => void;
  }
  let { catalog, current, currentCategory, onpick, onclose }: Props = $props();

  let query = $state("");
  // svelte-ignore state_referenced_locally
  let selectedCategory = $state(current ? currentCategory : "all");
  let previewed = $state<{ name: string; cat: string } | null>(null);
  let searchEl = $state<HTMLInputElement | null>(null);
  let modalEl = $state<HTMLDivElement | null>(null);

  const total = $derived(distinctChartCount(catalog));

  const groups = $derived.by(() => {
    if (query.trim()) return searchCharts(catalog, query);
    const all = searchCharts(catalog, "");
    return selectedCategory === "all" ? all : all.filter((g) => g.category === selectedCategory);
  });
  const showHeaders = $derived(query.trim() !== "" || selectedCategory === "all");

  // Hovered or focused tile, otherwise the current chart, otherwise the first tile shown.
  const shown = $derived.by(() => {
    const flat = groups.flatMap((g) => g.charts.map((name) => ({ name, cat: g.category })));
    const hit = (p: { name: string; cat: string } | null) =>
      p ? flat.find((f) => f.name === p.name && f.cat === p.cat) : undefined;
    return (
      hit(previewed) ??
      hit(current ? { name: current, cat: currentCategory } : null) ??
      flat.find((f) => f.name === current) ??
      flat[0] ??
      null
    );
  });
  const needs = $derived(shown ? chartNeeds(shown.name, catalog) : null);

  function onSearchKey(e: KeyboardEvent) {
    if (e.key !== "Enter" || !query.trim()) return;
    const g = groups[0];
    if (g?.charts.length) onpick(g.charts[0], g.category);
  }

  function onKey(e: KeyboardEvent) {
    if (e.key === "Escape") onclose();
  }

  onMount(() => {
    const opener = document.activeElement as HTMLElement | null;
    const trap = modalEl ? createFocusTrap(modalEl) : null;
    searchEl?.focus();
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("keydown", onKey);
      trap?.detach();
      // The first pick from the empty state swaps the empty chart button for
      // the filled one, so the captured opener may be gone: fall back to the
      // chart button that replaced it, once the page has finished updating.
      if (opener && opener.isConnected && opener !== document.body) opener.focus();
      else void tick().then(() => document.getElementById("chart-btn")?.focus());
    };
  });
</script>

<div class="overlay" role="presentation" onclick={onclose}>
  <div
    bind:this={modalEl}
    class="modal"
    role="dialog"
    aria-modal="true"
    aria-label="Choose a chart"
    tabindex="-1"
    onclick={(e) => e.stopPropagation()}
    onkeydown={() => {}}
  >
    <header class="m-head">
      <h3>Choose a chart</h3>
      <input
        bind:this={searchEl}
        type="search"
        class="search"
        placeholder="Search charts…"
        aria-label="Search charts"
        bind:value={query}
        onkeydown={onSearchKey}
      />
      <button type="button" class="x" aria-label="Close" onclick={onclose}>×</button>
    </header>

    <div class="m-body">
      <nav class="m-side" aria-label="Chart categories">
        <button
          type="button"
          class="cat"
          class:on={selectedCategory === "all" && !query.trim()}
          style="--c:var(--text)"
          onclick={() => { selectedCategory = "all"; query = ""; }}
        >
          <span class="dot"></span>All charts<span class="n">{total}</span>
        </button>
        {#each catalog.categories as c (c.category)}
          <button
            type="button"
            class="cat"
            class:on={selectedCategory === c.category && !query.trim()}
            style="--c:{categoryColor(c.category)}"
            onclick={() => { selectedCategory = c.category; query = ""; }}
          >
            <span class="dot"></span>{c.category}<span class="n">{c.charts.length}</span>
          </button>
        {/each}
      </nav>

      <div class="m-main">
        {#each groups as g (g.category)}
          {@const col = categoryColor(g.category)}
          {#if showHeaders}
            <div class="sec-h" style="--c:{col}">{g.category}</div>
          {/if}
          <div class="grid">
            {#each g.charts as name (name)}
              <button
                type="button"
                class="tile"
                class:cur={name === current}
                style="--c:{col}"
                onmouseenter={() => (previewed = { name, cat: g.category })}
                onfocus={() => (previewed = { name, cat: g.category })}
                onclick={() => onpick(name, g.category)}
              >
                <span class="ill">{@html chartIllustration(name, col)}</span>
                <span class="nm">{name}</span>
                <span class="req">{needsLine(name, catalog)}</span>
              </button>
            {/each}
          </div>
        {/each}
        {#if !groups.length}
          <p class="empty">
            {query.trim() ? `No charts match '${query.trim()}'` : "No charts in this group"}
          </p>
        {/if}
      </div>

      <aside class="detail" aria-label="Chart preview">
        {#if shown && needs}
          {@const col = categoryColor(shown.cat)}
          <div class="big">{@html chartIllustration(shown.name, col)}</div>
          <h4>{shown.name}</h4>
          {#if chartDescription(shown.name, catalog)}
            <p>{chartDescription(shown.name, catalog)}</p>
          {/if}
          {#if needs.required.length || needs.optional.length}
            <div class="needs-h">Needs</div>
          {/if}
          {#if needs.required.length}
            <ul class="needs">
              {#each needs.required as r, i (i)}<li>{r}</li>{/each}
            </ul>
          {/if}
          {#if needs.optional.length}
            <div class="opt">Optional: {needs.optional.join(", ")}</div>
          {/if}
          <button type="button" class="use" onclick={() => onpick(shown.name, shown.cat)}>
            Use this chart
          </button>
        {/if}
      </aside>
    </div>
  </div>
</div>

<style>
  .overlay {
    position: fixed;
    inset: 0;
    z-index: 1500;
    background: rgba(10, 11, 15, 0.68);
    backdrop-filter: blur(10px);
    -webkit-backdrop-filter: blur(10px);
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 24px;
    padding-top: calc(var(--chrome-top, 0px) + 24px);
  }
  .modal {
    width: min(960px, calc(100vw - 48px));
    height: min(560px, calc(100vh - 48px));
    display: flex;
    flex-direction: column;
    border-radius: 16px;
    border: 1px solid var(--border-soft);
    background: #1b1c23;
    box-shadow: 0 30px 80px rgba(0, 0, 0, 0.6);
    overflow: hidden;
  }
  .m-head {
    display: flex;
    align-items: center;
    gap: 14px;
    padding: 14px 18px;
    border-bottom: 1px solid var(--border-soft);
    flex: none;
  }
  .m-head h3 { margin: 0; font-size: 16px; }
  .search {
    flex: 1;
    max-width: 340px;
    padding: 8px 12px;
    border-radius: 9px;
    background: rgba(255, 255, 255, 0.05);
    border: 1px solid var(--border-soft);
    color: var(--text);
    font-size: 13px;
  }
  .x {
    margin-left: auto;
    width: 30px;
    height: 30px;
    padding: 0;
    border-radius: 8px;
    border: 1px solid var(--border-soft);
    background: transparent;
    color: var(--muted);
    font-size: 16px;
    cursor: pointer;
  }
  .x:hover { color: var(--text); }
  .m-body { display: flex; flex: 1; min-height: 0; }
  .m-side {
    width: 210px;
    flex: none;
    border-right: 1px solid var(--border-soft);
    padding: 10px 8px;
    overflow: auto;
  }
  .cat {
    width: 100%;
    display: flex;
    align-items: center;
    gap: 9px;
    padding: 8px 10px;
    border: none;
    border-radius: 8px;
    background: transparent;
    color: var(--muted);
    font-size: 13px;
    text-align: left;
    cursor: pointer;
  }
  .cat:hover { color: var(--text); }
  .cat .dot { width: 9px; height: 9px; border-radius: 3px; background: var(--c); flex: none; }
  .cat .n { margin-left: auto; font-size: 11px; color: #6c7080; }
  .cat.on { background: color-mix(in srgb, var(--c) 14%, transparent); color: var(--text); }
  .m-main { flex: 1; min-width: 0; overflow: auto; padding: 16px 18px; }
  .grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(132px, 1fr));
    gap: 10px;
  }
  .tile {
    display: flex;
    flex-direction: column;
    text-align: left;
    padding: 8px;
    border: 1px solid var(--border-soft);
    border-radius: 11px;
    background: rgba(255, 255, 255, 0.025);
    color: var(--text);
    cursor: pointer;
    font-family: inherit;
  }
  .tile:hover,
  .tile:focus-visible {
    border-color: color-mix(in srgb, var(--c) 70%, transparent);
    background: color-mix(in srgb, var(--c) 7%, transparent);
  }
  .tile.cur {
    border-color: var(--c);
    background: color-mix(in srgb, var(--c) 10%, transparent);
    box-shadow: 0 0 0 1px var(--c) inset;
  }
  .tile .ill {
    display: grid;
    place-items: center;
    height: 76px;
    border-radius: 7px;
    background: rgba(0, 0, 0, 0.28);
  }
  .tile .ill :global(svg) { width: 100%; height: 72px; }
  .tile .nm { font-size: 12.5px; font-weight: 600; margin: 7px 2px 1px; }
  .tile .req { font-size: 11px; color: var(--muted); margin: 0 2px; }
  .sec-h {
    display: flex;
    align-items: center;
    gap: 8px;
    margin: 18px 0 10px;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: var(--c);
  }
  .sec-h:first-child { margin-top: 0; }
  .sec-h::after {
    content: "";
    flex: 1;
    height: 1px;
    background: linear-gradient(90deg, var(--c), transparent);
    opacity: 0.6;
  }
  .empty { margin: 30px 0; text-align: center; color: var(--muted); font-size: 13px; }
  .detail {
    width: 250px;
    flex: none;
    border-left: 1px solid var(--border-soft);
    padding: 16px;
    overflow: auto;
  }
  .detail .big {
    display: grid;
    place-items: center;
    height: 130px;
    border-radius: 10px;
    background: rgba(0, 0, 0, 0.28);
  }
  .detail .big :global(svg) { width: 100%; height: 120px; }
  .detail h4 { margin: 12px 0 4px; font-size: 15px; }
  .detail p { margin: 0 0 10px; color: var(--muted); font-size: 12.5px; line-height: 1.45; }
  .needs-h {
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--muted);
    margin-bottom: 4px;
  }
  .needs { margin: 0 0 4px; padding-left: 18px; font-size: 12.5px; }
  .opt { font-size: 12px; color: var(--muted); margin-bottom: 12px; }
  .use {
    width: 100%;
    margin-top: 6px;
    padding: 8px 14px;
    border: none;
    border-radius: 9px;
    background: var(--accent);
    color: #fff;
    font-weight: 600;
    font-size: 13px;
    cursor: pointer;
  }
</style>
