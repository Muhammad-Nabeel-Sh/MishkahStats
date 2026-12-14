<script lang="ts">
  // The report's sources: curated R tables, any analysis, and the Output log.
  import { onMount } from "svelte";
  import { activeDatasetId, runs } from "../../stores";
  import type { DatasetMeta, TestInfo } from "../../types";
  import { analyze, getMeta, getTests } from "../../api";
  import { addTablesFromResult } from "../../report/store";
  import InlineText from "../InlineText.svelte";

  let { onConfigure, onStatus }: {
    /** Open an analysis' dialog (its tables go to the report). */
    onConfigure: (t: TestInfo) => void;
    onStatus: (kind: "ok" | "err", text: string) => void;
  } = $props();

  let busy = $state(false);

  type SourceTab = "curated" | "analysis" | "output";
  type CuratedMode =
    | "summary_table"
    | "cross_table"
    | "continuous_table"
    | "univariate_regression"
    | "regression_table"
    | "survival_table";

  const CURATED_LABELS: Record<CuratedMode, string> = {
    summary_table: "Table 1 — Baseline characteristics",
    cross_table: "Cross-tabulation",
    continuous_table: "Continuous outcome by group",
    univariate_regression: "Univariate regression (screening)",
    regression_table: "Regression table",
    survival_table: "Survival summary (median by group)",
  };

  let sourceTab = $state<SourceTab>("curated");
  let meta = $state<DatasetMeta | null>(null);
  let loadError = $state("");

  // Curated table controls
  let curatedMode = $state<CuratedMode>("summary_table");
  let selectedVars = $state<string[]>([]);
  let groupVar = $state("");
  let rowVar = $state("");
  let colVar = $state("");
  let byVar = $state("");
  let percent = $state("column");
  let modelType = $state("logistic");
  let outcomeVar = $state("");
  let timeVar = $state("");
  let statusVar = $state("");
  // summary_table options
  let optAddP = $state(true);
  let optOverall = $state(false);
  let optN = $state(false);
  let optCi = $state(false);
  let optDifference = $state(false);
  let optQ = $state(false);
  let testKind = $state("auto");
  let missingKind = $state("ifany");

  // Analysis picker
  let tests = $state<TestInfo[]>([]);
  let testQuery = $state("");

  const variables = $derived(meta?.variables ?? []);
  const groupedTests = $derived.by(() => {
    const q = testQuery.trim().toLowerCase();
    const filtered = tests.filter(
      (t) => !q || t.name.toLowerCase().includes(q) || t.id.toLowerCase().includes(q),
    );
    const byGroup: Record<string, TestInfo[]> = {};
    for (const t of filtered) (byGroup[t.group] ??= []).push(t);
    return Object.entries(byGroup).sort((a, b) => a[0].localeCompare(b[0]));
  });

  async function loadMeta(id: string | null) {
    meta = null;
    loadError = "";
    selectedVars = [];
    if (!id) return;
    try {
      meta = await getMeta(id);
    } catch (e) {
      loadError = String(e);
    }
  }

  $effect(() => {
    void loadMeta($activeDatasetId);
  });

  function toggleVar(name: string) {
    selectedVars = selectedVars.includes(name)
      ? selectedVars.filter((n) => n !== name)
      : [...selectedVars, name];
  }

  function curatedParams(): Record<string, unknown> | null {
    if (curatedMode === "summary_table") {
      if (!selectedVars.length) {
        onStatus("err", "Select at least one variable.");
        return null;
      }
      const p: Record<string, unknown> = {
        variables: selectedVars,
        add_p: optAddP,
        add_overall: optOverall,
        add_n: optN,
        add_ci: optCi,
        add_difference: optDifference,
        add_q: optQ,
        test: testKind,
        missing: missingKind,
      };
      if (groupVar) p.strata = groupVar;
      return p;
    }
    if (curatedMode === "cross_table") {
      if (!rowVar || !colVar) {
        onStatus("err", "Select a row and a column variable.");
        return null;
      }
      return { row: rowVar, column: colVar, percent, add_p: optAddP };
    }
    if (curatedMode === "continuous_table") {
      if (!outcomeVar || !byVar) {
        onStatus("err", "Select a continuous outcome and a grouping variable.");
        return null;
      }
      return { outcome: outcomeVar, by: byVar, add_p: optAddP };
    }
    if (curatedMode === "survival_table") {
      if (!timeVar || !statusVar) {
        onStatus("err", "Survival tables need a time and an event-status variable.");
        return null;
      }
      const p: Record<string, unknown> = { time: timeVar, status: statusVar };
      if (groupVar) p.group = groupVar;
      return p;
    }
    // regression / univariate
    if (!selectedVars.length) {
      onStatus("err", "Select at least one predictor.");
      return null;
    }
    if (modelType === "cox") {
      if (!timeVar || !statusVar) {
        onStatus("err", "Cox models need a time and an event-status variable.");
        return null;
      }
      return { model_type: modelType, predictors: selectedVars, time: timeVar, status: statusVar };
    }
    if (!outcomeVar) {
      onStatus("err", "Select an outcome variable.");
      return null;
    }
    return { model_type: modelType, predictors: selectedVars, outcome: outcomeVar };
  }

  async function generateCurated() {
    if (!meta) {
      onStatus("err", "Load a dataset on the Data page first.");
      return;
    }
    const params = curatedParams();
    if (!params) return;
    busy = true;
    try {
      const result = await analyze({
        test_id: `r_${curatedMode}`,
        dataset_id: meta.id,
        params,
      });
      const n = addTablesFromResult(result, {
        kind: "curated",
        label: CURATED_LABELS[curatedMode],
        testId: `r_${curatedMode}`,
        datasetId: meta.id,
        params,
      });
      onStatus(n ? "ok" : "err", n ? `Added ${n} table${n === 1 ? "" : "s"} to the report.` : "No tables produced.");
    } catch (e) {
      onStatus("err", String(e));
    } finally {
      busy = false;
    }
  }

  function addRunTables(run: (typeof $runs)[number]) {
    const n = addTablesFromResult(run.result, {
      kind: "output",
      label: run.title,
      outputEntryId: run.id,
      testId: run.testId,
      datasetId: run.datasetId || null,
      params: run.params,
    });
    onStatus(n ? "ok" : "err", n ? `Added ${n} table${n === 1 ? "" : "s"} from "${run.title}".` : "No tables in that run.");
  }

  onMount(async () => {
    try {
      tests = await getTests();
    } catch (e) {
      onStatus("err", String(e));
    }
  });
