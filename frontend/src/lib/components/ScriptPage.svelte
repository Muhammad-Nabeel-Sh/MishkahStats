<script lang="ts">
  import { tt } from "../i18n";
  import { onMount, onDestroy } from "svelte";
  import {
    getDatasets,
    getScriptExamples,
    getScriptSession,
    submitScriptJob,
    getScriptJob,
    cancelScriptJob,
    exportScript,
    type ScriptEnvelope,
    type ScriptExample,
  } from "../api";
  import type { DatasetInfo } from "../types";
  import { activeDatasetId, currentPage, datasetEdited } from "../stores";
  import ScriptEditor from "./ScriptEditor.svelte";
  import BlockRenderer from "./BlockRenderer.svelte";
  import StepByStepPanel from "./StepByStepPanel.svelte";
  import ScriptExamplesModal from "./ScriptExamplesModal.svelte";

  const WELCOME = `# Statistics Desktop script editor
# 'data' is the active dataset (a pandas DataFrame).
show(data.head())
table(data.describe().T.reset_index(), title="Summary")
`;

  let datasets = $state<DatasetInfo[]>([]);
  let examples = $state<ScriptExample[]>([]);
  let session = $state<Record<string, unknown> | null>(null);

  let language = $state<"python" | "r">("python");
  let datasetId = $state<string>("");
  let timeout = $state<number>(60);
  let seed = $state<number | null>(null);
  let source = $state<string>(WELCOME);

  let running = $state(false);
  let runId = $state<string | null>(null);
  let result = $state<ScriptEnvelope | null>(null);
  let errorMsg = $state<string | null>(null);
  let tab = $state<"result" | "console" | "saved">("result");
  let poll: ReturnType<typeof setInterval> | null = null;
  let examplesOpen = $state(false);

  onMount(async () => {
    try {
      datasets = await getDatasets();
    } catch (e) {
      errorMsg = `Could not load datasets: ${e}`;
    }
    try {
      examples = (await getScriptExamples()).examples;
    } catch {
      examples = [];
    }
    try {
      session = await getScriptSession();
    } catch {
      session = null;
    }
  });

  // Keep the dataset picker in sync with the app's active dataset.
  $effect(() => {
    if ($activeDatasetId && datasets.some((d) => d.id === $activeDatasetId)) {
      datasetId = $activeDatasetId;
    }
  });

  $effect(() => {
    // Refresh the picker when datasets change elsewhere.
    if ($datasetEdited >= 0) {
      getDatasets().then((d) => (datasets = d)).catch(() => {});
    }
  });

  onDestroy(stopPolling);

  async function run() {
    if (running || !source.trim()) return;
    running = true;
    errorMsg = null;
    result = null;
    try {
      const { run_id } = await submitScriptJob({
        language,
        source,
        dataset_id: datasetId || null,
        timeout,
        seed,
        title: "Script",
      });
      runId = run_id;
      poll = setInterval(() => pollJob(run_id), 400);
    } catch (e) {
      running = false;
      errorMsg = String(e);
    }
  }

  async function pollJob(id: string) {
    try {
      const job = await getScriptJob(id);
      if (job.status === "running") return;
      stopPolling();
      running = false;
      runId = null;
      if (job.result) {
        result = job.result;
        tab = job.result.ok ? (job.result.saved_datasets.length ? "saved" : "result") : "result";
      } else {
        errorMsg = job.error ?? "Script failed.";
      }
      if (result && !result.ok && result.error) {
        errorMsg = result.error;
      }
    } catch (e) {
      stopPolling();
      running = false;
      runId = null;
      errorMsg = String(e);
    }
  }

  function stopPolling() {
    if (poll) {
      clearInterval(poll);
      poll = null;
    }
  }

  async function stop() {
    if (runId) await cancelScriptJob(runId).catch(() => {});
    stopPolling();
    running = false;
    runId = null;
  }

  function loadExample(e: ScriptExample) {
    source = e.source;
    language = e.language;
    if (e.dataset && datasets.some((d) => d.id === e.dataset)) {
      datasetId = e.dataset;
    }
  }

  async function doExport() {
    try {
      const { filename, code } = await exportScript(source, language);
      const blob = new Blob([code], { type: "text/x-python" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = filename;
      a.click();
      URL.revokeObjectURL(url);
    } catch (e) {
      errorMsg = String(e);
    }
  }

  function saveLocal() {
    localStorage.setItem("statsdesk.script", source);
  }

  function loadLocal() {
    const saved = localStorage.getItem("statsdesk.script");
    if (saved != null) source = saved;
  }

  function openDataset(id: string) {
    activeDatasetId.set(id);
    currentPage.set("data");
  }

  function fmtDuration(ms: number | undefined): string {
    if (!ms) return "";
    return ms < 1000 ? `${ms} ms` : `${(ms / 1000).toFixed(2)} s`;
  }

  const sessionLine = $derived.by(() => {
    if (!session) return "";
    const py = session.version ? `Python ${session.version}` : "Python";
    const r = session.r as { r_version?: string } | undefined;
    return r?.r_version ? `${py} · R ${r.r_version}` : py;
  });
</script>

<h2>{$tt("Script")}</h2>
<p class="muted">
  Write Python or R against the active dataset. Python: <code>data</code>,
  <code>table()</code>, <code>figure()</code>, <code>analyze()</code>,
  <code>sql()</code>, <code>r_call()</code>. R: <code>data</code>,
  <code>sd_table()</code>, <code>sd_figure()</code>, <code>sd_plot()</code>,
  <code>sd_save()</code>. Ctrl+Enter runs.
</p>

<div class="script-toolbar">
  <label>
    Language
    <select bind:value={language}>
      <option value="python">Python</option>
      <option value="r">R</option>
    </select>
  </label>
  <label>
    {$tt("Dataset")}
    <select bind:value={datasetId}>
      <option value="">— none —</option>
      {#each datasets as d (d.id)}
        <option value={d.id}>{d.label ?? d.id}</option>
      {/each}
    </select>
  </label>
  <label>
    Timeout (s)
    <input type="number" min="1" max="900" bind:value={timeout} />
  </label>
  <label>
    Seed
    <input type="number" placeholder="random" bind:value={seed} />
  </label>
  <div class="spacer"></div>
  <button class="secondary" onclick={() => (examplesOpen = true)}>
    Examples…{examples.length ? ` (${examples.length})` : ""}
  </button>
  {#if running}
    <button class="danger" onclick={stop}>Stop</button>
  {:else}
    <button onclick={run} disabled={!source.trim()}>Run ▶</button>
  {/if}
  <button class="secondary" onclick={doExport}>Export</button>
  <button class="secondary" onclick={saveLocal}>Save</button>
  <button class="secondary" onclick={loadLocal}>Load</button>
</div>

{#if errorMsg}
  <div class="sec sec-error">{errorMsg}</div>
{/if}

<div class="script-layout">
  <div class="pane">
    <ScriptEditor bind:value={source} {language} onrun={run} />
  </div>

  <div class="pane output-pane">
    <div class="tabs">
      <button class="tab" class:active={tab === "result"} onclick={() => (tab = "result")}>
        Result {result ? `(${result.blocks.length})` : ""}
      </button>
      <button class="tab" class:active={tab === "console"} onclick={() => (tab = "console")}>
        Console
      </button>
      <button class="tab" class:active={tab === "saved"} onclick={() => (tab = "saved")}>
        Saved {result?.saved_datasets.length ? `(${result.saved_datasets.length})` : ""}
      </button>
      {#if running}<span class="badge">running…</span>{/if}
    </div>

    {#if tab === "result"}
      {#if !result}
        <p class="muted">Run a script to see output here.</p>
      {:else}
        <svelte:boundary>
          <BlockRenderer
            blocks={result.blocks}
            cacheKey={result.run_id ?? "script"}
            plainFigures
          />
          {#if result.steps?.length}
            <StepByStepPanel steps={result.steps ?? null} />
          {/if}
          {#snippet failed(error: unknown, reset: () => void)}
            <div class="sec sec-error">
              Render error: {error instanceof Error ? error.message : String(error)}
              <button class="ghost small" onclick={reset}>Retry</button>
            </div>
          {/snippet}
        </svelte:boundary>
      {/if}
    {:else if tab === "console"}
      <pre class="console">{result?.stdout || "(no stdout)"}</pre>
      {#if result?.stderr}
        <pre class="console stderr">{result.stderr}</pre>
      {/if}
      {#if result?.traceback}
        <pre class="console stderr">{result.traceback}</pre>
      {/if}
    {:else}
      {#if !result?.saved_datasets.length}
        <p class="muted">
          No datasets saved. Use <code>save_dataset("name", df)</code> in a script.
        </p>
      {:else}
        <ul class="saved-list">
          {#each result.saved_datasets as s (s.dataset_id)}
            <li>
              <code>{s.dataset_id}</code>
              <span class="muted">{s.rows} rows × {s.cols} cols</span>
              <button class="ghost small" onclick={() => openDataset(s.dataset_id)}>
                Open in Data
              </button>
            </li>
          {/each}
        </ul>
      {/if}
    {/if}
  </div>
</div>

{#if result}
  <div class="provenance muted">
    {result.ok ? "Completed" : "Failed"} in {fmtDuration(result.duration_ms)}
    {#if sessionLine}· {sessionLine}{/if}
  </div>
{/if}

{#if examplesOpen}
  <ScriptExamplesModal
    {examples}
    onuse={(ex) => {
      loadExample(ex);
      examplesOpen = false;
    }}
    onclose={() => (examplesOpen = false)}
  />
{/if}

<style>
  .script-toolbar {
    display: flex;
    flex-wrap: wrap;
    align-items: end;
    gap: 10px;
    margin: 12px 0;
  }
  .script-toolbar label {
    display: flex;
    flex-direction: column;
    gap: 3px;
    font-size: 12px;
    color: var(--muted);
  }
  .script-toolbar input[type="number"] {
    width: 90px;
  }
  .spacer {
    flex: 1;
  }
  .script-layout {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 16px;
    align-items: start;
  }
  @media (max-width: 1100px) {
    .script-layout {
      grid-template-columns: 1fr;
    }
  }
  .pane {
    min-width: 0;
  }
  .output-pane {
    background: rgba(38, 39, 48, 0.35);
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: var(--radius);
    padding: 12px;
    min-height: 320px;
  }
  .tabs {
    display: flex;
    gap: 6px;
    align-items: center;
    margin-bottom: 10px;
  }
  .tab {
    background: none;
    border: none;
    border-bottom: 2px solid transparent;
    padding: 4px 8px;
    color: var(--muted);
    cursor: pointer;
    font-size: 13px;
  }
  .tab.active {
    color: var(--fg, #fafafa);
    border-bottom-color: var(--accent, #4da3ff);
  }
  .badge {
    margin-left: auto;
    background: rgba(76, 120, 168, 0.25);
    color: #8fb8e8;
    border-radius: 20px;
    padding: 2px 10px;
    font-size: 11px;
  }
  .console {
    font-family: var(--font-mono, monospace);
    font-size: 12.5px;
    white-space: pre-wrap;
    word-break: break-word;
    background: rgba(0, 0, 0, 0.25);
    border-radius: 8px;
    padding: 10px;
    margin: 0 0 10px;
    max-height: 320px;
    overflow: auto;
  }
  .console.stderr {
    color: #ffb4b4;
  }
  .saved-list {
    list-style: none;
    padding: 0;
    margin: 0;
  }
  .saved-list li {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 8px 0;
    border-bottom: 1px solid rgba(255, 255, 255, 0.06);
  }
  .provenance {
    margin-top: 10px;
    font-size: 12px;
  }
  .small {
    padding: 4px 10px;
    font-size: 12px;
  }
</style>
