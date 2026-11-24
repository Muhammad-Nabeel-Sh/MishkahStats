<script lang="ts">
  import { tt } from "../i18n";
  import { onMount } from "svelte";
  import {
    getRuns,
    getRunCode,
    getRunRecipe,
    replayRun,
    deleteRun,
    clearRuns,
    runsBatch,
    type RunRecord,
    type ScriptEnvelope,
    type BatchPayload,
  } from "../api";
  import { activeDatasetId, currentPage } from "../stores";
  import BlockRenderer from "./BlockRenderer.svelte";
  import StepByStepPanel from "./StepByStepPanel.svelte";

  let runs = $state<RunRecord[]>([]);
  let filter = $state<"all" | "analysis" | "script" | "prep">("all");
  let loading = $state(false);
  let errorMsg = $state<string | null>(null);

  let selected = $state<Record<string, boolean>>({});
  let stopOnError = $state(false);
  let batchRunning = $state(false);
  let batchResult = $state<BatchPayload | null>(null);

  let codeFor = $state<string | null>(null);
  let codeText = $state("");
  let recipeFor = $state<string | null>(null);
  let recipeText = $state("");
  let replayResult = $state<ScriptEnvelope | null>(null);
  let replayTitle = $state("");

  const selectedIds = $derived(Object.keys(selected).filter((k) => selected[k]));
  const allSelected = $derived(runs.length > 0 && selectedIds.length === runs.length);

  async function load() {
    loading = true;
    errorMsg = null;
    try {
      runs = (await getRuns(filter === "all" ? undefined : filter)).runs;
    } catch (e) {
      errorMsg = String(e);
    } finally {
      loading = false;
    }
  }

  onMount(load);

  function toggle(id: string) {
    selected = { ...selected, [id]: !selected[id] };
  }

  function toggleAll() {
    if (allSelected) {
      selected = {};
    } else {
      const next: Record<string, boolean> = {};
      for (const r of runs) next[r.id] = true;
      selected = next;
    }
  }

  async function showCode(rec: RunRecord) {
    try {
      const { code } = await getRunCode(rec.id);
      codeFor = rec.id;
      codeText = code;
    } catch (e) {
      errorMsg = String(e);
    }
  }

  async function showRecipe(rec: RunRecord) {
    try {
      const recipe = await getRunRecipe(rec.id);
      recipeFor = rec.id;
      recipeText = JSON.stringify(recipe, null, 2);
    } catch (e) {
      errorMsg = String(e);
    }
  }

  async function doReplay(rec: RunRecord) {
    replayResult = null;
    replayTitle = rec.title || rec.ref;
    try {
      replayResult = await replayRun(rec.id);
      await load();
    } catch (e) {
      errorMsg = String(e);
    }
  }

  async function doDelete(rec: RunRecord) {
    await deleteRun(rec.id).catch((e) => (errorMsg = String(e)));
    await load();
  }

  async function doClear() {
    await clearRuns().catch((e) => (errorMsg = String(e)));
    selected = {};
    await load();
  }

  async function runSelectedBatch() {
    if (!selectedIds.length) return;
    batchRunning = true;
    batchResult = null;
    errorMsg = null;
    try {
      batchResult = await runsBatch(selectedIds, stopOnError);
      await load();
    } catch (e) {
      errorMsg = String(e);
    } finally {
      batchRunning = false;
    }
  }

  function downloadText(name: string, text: string) {
    const blob = new Blob([text], { type: "text/plain" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = name;
    a.click();
    URL.revokeObjectURL(url);
  }

  function openDataset(id: string | null) {
    if (!id) return;
    activeDatasetId.set(id);
    currentPage.set("data");
  }

  function fmtTime(ts: string): string {
    const d = new Date(ts);
    return isNaN(d.getTime()) ? ts : d.toLocaleString();
  }

  function fmtDuration(ms: number | null): string {
    if (ms == null) return "";
    return ms < 1000 ? `${ms} ms` : `${(ms / 1000).toFixed(2)} s`;
  }
</script>

<h2>{$tt("Run history")}</h2>
<p class="muted">
  Every analysis and script run is recorded so it can be replayed, exported as
  runnable code, exported as a recipe, or re-run as a <strong>batch</strong>.
</p>

<div class="hist-toolbar">
  <label>
    Show
    <select bind:value={filter} onchange={load}>
      <option value="all">All runs</option>
      <option value="analysis">Analyses</option>
      <option value="script">Scripts</option>
      <option value="prep">Data prep</option>
    </select>
  </label>
  <button class="secondary" onclick={load} disabled={loading}>
    {loading ? "Loading…" : "Refresh"}
  </button>
  <div class="spacer"></div>
  <label class="chk">
    <input type="checkbox" bind:checked={stopOnError} />
    stop on error
  </label>
  <button onclick={runSelectedBatch} disabled={!selectedIds.length || batchRunning}>
    {batchRunning ? "Running batch…" : `Run selected (${selectedIds.length})`}
  </button>
  <button class="danger" onclick={doClear} disabled={!runs.length}>Clear all</button>
</div>

{#if errorMsg}
  <div class="sec sec-error">{errorMsg}</div>
{/if}

{#if runs.length === 0 && !loading}
  <p class="muted">No runs recorded yet.</p>
{:else}
  <table class="hist-table">
    <thead>
      <tr>
        <th class="pick">
          <input
            type="checkbox"
            checked={allSelected}
            aria-label="Select all"
            onchange={toggleAll}
          />
        </th>
        <th>Time</th>
        <th>Kind</th>
        <th>Run</th>
        <th>{$tt("Dataset")}</th>
        <th>Status</th>
        <th></th>
      </tr>
    </thead>
    <tbody>
      {#each runs as rec (rec.id)}
        <tr>
          <td class="pick">
            <input
              type="checkbox"
              checked={!!selected[rec.id]}
              aria-label={`Select ${rec.title || rec.ref}`}
              onchange={() => toggle(rec.id)}
            />
          </td>
          <td class="muted">{fmtTime(rec.ts)}</td>
          <td><span class="kind">{rec.kind}</span></td>
          <td>
            {rec.title || rec.ref}
            {#if rec.duration_ms != null}
              <span class="muted"> · {fmtDuration(rec.duration_ms)}</span>
            {/if}
          </td>
          <td>
            {#if rec.dataset_id}
              <button class="link" onclick={() => openDataset(rec.dataset_id)}>
                {rec.dataset_id}
              </button>
            {:else}
              <span class="muted">—</span>
            {/if}
          </td>
          <td>
            <span class="status {rec.status}">{rec.status}</span>
          </td>
          <td class="actions">
            <button class="ghost small" onclick={() => doReplay(rec)}>Replay</button>
            <button class="ghost small" onclick={() => showCode(rec)}>Code</button>
            <button class="ghost small" onclick={() => showRecipe(rec)}>Recipe</button>
            <button class="ghost small danger" onclick={() => doDelete(rec)}>{$tt("Delete")}</button>
          </td>
        </tr>
      {/each}
    </tbody>
  </table>
{/if}

{#if batchResult}
  <div class="panel">
    <div class="panel-head">
      <strong>Batch result</strong>
      <span class="muted">
        {batchResult.summary.ok} ok · {batchResult.summary.failed} failed ·
        {batchResult.summary.ran} of {batchResult.summary.total} run
      </span>
      <button class="ghost small" onclick={() => (batchResult = null)}>{$tt("Close")}</button>
    </div>
    {#each batchResult.results as env, i (i)}
      <details class="batch-item" open={batchResult.results.length <= 3}>
        <summary>
          <span class="status {env.ok ? 'done' : 'error'}">{env.ok ? "ok" : "failed"}</span>
          {env.recipe?.title || env.title || `Result ${i + 1}`}
        </summary>
        {#if !env.ok && env.error}
          <div class="sec sec-error">{env.error}</div>
        {/if}
        <BlockRenderer blocks={env.blocks} cacheKey={`batch-${i}`} />
        {#if env.steps?.length}
          <StepByStepPanel steps={env.steps ?? null} />
        {/if}
        {#if env.stdout}
          <pre class="code">{env.stdout}</pre>
        {/if}
      </details>
    {/each}
  </div>
{/if}

{#if codeFor}
  <div class="panel">
    <div class="panel-head">
      <strong>Reproducible code</strong>
      <button class="ghost small" onclick={() => (codeFor = null)}>{$tt("Close")}</button>
    </div>
    <pre class="code">{codeText}</pre>
    <button class="secondary small" onclick={() => navigator.clipboard?.writeText(codeText)}>
      {$tt("Copy")}
    </button>
  </div>
{/if}

{#if recipeFor}
  <div class="panel">
    <div class="panel-head">
      <strong>Recipe (JSON)</strong>
      <button class="ghost small" onclick={() => (recipeFor = null)}>{$tt("Close")}</button>
    </div>
    <pre class="code">{recipeText}</pre>
    <button class="secondary small" onclick={() => downloadText("recipe.json", recipeText)}>
      Download
    </button>
    <button class="secondary small" onclick={() => navigator.clipboard?.writeText(recipeText)}>
      {$tt("Copy")}
    </button>
  </div>
{/if}

{#if replayResult}
  <div class="panel">
    <div class="panel-head">
      <strong>Replay: {replayTitle}</strong>
      <button class="ghost small" onclick={() => (replayResult = null)}>{$tt("Close")}</button>
    </div>
    {#if !replayResult.ok}
      <div class="sec sec-error">{replayResult.error}</div>
    {/if}
    <svelte:boundary>
      <BlockRenderer blocks={replayResult.blocks} cacheKey={`replay-${replayResult.run_id ?? "x"}`} />
      {#if replayResult.steps?.length}
        <StepByStepPanel steps={replayResult.steps ?? null} />
      {/if}
      {#snippet failed(error: unknown, reset: () => void)}
        <div class="sec sec-error">
          Render error: {error instanceof Error ? error.message : String(error)}
          <button class="ghost small" onclick={reset}>Retry</button>
        </div>
      {/snippet}
    </svelte:boundary>
  </div>
{/if}

<style>
  .hist-toolbar {
    display: flex;
    align-items: center;
    gap: 12px;
    margin: 12px 0;
    flex-wrap: wrap;
  }
  .hist-toolbar label {
    display: flex;
    align-items: center;
    gap: 6px;
    font-size: 13px;
    color: var(--muted);
  }
  .chk {
    font-size: 12px;
  }
  .spacer {
    flex: 1;
  }
  .hist-table {
    width: 100%;
    border-collapse: collapse;
    font-size: 13px;
  }
  .hist-table th {
    text-align: left;
    border-bottom: 2px solid rgba(255, 255, 255, 0.15);
    padding: 6px 10px 6px 0;
  }
  .hist-table td {
    border-bottom: 1px solid rgba(255, 255, 255, 0.07);
    padding: 6px 10px 6px 0;
    vertical-align: middle;
  }
  .pick {
    width: 30px;
  }
  .kind {
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    background: rgba(76, 120, 168, 0.22);
    color: #9dc0ec;
    border-radius: 12px;
    padding: 2px 8px;
  }
  .status {
    font-size: 12px;
  }
  .status.done {
    color: #6dd58a;
  }
  .status.error {
    color: #ff8a8a;
  }
  .actions {
    white-space: nowrap;
    text-align: right;
  }
  .link {
    background: none;
    border: none;
    color: var(--accent, #4da3ff);
    cursor: pointer;
    padding: 0;
    font: inherit;
  }
  .panel {
    margin-top: 18px;
    background: rgba(38, 39, 48, 0.35);
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: var(--radius);
    padding: 12px;
  }
  .panel-head {
    display: flex;
    align-items: center;
    gap: 12px;
    margin-bottom: 8px;
  }
  .batch-item {
    border-top: 1px solid rgba(255, 255, 255, 0.06);
    padding: 8px 0;
  }
  .batch-item summary {
    cursor: pointer;
    display: flex;
    align-items: center;
    gap: 10px;
    font-weight: 600;
    font-size: 13px;
  }
  .code {
    font-family: var(--font-mono, monospace);
    font-size: 12.5px;
    white-space: pre-wrap;
    background: rgba(0, 0, 0, 0.25);
    border-radius: 8px;
    padding: 10px;
    max-height: 340px;
    overflow: auto;
  }
  .small {
    padding: 4px 10px;
    font-size: 12px;
  }
</style>
