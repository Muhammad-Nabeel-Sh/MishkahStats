<script lang="ts">
  import { onMount } from "svelte";
  import {
    getDatasets,
    getTests,
    getRuns,
    getRunRecipe,
    getPipelines,
    savePipeline,
    deletePipeline,
    runPipelineAdhoc,
    getPipelineExamples,
    getVariables,
    type RunRecord,
    type Pipeline,
    type PipelineStep,
    type PipelineRun,
    type PipelineExample,
  } from "../api";
  import type { DatasetInfo, TestInfo, SpecField, VariableInfo } from "../types";
  import { activeDatasetId, currentPage } from "../stores";
  import BlockRenderer from "./BlockRenderer.svelte";
  import StepByStepPanel from "./StepByStepPanel.svelte";
  import PipelineExamplesModal from "./PipelineExamplesModal.svelte";

  let datasets = $state<DatasetInfo[]>([]);
  let tests = $state<TestInfo[]>([]);
  let recentRuns = $state<RunRecord[]>([]);
  let pipelines = $state<Pipeline[]>([]);

  let currentId = $state<string | null>(null);
  let name = $state("New pipeline");
  let datasetId = $state<string>("");
  let steps = $state<PipelineStep[]>([]);
  let paramDraft = $state<Record<number, string>>({});

  let running = $state(false);
  let errorMsg = $state<string | null>(null);
  let runResult = $state<PipelineRun | null>(null);
  let status = $state<string | null>(null);
  let pipelineExamples = $state<PipelineExample[]>([]);
  let examplesOpen = $state(false);
  let columns = $state<VariableInfo[]>([]);

  const testById = $derived(new Map(tests.map((t) => [t.id, t])));

  const testGroups = $derived.by(() => {
    const byCat = new Map<string, TestInfo[]>();
    for (const t of tests) {
      const list = byCat.get(t.category) ?? [];
      list.push(t);
      byCat.set(t.category, list);
    }
    return [...byCat.entries()]
      .map(([category, list]) => ({
        category,
        tests: list.sort((a, b) => a.name.localeCompare(b.name)),
      }))
      .sort((a, b) => a.category.localeCompare(b.category));
  });

  onMount(async () => {
    try {
      [datasets, tests] = await Promise.all([getDatasets(), getTests()]);
    } catch (e) {
      errorMsg = String(e);
    }
    try {
      recentRuns = (await getRuns()).runs.slice(0, 40);
    } catch {
      recentRuns = [];
    }
    try {
      pipelineExamples = (await getPipelineExamples()).examples;
    } catch {
      pipelineExamples = [];
    }
    await loadPipelines();
  });

  $effect(() => {
    if ($activeDatasetId && datasets.some((d) => d.id === $activeDatasetId) && !datasetId) {
      datasetId = $activeDatasetId;
    }
  });

  // Keep a column reference (names + labels) for the selected dataset so users
  // type column *names* — the params JSON uses names, not display labels.
  $effect(() => {
    const id = datasetId;
    if (!id) {
      columns = [];
      return;
    }
    getVariables(id).then((v) => (columns = v)).catch(() => (columns = []));
  });

  async function loadPipelines() {
    try {
      pipelines = (await getPipelines()).pipelines;
    } catch (e) {
      errorMsg = String(e);
    }
  }

  function seedDrafts() {
    const draft: Record<number, string> = {};
    steps.forEach((s, i) => {
      draft[i] = JSON.stringify(s.params ?? {}, null, 2);
    });
    paramDraft = draft;
  }

  function newPipeline() {
    currentId = null;
    name = "New pipeline";
    steps = [];
    paramDraft = {};
    runResult = null;
    status = null;
  }

  function usePreset(ex: PipelineExample) {
    currentId = null;
    name = ex.title;
    datasetId = ex.dataset ?? "";
    steps = ex.steps.map((s) => ({ ...s }));
    runResult = null;
    seedDrafts();
    examplesOpen = false;
    status = "Loaded preset — review the steps, then Run or Save.";
  }

  function openPipeline(p: Pipeline) {
    currentId = p.id;
    name = p.name;
    datasetId = p.dataset_id ?? "";
    steps = p.steps.map((s) => ({ ...s }));
    runResult = null;
    status = null;
    seedDrafts();
  }

  function addScriptStep() {
    steps = [...steps, { kind: "script", language: "python", source: "table(data.head())", title: "Script" }];
  }

  function addTestStep(testId: string) {
    if (!testId) return;
    const t = testById.get(testId);
    const kind = t?.kind === "prep" ? "prep" : "analysis";
    steps = [...steps, { kind, test_id: testId, params: paramsTemplate(t), title: t?.name ?? testId }];
    seedDrafts();
  }

  /** Build a params skeleton from a test's spec so users just fill in variables. */
  function paramsTemplate(t: TestInfo | undefined): Record<string, unknown> {
    const spec = t?.spec as { roles?: SpecField[]; levels?: SpecField[] } | undefined;
    if (!spec) return {};
    const out: Record<string, unknown> = {};
    for (const role of spec.roles ?? []) {
      if (role.required === false) continue; // optional roles are added by hand
      out[role.name] =
        role.kind === "variables" || role.kind === "variables_multi" ? [] : "";
    }
    for (const level of spec.levels ?? []) out[level.name] = "";
    return out;
  }

  function roleHint(testId: string | undefined): string {
    const t = testById.get(testId ?? "");
    const roles = (t?.spec as { roles?: SpecField[] } | undefined)?.roles ?? [];
    return roles
      .map((r) => {
        const multi = r.kind === "variables" || r.kind === "variables_multi";
        return `${r.name} (${r.label}${multi ? ", list" : ""})`;
      })
      .join("  ·  ");
  }

  async function addFromRun(runId: string) {
    if (!runId) return;
    try {
      const recipe = (await getRunRecipe(runId)) as Record<string, unknown>;
      const kind = (recipe.kind as string) === "script" ? "script" : "analysis";
      steps = [
        ...steps,
        {
          kind,
          title: (recipe.title as string) ?? runId,
          test_id: (recipe.test_id as string) ?? undefined,
          language: (recipe.language as string) ?? undefined,
          source: (recipe.source as string) ?? undefined,
          params: (recipe.params as Record<string, unknown>) ?? {},
          seed: (recipe.seed as number) ?? null,
        },
      ];
      seedDrafts();
    } catch (e) {
      errorMsg = String(e);
    }
  }

  function moveStep(i: number, dir: -1 | 1) {
    const j = i + dir;
    if (j < 0 || j >= steps.length) return;
    const copy = [...steps];
    [copy[i], copy[j]] = [copy[j], copy[i]];
    steps = copy;
    seedDrafts();
  }

  function removeStep(i: number) {
    steps = steps.filter((_, k) => k !== i);
    seedDrafts();
  }

  function onParamsInput(i: number, value: string) {
    paramDraft = { ...paramDraft, [i]: value };
    try {
      const parsed = value.trim() ? JSON.parse(value) : {};
      steps = steps.map((s, k) => (k === i ? { ...s, params: parsed } : s));
    } catch {
      /* keep the draft; invalid JSON is simply not committed */
    }
  }

  async function doSave() {
    errorMsg = null;
    try {
      const saved = await savePipeline({
        id: currentId,
        name,
        dataset_id: datasetId || null,
        steps,
      });
      currentId = saved.id;
      status = "Saved.";
      await loadPipelines();
    } catch (e) {
      errorMsg = String(e);
    }
  }

  async function doDelete() {
    if (!currentId) return;
    try {
      await deletePipeline(currentId);
      newPipeline();
      await loadPipelines();
    } catch (e) {
      errorMsg = String(e);
    }
  }

  async function doRun() {
    running = true;
    runResult = null;
    errorMsg = null;
    try {
      runResult = await runPipelineAdhoc({
        name,
        dataset_id: datasetId || null,
        steps,
      });
    } catch (e) {
      errorMsg = String(e);
    } finally {
      running = false;
    }
  }

  function openDataset(id: string | null) {
    if (!id) return;
    activeDatasetId.set(id);
    currentPage.set("data");
  }
