<script lang="ts">
  import { onMount } from "svelte";
  import { getDatasets } from "../api";
  import { IMPORT_ACCEPT, chooseDefine, chooseImport, choosePicker, closeLaunch, lastTimeLabel } from "../launch";
  import { activeDatasetId } from "../stores";
  import { trapFocus } from "../focus-trap";
  import type { DatasetInfo } from "../types";

  let datasets = $state<DatasetInfo[]>([]);
  let loaded = $state(false);
  let firstCard: HTMLButtonElement | undefined = $state();
  let fileInput: HTMLInputElement | undefined = $state();

  const builtinCount = $derived(datasets.filter((d) => d.source === "builtin").length);
  const last = $derived(loaded ? lastTimeLabel(datasets, $activeDatasetId) : null);

  onMount(() => {
    firstCard?.focus();
    getDatasets()
      .then((list) => {
        datasets = list;
        loaded = true;
      })
      .catch(() => {});
  });

  function onFile(e: Event) {
    const input = e.currentTarget as HTMLInputElement;
    const file = input.files?.[0];
    input.value = "";
    if (file) chooseImport(file);
  }

  function onKey(e: KeyboardEvent) {
    if (e.key === "Escape") {
      if (e.defaultPrevented) return;
      e.preventDefault();
      closeLaunch();
    }
  }
</script>

<svelte:window onkeydown={onKey} />

<div class="lp-backdrop" use:trapFocus>
  <div class="lp-modal" role="dialog" aria-modal="true" aria-labelledby="lp-title">
    <button type="button" class="x" aria-label="Close" onclick={closeLaunch}>✕</button>
    <h4 id="lp-title">How would you like to start?</h4>
    <p class="sub">You can switch data at any time from the Data page.</p>

    <div class="cards">
      <button type="button" class="card" bind:this={firstCard} onclick={choosePicker}>
        <span class="ic" style="background: var(--green)">
          <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
            <ellipse cx="12" cy="6" rx="7" ry="3" /><path d="M5 6v6c0 1.7 3.1 3 7 3s7-1.3 7-3V6" /><path d="M5 12v6c0 1.7 3.1 3 7 3s7-1.3 7-3v-6" />
          </svg>
        </span>
        <b>Use a built-in dataset</b>
        <span class="line">
          {#if loaded && builtinCount > 0}
            {builtinCount} ready-made datasets for learning and trying out tests
          {:else}
            Ready-made datasets for learning and trying out tests
          {/if}
        </span>
      </button>
      <button type="button" class="card" onclick={() => fileInput?.click()}>
        <span class="ic" style="background: var(--accent)">
          <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
            <path d="M12 16V4" /><path d="M7 9l5-5 5 5" /><path d="M5 20h14" />
          </svg>
        </span>
        <b>Import your data</b>
        <span class="line">CSV, Excel, SPSS, Stata, SAS, R or Parquet</span>
      </button>
      <button type="button" class="card" onclick={chooseDefine}>
        <span class="ic" style="background: var(--amber)">
          <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
            <rect x="4" y="4" width="16" height="16" rx="2" /><path d="M4 10h16M10 4v16" />
          </svg>
        </span>
        <b>Enter data by hand</b>
        <span class="line">Define your variables, then type values into the spreadsheet</span>
      </button>
    </div>

    <input type="file" hidden accept={IMPORT_ACCEPT} bind:this={fileInput} onchange={onFile} />

    {#if last}
      <div class="foot"><span>Last time: {last}</span><span>Press Esc to keep it</span></div>
    {/if}
  </div>
</div>

<style>
  .lp-backdrop {
    position: fixed;
    inset: 0;
    z-index: 80;
    background: rgba(0, 0, 0, 0.55);
    display: flex;
    align-items: center;
    justify-content: center;
    padding-top: var(--chrome-top, 0px);
  }
  .lp-modal {
    position: relative;
    width: 560px;
    max-width: calc(100vw - 32px);
    max-height: calc(100vh - 32px);
    overflow: auto;
    background: var(--panel);
    color: var(--text);
    border: 1px solid var(--border);
    border-radius: 12px;
    box-shadow: 0 20px 60px rgba(0, 0, 0, 0.6);
    padding: 22px 22px 16px;
  }
  .x {
    position: absolute;
    right: 12px;
    top: 10px;
    background: none;
    border: 0;
    color: var(--muted);
    font-size: 15px;
    cursor: pointer;
  }
  h4 { margin: 0 0 4px; font-size: 19px; font-weight: 600; }
  .sub { margin: 0 0 16px; font-size: 13px; color: var(--muted); }
  .cards { display: flex; gap: 12px; }
  .card {
    flex: 1;
    min-width: 0;
    text-align: left;
    font: inherit;
    color: var(--text);
    background: var(--panel2);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 14px 12px;
    cursor: pointer;
    /* A button centres its content vertically; keep every card's content at the top. */
    display: flex;
    flex-direction: column;
    justify-content: flex-start;
    align-items: stretch;
  }
  .card:hover, .card:focus-visible { border-color: var(--accent); }
  .ic {
    display: flex;
    align-items: center;
    justify-content: center;
    width: 32px;
    height: 32px;
    border-radius: 8px;
    margin-bottom: 10px;
    color: var(--panel);
  }
  .card b { display: block; font-size: 14.5px; margin-bottom: 4px; }
  .line { display: block; font-size: 12px; color: var(--muted); line-height: 1.35; }
  .foot { margin-top: 14px; font-size: 12px; color: var(--muted); display: flex; justify-content: space-between; }
</style>