</script>

<aside class="sources panel">
  <div class="tabs">
    <button class:active={sourceTab === "curated"} onclick={() => (sourceTab = "curated")}>Curated</button>
    <button class:active={sourceTab === "analysis"} onclick={() => (sourceTab = "analysis")}>From analysis</button>
    <button class:active={sourceTab === "output"} onclick={() => (sourceTab = "output")}>From output</button>
  </div>

  {#if sourceTab === "curated"}
    {#if loadError}<div class="banner">{loadError}</div>{/if}
    {#if meta}
      <label class="field">
        <span>Table type</span>
        <select bind:value={curatedMode}>
          {#each Object.entries(CURATED_LABELS) as [value, label] (value)}<option {value}>{label}</option>{/each}
        </select>
      </label>

      {#if curatedMode === "summary_table"}
        <label class="field">
          <span>Group / strata (optional)</span>
          <select bind:value={groupVar}>
            <option value="">None (overall)</option>
            {#each variables as v (v.name)}<option value={v.name}>{v.label || v.name}</option>{/each}
          </select>
        </label>
        <div class="field">
          <span>Variables</span>
          <div class="var-list">
            {#each variables as v (v.name)}
              <label class="var"><input type="checkbox" checked={selectedVars.includes(v.name)} onchange={() => toggleVar(v.name)} /><span>{v.label || v.name}</span></label>
            {/each}
          </div>
        </div>
        <div class="opts">
          <label class="opt"><input type="checkbox" bind:checked={optAddP} /><span>p-value</span></label>
          <label class="opt"><input type="checkbox" bind:checked={optOverall} /><span>Overall</span></label>
          <label class="opt"><input type="checkbox" bind:checked={optN} /><span>N</span></label>
          <label class="opt"><input type="checkbox" bind:checked={optCi} /><span>95% CI</span></label>
          <label class="opt"><input type="checkbox" bind:checked={optDifference} /><span>Difference</span></label>
          <label class="opt"><input type="checkbox" bind:checked={optQ} /><span>FDR p</span></label>
        </div>
        <div class="two">
          <label class="field"><span>Group test</span>
            <select bind:value={testKind}>
              <option value="auto">Automatic</option>
              <option value="parametric">Parametric</option>
              <option value="nonparametric">Non-parametric</option>
            </select>
          </label>
          <label class="field"><span>Missing</span>
            <select bind:value={missingKind}>
              <option value="ifany">If any</option>
              <option value="always">Always</option>
              <option value="no">None</option>
            </select>
          </label>
        </div>
      {:else if curatedMode === "cross_table"}
        <div class="two">
          <label class="field"><span>Row variable</span>
            <select bind:value={rowVar}><option value="">—</option>
              {#each variables as v (v.name)}<option value={v.name}>{v.label || v.name}</option>{/each}
            </select>
          </label>
          <label class="field"><span>Column variable</span>
            <select bind:value={colVar}><option value="">—</option>
              {#each variables as v (v.name)}<option value={v.name}>{v.label || v.name}</option>{/each}
            </select>
          </label>
        </div>
        <label class="field"><span>Percentages</span>
          <select bind:value={percent}>
            <option value="column">Column %</option>
            <option value="row">Row %</option>
            <option value="cell">Cell %</option>
          </select>
        </label>
        <label class="opt"><input type="checkbox" bind:checked={optAddP} /><span>p-value</span></label>
      {:else if curatedMode === "continuous_table"}
        <div class="two">
          <label class="field"><span>Outcome</span>
            <select bind:value={outcomeVar}><option value="">—</option>
              {#each variables as v (v.name)}<option value={v.name}>{v.label || v.name}</option>{/each}
            </select>
          </label>
          <label class="field"><span>Group by</span>
            <select bind:value={byVar}><option value="">—</option>
              {#each variables as v (v.name)}<option value={v.name}>{v.label || v.name}</option>{/each}
            </select>
          </label>
        </div>
        <label class="opt"><input type="checkbox" bind:checked={optAddP} /><span>p-value</span></label>
      {:else if curatedMode === "survival_table"}
        <div class="two">
          <label class="field"><span>Time</span>
            <select bind:value={timeVar}><option value="">—</option>
              {#each variables as v (v.name)}<option value={v.name}>{v.label || v.name}</option>{/each}
            </select>
          </label>
          <label class="field"><span>Event status</span>
            <select bind:value={statusVar}><option value="">—</option>
              {#each variables as v (v.name)}<option value={v.name}>{v.label || v.name}</option>{/each}
            </select>
          </label>
        </div>
        <label class="field"><span>Group (optional)</span>
          <select bind:value={groupVar}><option value="">None</option>
            {#each variables as v (v.name)}<option value={v.name}>{v.label || v.name}</option>{/each}
          </select>
        </label>
      {:else}
        <label class="field">
          <span>Model type</span>
          <select bind:value={modelType}>
            <option value="linear">Linear</option>
            <option value="logistic">Logistic</option>
            <option value="cox">Cox proportional hazards</option>
          </select>
        </label>
        {#if modelType === "cox"}
          <div class="two">
            <label class="field"><span>Time</span>
              <select bind:value={timeVar}><option value="">—</option>
                {#each variables as v (v.name)}<option value={v.name}>{v.label || v.name}</option>{/each}
              </select>
            </label>
            <label class="field"><span>Event status</span>
              <select bind:value={statusVar}><option value="">—</option>
                {#each variables as v (v.name)}<option value={v.name}>{v.label || v.name}</option>{/each}
              </select>
            </label>
          </div>
        {:else}
          <label class="field"><span>Outcome</span>
            <select bind:value={outcomeVar}><option value="">—</option>
              {#each variables as v (v.name)}<option value={v.name}>{v.label || v.name}</option>{/each}
            </select>
          </label>
        {/if}
        <div class="field">
          <span>Predictors</span>
          <div class="var-list">
            {#each variables as v (v.name)}
              <label class="var"><input type="checkbox" checked={selectedVars.includes(v.name)} onchange={() => toggleVar(v.name)} /><span>{v.label || v.name}</span></label>
            {/each}
          </div>
        </div>
      {/if}

      <button class="primary" onclick={generateCurated} disabled={busy}>{busy ? "Building…" : "Generate & add"}</button>
    {:else}
      <p class="muted">No dataset loaded.</p>
    {/if}
  {:else if sourceTab === "analysis"}
    <input type="search" class="search" placeholder="Search analyses…" bind:value={testQuery} />
    <div class="test-list">
      {#each groupedTests as [group, items] (group)}
        <div class="test-group">
          <div class="test-group-head">{group}</div>
          {#each items as t (t.id)}
            <button class="test-item" onclick={() => onConfigure(t)}>{t.name}</button>
          {/each}
        </div>
      {/each}
    </div>
  {:else}
    {#if $runs.length === 0}
      <p class="muted">No analyses in the Output log yet.</p>
    {:else}
      <div class="test-list">
        {#each $runs as run (run.id)}
          <div class="run-row">
            <div class="run-meta">
              <strong><InlineText text={run.title} /></strong>
              <span class="muted">{run.datasetId}</span>
            </div>
            <button class="ghost small" onclick={() => addRunTables(run)}>Add tables</button>
          </div>
        {/each}
      </div>
    {/if}
  {/if}
</aside>

<style>
  .small { font-size: 12px; padding: 5px 10px; }
  .panel {
    background: rgba(38, 39, 48, 0.45);
    border: 1px solid var(--border-soft);
    border-radius: var(--radius);
    padding: 12px; position: sticky; top: 0;
    display: flex; flex-direction: column; gap: 10px;
  }
  .tabs { display: flex; gap: 4px; }
  .tabs button {
    flex: 1; font-size: 12px; padding: 6px 8px; border-radius: 8px;
    background: rgba(255,255,255,0.05); border: 1px solid var(--border-soft); color: var(--muted);
  }
  .tabs button.active { color: var(--text); border-color: var(--accent); background: rgba(76,120,168,0.15); }
  .field { display: flex; flex-direction: column; gap: 4px; font-size: 12px; }
  .field > span { color: var(--muted); }
  .field select {
    background: rgba(20,21,28,0.7); border: 1px solid var(--border-soft);
    border-radius: 8px; padding: 7px 9px; color: var(--text); font-size: 13px;
  }
  .search { width: 100%; font-size: 13px; }
  .two { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
  .var-list {
    max-height: 220px; overflow-y: auto; border: 1px solid var(--border-soft);
    border-radius: 8px; padding: 6px; background: rgba(20,21,28,0.5);
    display: flex; flex-direction: column; gap: 2px;
  }
  .var { display: flex; align-items: center; gap: 8px; font-size: 12.5px; padding: 2px 4px; }
  .opts { display: grid; grid-template-columns: 1fr 1fr; gap: 4px 8px; }
  .opt { display: flex; align-items: center; gap: 6px; font-size: 12.5px; }
  .test-list { max-height: 460px; overflow-y: auto; display: flex; flex-direction: column; gap: 8px; }
  .test-group-head { font-size: 11px; text-transform: uppercase; letter-spacing: 0.05em; color: var(--muted); margin: 6px 0 2px; }
  .test-item {
    text-align: left; font-size: 12.5px; padding: 5px 8px; border-radius: 6px;
    background: rgba(255,255,255,0.04); border: 1px solid var(--border-soft); color: var(--text);
  }
  .test-item:hover { background: rgba(255,255,255,0.1); }
  .run-row { display: flex; align-items: center; justify-content: space-between; gap: 8px; padding: 6px 8px; border: 1px solid var(--border-soft); border-radius: 8px; }
  .run-meta { display: flex; flex-direction: column; gap: 2px; font-size: 12.5px; min-width: 0; }
  .banner { padding: 8px 10px; border-radius: 8px; font-size: 12.5px; background: rgba(228,87,86,0.1); border: 1px solid rgba(228,87,86,0.4); }
</style>