</script>

<h2>Pipelines</h2>
<p class="muted">
  Compose an ordered list of steps (data prep, analyses, scripts) and run them
  over a dataset. Prep steps run on a copy, so the source is never modified.
</p>

{#if errorMsg}
  <div class="sec sec-error">{errorMsg}</div>
{/if}

<div class="pipe-layout">
  <aside class="pipe-list">
    <button onclick={newPipeline}>+ New pipeline</button>
    {#each pipelines as p (p.id)}
      <button class="pipe-item" class:active={currentId === p.id} onclick={() => openPipeline(p)}>
        <span class="pipe-name">{p.name}</span>
        <span class="muted">{p.n_steps} steps · {p.dataset_id ?? "no dataset"}</span>
      </button>
    {/each}
    {#if pipelines.length === 0}
      <p class="muted">No saved pipelines yet.</p>
    {/if}
  </aside>

  <div class="pipe-main">
  <section class="pipe-editor">
    <div class="row">
      <label>Name <input bind:value={name} /></label>
      <label>
        Dataset
        <select bind:value={datasetId}>
          <option value="">— none —</option>
          {#each datasets as d (d.id)}
            <option value={d.id}>{d.label ?? d.id}</option>
          {/each}
        </select>
      </label>
      <div class="spacer"></div>
      <button class="secondary" onclick={() => (examplesOpen = true)}>
        Presets…{pipelineExamples.length ? ` (${pipelineExamples.length})` : ""}
      </button>
      <button class="secondary" onclick={doSave}>Save</button>
      {#if currentId}
        <button class="secondary danger" onclick={doDelete}>Delete</button>
      {/if}
      <button onclick={doRun} disabled={running || !steps.length}>
        {running ? "Running…" : "Run ▶"}
      </button>
    </div>

    {#if columns.length}
      <div class="col-ref">
        <span class="muted">Columns (click to copy a name):</span>
        {#each columns as c (c.name)}
          <button
            class="col-chip"
            title={c.label && c.label !== c.name ? c.label : c.name}
            onclick={() => navigator.clipboard?.writeText(c.name)}
          >{c.name}{c.label && c.label !== c.name ? ` · ${c.label}` : ""}</button>
        {/each}
      </div>
    {/if}

    {#if status}<div class="sec sec-green">{status}</div>{/if}

    <div class="steps">
      {#each steps as step, i (i)}
        <div class="step">
          <div class="step-head">
            <span class="kind {step.kind}">{step.kind}</span>
            <input class="step-title" bind:value={step.title} placeholder="Step title" />
            <span class="muted">
              {step.kind === "script"
                ? step.language
                : testById.get(step.test_id ?? "")?.name ?? step.test_id}
            </span>
            <div class="spacer"></div>
            <button class="ghost small" onclick={() => moveStep(i, -1)} disabled={i === 0}>↑</button>
            <button class="ghost small" onclick={() => moveStep(i, 1)} disabled={i === steps.length - 1}>↓</button>
            <button class="ghost small danger" onclick={() => removeStep(i)}>✕</button>
          </div>
          {#if step.kind === "script"}
            <label class="lbl">Language
              <select bind:value={step.language}>
                <option value="python">Python</option>
                <option value="r">R</option>
              </select>
            </label>
            <textarea class="code" rows="5" spellcheck="false" bind:value={step.source}></textarea>
          {:else}
            <label class="lbl">Params (JSON)</label>
            <textarea
              class="code"
              rows="3"
              spellcheck="false"
              value={paramDraft[i] ?? JSON.stringify(step.params ?? {}, null, 2)}
              oninput={(e) => onParamsInput(i, e.currentTarget.value)}
            ></textarea>
            {#if roleHint(step.test_id)}
              <div class="fields-hint">Fields: {roleHint(step.test_id)}</div>
            {/if}
          {/if}
        </div>
      {/each}
      {#if steps.length === 0}
        <p class="muted">No steps yet — add one below.</p>
      {/if}
    </div>

    <div class="add-row">
      <button class="secondary" onclick={addScriptStep}>+ Script step</button>
      <select class="add-test" onchange={(e) => { addTestStep(e.currentTarget.value); e.currentTarget.value = ""; }}>
        <option value="">+ Test step…</option>
        {#each testGroups as g (g.category)}
          <optgroup label={g.category}>
            {#each g.tests as t (t.id)}
              <option value={t.id}>{t.name}{t.kind === "prep" ? " (prep)" : ""}</option>
            {/each}
          </optgroup>
        {/each}
      </select>
      <select class="add-run" onchange={(e) => { addFromRun(e.currentTarget.value); e.currentTarget.value = ""; }}>
        <option value="">+ From recent run…</option>
        {#each recentRuns as r (r.id)}
          <option value={r.id}>{r.title || r.ref} · {r.kind}</option>
        {/each}
      </select>
    </div>
  </section>
  {#if runResult}
    <div class="panel">
      <div class="panel-head">
        <strong>Pipeline result</strong>
        <span class="muted">
          {runResult.summary.ok} ok · {runResult.summary.failed} failed ·
          {runResult.summary.ran} of {runResult.summary.total}
        </span>
        {#if runResult.output_dataset_id}
          <button class="ghost small" onclick={() => openDataset(runResult!.output_dataset_id)}>
            Open output dataset ({runResult.output_dataset_id})
          </button>
        {/if}
        <button class="ghost small" onclick={() => (runResult = null)}>Close</button>
      </div>
      {#each runResult.results as env, i (i)}
        <details class="pipe-result" open={runResult.results.length <= 3}>
          <summary>
            <span class="status {env.ok ? 'done' : 'error'}">{env.ok ? "ok" : "failed"}</span>
            {env.recipe?.title || env.title || `Step ${i + 1}`}
          </summary>
          {#if !env.ok && env.error}<div class="sec sec-error">{env.error}</div>{/if}
          <BlockRenderer blocks={env.blocks} cacheKey={`pipe-${i}`} />
          {#if env.steps?.length}<StepByStepPanel steps={env.steps ?? null} />{/if}
          {#if env.stdout}<pre class="code">{env.stdout}</pre>{/if}
        </details>
      {/each}
    </div>
  {/if}
  </div>
</div>

{#if examplesOpen}
  <PipelineExamplesModal
    examples={pipelineExamples}
    onuse={usePreset}
    onclose={() => (examplesOpen = false)}
  />
{/if}

<style>
  /* Legibility: the global form rules don't cover <textarea> (it defaults to
     black text) and native <select> popups need color-scheme: dark so options
     aren't rendered white-on-white. */
  .pipe-layout,
  .panel {
    color-scheme: dark;
  }
  .pipe-editor select,
  .pipe-editor input,
  .pipe-editor textarea,
  .add-row select {
    color: var(--text);
    color-scheme: dark;
  }
  textarea.code {
    color: var(--text);
    background: rgba(0, 0, 0, 0.3);
    border: 1px solid rgba(255, 255, 255, 0.09);
  }
  .pipe-main {
    display: flex;
    flex-direction: column;
    gap: 16px;
    min-width: 0;
  }
  .pipe-layout {
    display: grid;
    grid-template-columns: 260px 1fr;
    gap: 16px;
    align-items: start;
  }
  @media (max-width: 1000px) {
    .pipe-layout { grid-template-columns: 1fr; }
  }
  .pipe-list {
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .pipe-item {
    text-align: left;
    display: flex;
    flex-direction: column;
    gap: 2px;
    background: rgba(38, 39, 48, 0.5);
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: var(--radius);
    padding: 8px 12px;
  }
  .pipe-item:hover { border-color: var(--accent); }
  .pipe-item.active { border-color: var(--accent); background: var(--accent-soft, rgba(77,163,255,.14)); }
  .pipe-name { font-weight: 600; font-size: 13px; }
  .pipe-editor {
    background: rgba(38, 39, 48, 0.3);
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: var(--radius);
    padding: 14px;
  }
  .row { display: flex; gap: 10px; align-items: end; flex-wrap: wrap; margin-bottom: 10px; }
  .row label { display: flex; flex-direction: column; gap: 3px; font-size: 12px; color: var(--muted); }
  .spacer { flex: 1; }
  .steps { display: flex; flex-direction: column; gap: 10px; margin: 10px 0; }
  .step {
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 10px;
    padding: 8px 10px;
    background: rgba(0, 0, 0, 0.14);
  }
  .step-head { display: flex; align-items: center; gap: 8px; margin-bottom: 6px; }
  .step-title { flex: 0 1 240px; }
  .kind {
    font-size: 11px; text-transform: uppercase; letter-spacing: .04em;
    border-radius: 12px; padding: 2px 8px;
    background: rgba(76,120,168,.22); color: #9dc0ec;
  }
  .kind.script { background: rgba(56,189,248,.2); color: #9ad9ff; }
  .kind.prep { background: rgba(234,179,8,.18); color: #f4d47a; }
  .lbl { font-size: 12px; color: var(--muted); }
  .fields-hint {
    font-size: 11px;
    color: var(--muted);
    margin-top: 3px;
  }
  .col-ref {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px;
    margin: 0 0 8px;
  }
  .col-chip {
    background: rgba(255, 255, 255, 0.05);
    border: 1px solid rgba(255, 255, 255, 0.12);
    color: var(--text);
    border-radius: 12px;
    padding: 2px 10px;
    font-size: 11.5px;
    cursor: pointer;
    font-family: var(--font-mono, monospace);
  }
  .col-chip:hover {
    border-color: var(--accent, #4da3ff);
  }
  .code {
    width: 100%;
    font-family: var(--font-mono, monospace);
    font-size: 12.5px;
    white-space: pre;
    background: rgba(0, 0, 0, 0.25);
    border-radius: 8px;
    padding: 8px;
  }
  .add-row { display: flex; gap: 10px; flex-wrap: wrap; margin-top: 6px; }
  .add-test, .add-run { max-width: 260px; }
  .panel {
    margin-top: 18px;
    background: rgba(38, 39, 48, 0.35);
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: var(--radius);
    padding: 12px;
  }
  .panel-head { display: flex; align-items: center; gap: 12px; margin-bottom: 8px; flex-wrap: wrap; }
  .pipe-result { border-top: 1px solid rgba(255, 255, 255, 0.06); padding: 8px 0; }
  .pipe-result summary { cursor: pointer; display: flex; align-items: center; gap: 10px; font-weight: 600; font-size: 13px; }
  .status { font-size: 12px; }
  .status.done { color: #6dd58a; }
  .status.error { color: #ff8a8a; }
  .small { padding: 4px 10px; font-size: 12px; }
</style>
