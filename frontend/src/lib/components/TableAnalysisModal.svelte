<script lang="ts">
  // Add an analysis to a data table, or edit one: choose it from the list, then fill in its dialog.
  import { onMount } from "svelte";
  import type { ExtraAnalysis } from "../dataTables";
  import { canAddToTable } from "../extraAnalyses";
  import { trapFocus } from "../focus-trap";
  import { nameMatches } from "../nameSearch";
  import type { TestInfo } from "../types";
  import GenericDialog from "./dialogs/GenericDialog.svelte";

  let {
    tests,
    catalogError,
    datasetId,
    datasetReady,
    tableError,
    editing,
    onsave,
    onclose,
  }: {
    tests: TestInfo[];
    catalogError: string;
    datasetId: string | null;
    /** The dataset holds what the table shows now, so its columns can be offered. */
    datasetReady: boolean;
    /** Why the table could not be saved to its dataset, or "". */
    tableError: string;
    /** The analysis to edit; null adds a new one. */
    editing: ExtraAnalysis | null;
    onsave: (test: TestInfo, params: Record<string, unknown>) => void;
    onclose: () => void;
  } = $props();

  let picked = $state<TestInfo | null>(null);
  let query = $state("");
  let modalEl = $state<HTMLDivElement | null>(null);

  const test = $derived(
    editing
      ? (tests.find((t) => t.id === editing.test_id && canAddToTable(t)) ?? null)
      : picked,
  );
  const groups = $derived.by(() => {
    const out = new Map<string, TestInfo[]>();
    for (const t of tests) {
      if (!t.spec || !canAddToTable(t) || !nameMatches(t.name, query)) continue;
      out.set(t.group, [...(out.get(t.group) ?? []), t]);
    }
    return [...out];
  });

  onMount(() => {
    (modalEl?.querySelector<HTMLElement>("input[type=search]") ?? modalEl)?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onclose();
    };
    window.addEventListener("keydown", onKey, true);
    return () => window.removeEventListener("keydown", onKey, true);
  });
</script>

<div class="root">
  <button class="backdrop" tabindex="-1" aria-label="Close without saving" onclick={onclose}></button>
  <div
    bind:this={modalEl}
    class="modal"
    role="dialog"
    aria-modal="true"
    aria-labelledby="table-analysis-title"
    tabindex="-1"
    use:trapFocus
  >
    <div class="head">
      <h3 id="table-analysis-title">
        {editing ? `Edit ${editing.title}` : "Add analysis to this table"}
      </h3>
      <span class="grow"></span>
      {#if picked}
        <button class="ghost small" onclick={() => (picked = null)}>Back to the list</button>
      {/if}
      <button class="ghost small" onclick={onclose}>Close</button>
    </div>

    {#if catalogError}
      <div class="sec sec-error">The list of analyses could not be read: {catalogError}</div>
    {:else if tests.length === 0}
      <p class="hint">Loading the analyses…</p>
    {:else if test}
      {#if tableError}
        <div class="sec sec-error">The table could not be saved, so its columns are not known: {tableError}</div>
      {:else if !datasetReady || !datasetId}
        <p class="hint">Saving the table…</p>
      {:else}
        <div class="dialog-body">
          <GenericDialog
            {test}
            {datasetId}
            initialParams={editing?.params}
            onParams={(params) => onsave(test, params)}
          />
        </div>
      {/if}
    {:else if editing}
      <div class="sec sec-error">This app has no analysis “{editing.test_id}” that a table can keep.</div>
    {:else}
      <p class="hint">
        It runs on this table and again whenever a value changes. Steps that change data are not listed.
      </p>
      <input type="search" bind:value={query} placeholder="Search analyses…" aria-label="Search analyses" />
      <div class="list">
        {#each groups as [group, items] (group)}
          <h4>{group}</h4>
          {#each items as t (t.id)}
            <button class="item" onclick={() => (picked = t)}>{t.name}</button>
          {/each}
        {:else}
          <p class="hint">No analysis has that name.</p>
        {/each}
      </div>
    {/if}
  </div>
</div>

<style>
  .root {
    position: fixed;
    inset: 0;
    z-index: 2200;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 24px;
    padding-top: calc(var(--chrome-top, 0px) + 24px);
  }

  .backdrop {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    padding: 0;
    border: 0;
    border-radius: 0;
    background: rgba(10, 11, 15, 0.72);
    box-shadow: none;
  }

  .modal {
    position: relative;
    width: min(860px, 100%);
    max-height: 86vh;
    overflow: auto;
    background: rgba(24, 27, 36, 0.98);
    border: 1px solid var(--border-soft);
    border-radius: 12px;
    padding: 18px 20px;
    box-shadow: 0 24px 70px rgba(0, 0, 0, 0.55);
    outline: none;
  }

  .head {
    display: flex;
    align-items: center;
    gap: 8px;
    margin-bottom: 12px;
  }

  .head h3 {
    margin: 0;
  }

  .grow {
    flex: 1;
  }

  .small {
    padding: 5px 12px;
    font-size: 13px;
  }

  .hint {
    margin: 0 0 10px;
    font-size: 0.85rem;
    color: var(--muted);
  }

  .list {
    margin-top: 10px;
    height: 52vh;
    overflow-y: auto;
  }

  .list h4 {
    margin: 12px 0 4px;
    font-size: 12px;
    color: var(--muted);
  }

  .item {
    display: block;
    width: 100%;
    padding: 6px 10px;
    border: 0;
    background: transparent;
    box-shadow: none;
    color: var(--text);
    font-size: 13.5px;
    text-align: left;
  }

  .item:hover,
  .item:focus-visible {
    background: rgba(255, 255, 255, 0.08);
  }

  .dialog-body :global(.card) {
    background: transparent;
    border: none;
    padding: 0;
    margin-bottom: 0;
    box-shadow: none;
    backdrop-filter: none;
  }
</style>
