<script lang="ts">
  import { onMount } from "svelte";
  import { getDatasets, getTests, getTestsGrouped } from "../api";
  import { activeDatasetId, pendingTestId } from "../stores";
  import type { DatasetInfo, TestInfo } from "../types";
  import GenericDialog from "./dialogs/GenericDialog.svelte";

  let tests = $state<TestInfo[]>([]);
  let groups = $state<{ main: string; sub: string | null; tests: string[] }[]>([]);
  let datasets = $state<DatasetInfo[]>([]);
  let selectedTestId = $state<string | null>(null);
  let error = $state("");

  onMount(async () => {
    try {
      [tests, groups, datasets] = await Promise.all([
        getTests(),
        getTestsGrouped(),
        getDatasets(),
      ]);
      if ($activeDatasetId == null && datasets.length > 0) {
        $activeDatasetId = datasets[0].id;
      }
      const pending = $pendingTestId;
      if (pending && tests.some((t) => t.id === pending)) {
        selectedTestId = pending;
      }
      pendingTestId.set(null);
    } catch (e) {
      error = String(e);
    }
  });

  const testById = $derived(new Map(tests.map((t) => [t.id, t])));
</script>

<h2>Analyze</h2>
{#if error}
  <div class="callout error">{error}</div>
{/if}

<div class="card">
  <label>Test</label>
  {#each groups as g (`${g.main}-${g.sub ?? ""}`)}
    <h4 class="cat-main">{g.main}</h4>
    {#if g.sub}
      <p class="cat-sub">{g.sub}</p>
    {/if}
    <div class="test-list">
      {#each g.tests as tid (tid)}
        {#if testById.get(tid)}
          <button
            class="secondary test-btn"
            class:selected={selectedTestId === tid}
            onclick={() => (selectedTestId = tid)}
          >
            <div>{testById.get(tid)!.name}</div>
          </button>
        {/if}
      {/each}
    </div>
  {/each}
</div>

{#if selectedTestId && $activeDatasetId}
  {#if tests.find((t) => t.id === selectedTestId)?.spec}
    <GenericDialog
      test={tests.find((t) => t.id === selectedTestId)!}
      datasetId={$activeDatasetId}
    />
  {:else}
    <div class="callout">Dialog for "{selectedTestId}" lands in a later phase.</div>
  {/if}
{/if}

<style>
  .cat-main {
    margin: 16px 0 0;
    font-size: 15px;
    color: var(--text);
  }

  .cat-main:first-child {
    margin-top: 4px;
  }

  .cat-sub {
    color: var(--muted);
    font-size: 13px;
    margin: 0 0 6px;
  }

  .test-list {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
    gap: 8px;
    margin-top: 6px;
    margin-bottom: 10px;
  }

  .test-btn {
    text-align: left;
    padding: 10px 12px;
  }

  .test-btn.selected {
    border-color: var(--accent);
    background: var(--panel2);
  }

  .test-btn .sub {
    color: var(--muted);
    font-size: 11px;
    font-weight: 400;
    margin-top: 3px;
  }
</style>
