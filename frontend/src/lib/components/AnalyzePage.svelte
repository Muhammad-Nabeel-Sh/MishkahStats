<script lang="ts">
  import { onMount } from "svelte";
  import { getDatasets, getTests } from "../api";
  import { activeDatasetId, pendingTestId } from "../stores";
  import type { DatasetInfo, TestInfo } from "../types";
  import GenericDialog from "./dialogs/GenericDialog.svelte";

  let tests = $state<TestInfo[]>([]);
  let datasets = $state<DatasetInfo[]>([]);
  let selectedTestId = $state<string | null>(null);
  let error = $state("");

  onMount(async () => {
    try {
      [tests, datasets] = await Promise.all([getTests(), getDatasets()]);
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

  const groups = [...new Set(tests.map((t) => t.group))];
</script>

<h2>Analyze</h2>
{#if error}
  <div class="callout error">{error}</div>
{/if}

<div class="card">
  <label>Test</label>
  <div class="test-list">
    {#each tests as t (t.id)}
      <button
        class="secondary test-btn"
        class:selected={selectedTestId === t.id}
        onclick={() => (selectedTestId = t.id)}
      >
        <div>{t.name}</div>
        <div class="sub">{t.group}</div>
      </button>
    {/each}
  </div>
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
  .test-list {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
    gap: 8px;
    margin-top: 6px;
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
