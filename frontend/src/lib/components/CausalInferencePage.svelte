<script lang="ts">
  import { activeDatasetId } from "../stores";
  import type { DatasetMeta, Result, Block, FigureBlock as FigureBlockType, TableBlock } from "../types";
  import { analyze, getMeta } from "../api";
  import { loadExampleDataset } from "../examples";
  import FigureBlock from "./FigureBlock.svelte";
  import InlineText from "./InlineText.svelte";
  import RichText from "./RichText.svelte";

  type Kind = "ps_match" | "ps_weight" | "aipw" | "mediation" | "did" | "dag";

  let meta = $state<DatasetMeta | null>(null);
  let loadError = $state("");
  let kind = $state<Kind>("ps_match");

  let treatVar = $state("");
  let outcomeVar = $state("");
  let mediatorVar = $state("");
  let groupVar = $state("");
  let timeVar = $state("");
  let covariates = $state<string[]>([]);

  let matchMethod = $state("nearest");
  let ratio = $state(1);
  let caliper = $state("");
  let estimand = $state("ATT");
  let weightMethod = $state("glm");
  let stabilize = $state(false);
  let outcomeType = $state("continuous");
  let trim = $state(0.01);
  let boot = $state(500);
  let dagText = $state("dag { X -> Y; Z -> X; Z -> Y }");
  let exposure = $state("X");
  let outcomeNode = $state("Y");

  let result = $state<Result | null>(null);
  let busy = $state(false);
  let error = $state("");

  const variables = $derived(meta?.variables ?? []);

  async function loadMeta(id: string | null) {
    meta = null;
    loadError = "";
    result = null;
    treatVar = ""; outcomeVar = ""; mediatorVar = ""; groupVar = ""; timeVar = ""; covariates = [];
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

  function toggle(name: string) {
    covariates = covariates.includes(name) ? covariates.filter((n) => n !== name) : [...covariates, name];
  }

  function buildParams(): Record<string, unknown> | null {
    if (kind === "dag") {
      if (!dagText.trim()) { error = "Provide a DAG in dagitty syntax."; return null; }
      return { dag: dagText.trim(), exposure, outcome: outcomeNode };
    }
    if (kind === "did") {
      if (!outcomeVar || !groupVar || !timeVar) { error = "Select outcome, group and time variables."; return null; }
      const p: Record<string, unknown> = { outcome: outcomeVar, group: groupVar, time: timeVar };
      if (covariates.length) p.covariates = covariates;
      return p;
    }
    if (!treatVar || !outcomeVar) { error = "Select a treatment and an outcome variable."; return null; }
    const p: Record<string, unknown> = { treatment: treatVar, outcome: outcomeVar };
    if (covariates.length) p.covariates = covariates;
    if (kind === "ps_match") { p.method = matchMethod; p.ratio = ratio; p.estimand = estimand; if (caliper) p.caliper = caliper; }
    if (kind === "ps_weight") { p.method = weightMethod; p.estimand = estimand; p.stabilize = stabilize; }
    if (kind === "aipw") { p.outcome_type = outcomeType; p.trim = trim; }
    if (kind === "mediation") {
      if (!mediatorVar) { error = "Select a mediator variable."; return null; }
      p.mediator = mediatorVar; p.boot = boot;
    }
    return p;
  }

  async function run() {
    error = "";
    if (!meta) { error = "Load a dataset on the Data page first."; return; }
    const params = buildParams();
    if (!params) return;
    busy = true;
    try {
      result = await analyze({ test_id: `r_${kind}`, dataset_id: meta.id, params });
    } catch (e) {
      error = String(e);
      result = null;
    } finally {
      busy = false;
    }
  }

  function isTable(b: Block): b is TableBlock { return b.type === "table"; }
  function isFigure(b: Block): b is FigureBlockType { return b.type === "figure"; }
  function isCallout(b: Block): boolean { return ["text", "info", "success", "warning", "error"].includes(b.type); }
  function calloutClass(t: string): string {
    return t === "success" ? "ok" : t === "warning" ? "warn" : t === "error" ? "err" : "info";
  }
  function cell(v: unknown): string {
    if (v == null) return "—";
    if (typeof v === "number") return Number.isInteger(v) ? String(v) : v.toFixed(3);
    return String(v);
  }
</script>

<div class="causal">
  <header class="head">
    <div>
      <h2>Causal Inference</h2>
      <p class="muted">
        Propensity-score methods, doubly-robust estimation, mediation, DiD and DAGs — powered by R
        (<code>MatchIt</code>, <code>WeightIt</code>, <code>cobalt</code>, <code>mediation</code>, <code>dagitty</code>).
      </p>
    </div>
    <button class="ghost small" onclick={() => loadExampleDataset(`r_${kind}`)}>Load example</button>
  </header>

  {#if !$activeDatasetId}
    <div class="banner info">Select a dataset on the <strong>Data</strong> page to begin.</div>
  {:else if loadError}
    <div class="banner err">{loadError}</div>
  {/if}

  <div class="layout">
    <aside class="panel">
      <label class="field"><span>Analysis</span>
        <select bind:value={kind}>
          <option value="ps_match">Propensity-score matching</option>
          <option value="ps_weight">Propensity-score weighting</option>
          <option value="aipw">Doubly-robust AIPW</option>
          <option value="mediation">Causal mediation</option>
          <option value="did">Difference-in-differences</option>
          <option value="dag">Causal DAG (adjustment sets)</option>
        </select>
      </label>

      {#if kind === "dag"}
        <label class="field"><span>DAG (dagitty syntax)</span>
          <textarea rows="5" bind:value={dagText}></textarea>
        </label>
        <div class="two">
          <label class="field"><span>Exposure node</span><input type="text" bind:value={exposure} /></label>
          <label class="field"><span>Outcome node</span><input type="text" bind:value={outcomeNode} /></label>
        </div>
      {:else}
        {#if kind === "did"}
          <label class="field"><span>Outcome</span>
            <select bind:value={outcomeVar}><option value="">—</option>
              {#each variables as v (v.name)}<option value={v.name}>{v.label || v.name}</option>{/each}
            </select>
          </label>
          <div class="two">
            <label class="field"><span>Group (0/1)</span>
              <select bind:value={groupVar}><option value="">—</option>
                {#each variables as v (v.name)}<option value={v.name}>{v.label || v.name}</option>{/each}
              </select>
            </label>
            <label class="field"><span>Time (pre/post)</span>
              <select bind:value={timeVar}><option value="">—</option>
                {#each variables as v (v.name)}<option value={v.name}>{v.label || v.name}</option>{/each}
              </select>
            </label>
          </div>
        {:else}
          <label class="field"><span>Treatment / exposure</span>
            <select bind:value={treatVar}><option value="">—</option>
              {#each variables as v (v.name)}<option value={v.name}>{v.label || v.name}</option>{/each}
            </select>
          </label>
          {#if kind === "mediation"}
            <label class="field"><span>Mediator</span>
              <select bind:value={mediatorVar}><option value="">—</option>
                {#each variables as v (v.name)}<option value={v.name}>{v.label || v.name}</option>{/each}
              </select>
            </label>
          {/if}
          <label class="field"><span>Outcome</span>
            <select bind:value={outcomeVar}><option value="">—</option>
              {#each variables as v (v.name)}<option value={v.name}>{v.label || v.name}</option>{/each}
            </select>
          </label>
        {/if}

        <div class="field"><span>{kind === "did" ? "Covariates (optional)" : "Covariates"}</span>
          <div class="var-list">
            {#each variables as v (v.name)}
              <label class="var"><input type="checkbox" checked={covariates.includes(v.name)} onchange={() => toggle(v.name)} /><span>{v.label || v.name}</span></label>
            {/each}
          </div>
        </div>

        {#if kind === "ps_match"}
          <label class="field"><span>Matching method</span>
            <select bind:value={matchMethod}>
              <option value="nearest">Nearest neighbour</option>
              <option value="optimal">Optimal</option>
              <option value="full">Full matching</option>
              <option value="genetic">Genetic</option>
            </select>
          </label>
          <div class="two">
            <label class="field"><span>Ratio</span><input type="number" min="1" max="10" bind:value={ratio} /></label>
            <label class="field"><span>Estimand</span>
              <select bind:value={estimand}>
                <option value="ATT">ATT</option><option value="ATE">ATE</option><option value="ATC">ATC</option>
              </select>
            </label>
          </div>
          <label class="field"><span>Caliper (optional)</span><input type="text" bind:value={caliper} placeholder="0.2" /></label>
        {:else if kind === "ps_weight"}
          <label class="field"><span>Estimand</span>
            <select bind:value={estimand}>
              <option value="ATE">ATE</option><option value="ATT">ATT</option><option value="ATO">ATO (overlap)</option>
            </select>
          </label>
          <label class="field"><span>Weights</span>
            <select bind:value={weightMethod}>
              <option value="glm">GLM</option><option value="glm2">GLM (quadratic)</option><option value="gbm">GBM</option>
            </select>
          </label>
          <label class="check"><input type="checkbox" bind:checked={stabilize} /><span>Stabilize weights</span></label>
        {:else if kind === "aipw"}
          <label class="field"><span>Outcome type</span>
            <select bind:value={outcomeType}>
              <option value="continuous">Continuous</option><option value="binary">Binary</option>
            </select>
          </label>
          <label class="field"><span>Propensity trim</span><input type="number" min="0" max="0.25" step="0.01" bind:value={trim} /></label>
        {:else if kind === "mediation"}
          <label class="field"><span>Bootstrap replications</span><input type="number" min="0" max="5000" step="100" bind:value={boot} /></label>
        {/if}
      {/if}

      <button class="primary" onclick={run} disabled={busy || !meta}>{busy ? "Running…" : "Run"}</button>
    </aside>

    <section class="output">
      {#if error}<div class="banner err">{error}</div>{/if}
      {#if result}
        <div class="result-head"><h3>{result.title}</h3></div>
        {#each result.blocks as b, j (`cb-${j}`)}
          {#if isCallout(b)}
            <div class="callout {calloutClass(b.type)}"><RichText text={b.content} /></div>
          {:else if isTable(b)}
            <div class="card">
              <div class="card-head"><h4><InlineText text={b.title} /></h4></div>
              <div class="table-scroll">
                <table class="block-table">
                  <thead><tr>{#each b.columns as c, ci (ci)}<th><InlineText text={c.name} /></th>{/each}</tr></thead>
                  <tbody>
                    {#each b.data as row}
                      <tr>{#each row as v, ci (ci)}<td><InlineText text={cell(v)} /></td>{/each}</tr>
                    {/each}
                  </tbody>
                </table>
              </div>
              {#if b.footnote}<p class="muted"><InlineText text={b.footnote} /></p>{/if}
            </div>
          {:else if isFigure(b)}
            <FigureBlock block={b} cacheKey={`causal-${j}-${b.title}`} />
          {/if}
        {/each}
        {#if result.citations?.length}
          <details class="citations"><summary>References</summary>
            <ul>{#each result.citations as c (c)}<li><RichText text={c} /></li>{/each}</ul>
          </details>
        {/if}
      {:else}
        <div class="empty"><p class="muted">Configure an analysis on the left and press <strong>Run</strong>.</p></div>
      {/if}
    </section>
  </div>
</div>

<style>
  .causal { display: flex; flex-direction: column; gap: 16px; padding: 4px 2px 40px; }
  .head h2 { margin: 0 0 4px; }
  .layout { display: grid; grid-template-columns: 330px 1fr; gap: 16px; align-items: start; }
  @media (max-width: 980px) { .layout { grid-template-columns: 1fr; } }
  .panel {
    background: rgba(38,39,48,0.45); border: 1px solid var(--border-soft);
    border-radius: var(--radius); padding: 14px; position: sticky; top: 0;
    display: flex; flex-direction: column; gap: 10px; max-height: calc(100vh - 40px); overflow-y: auto;
  }
  .field { display: flex; flex-direction: column; gap: 4px; font-size: 12px; }
  .field > span { color: var(--muted); }
  .field select, .field input, .field textarea {
    background: rgba(20,21,28,0.7); border: 1px solid var(--border-soft);
    border-radius: 8px; padding: 7px 9px; color: var(--text); font-size: 13px;
    font-family: inherit; resize: vertical;
  }
  .field textarea { font-family: "Source Code Pro", monospace; font-size: 12px; }
  .two { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
  .check { display: flex; align-items: center; gap: 8px; font-size: 13px; }
  .var-list {
    max-height: 200px; overflow-y: auto; border: 1px solid var(--border-soft);
    border-radius: 8px; padding: 6px; background: rgba(20,21,28,0.5);
    display: flex; flex-direction: column; gap: 2px;
  }
  .var { display: flex; align-items: center; gap: 8px; font-size: 12.5px; padding: 2px 4px; }
  .output { display: flex; flex-direction: column; gap: 12px; }
  .result-head { border-bottom: 1px solid var(--border-soft); padding-bottom: 8px; }
  .result-head h3 { margin: 0; }
  .card { background: rgba(38,39,48,0.45); border: 1px solid var(--border-soft); border-radius: var(--radius); padding: 12px 14px; }
  .card-head h4 { margin: 0 0 10px; font-size: 14px; }
  .table-scroll { overflow-x: auto; }
  .block-table { width: 100%; border-collapse: collapse; font-size: 13px; }
  .block-table th { text-align: left; color: var(--muted); font-weight: 600; padding: 6px 8px; border-bottom: 1px solid var(--border-soft); }
  .block-table td { padding: 6px 8px; border-bottom: 1px solid rgba(255,255,255,0.05); }
  .empty { padding: 40px 20px; text-align: center; border: 1px dashed var(--border-soft); border-radius: var(--radius); }
  .banner { padding: 10px 14px; border-radius: var(--radius); border: 1px solid var(--border-soft); font-size: 13px; }
  .banner.info { background: rgba(76,120,168,0.1); border-color: rgba(76,120,168,0.35); }
  .banner.err { background: rgba(228,87,86,0.1); border-color: rgba(228,87,86,0.4); }
  .callout { padding: 10px 14px; border-radius: var(--radius); border: 1px solid var(--border-soft); font-size: 13px; }
  .callout.info { background: rgba(76,120,168,0.1); border-color: rgba(76,120,168,0.35); }
  .callout.ok { background: rgba(84,162,75,0.1); border-color: rgba(84,162,75,0.35); }
  .callout.warn { background: rgba(240,192,74,0.08); border-color: rgba(240,192,74,0.35); }
  .callout.err { background: rgba(228,87,86,0.1); border-color: rgba(228,87,86,0.4); }
  .citations { padding: 10px 14px; border: 1px solid var(--border-soft); border-radius: var(--radius); font-size: 12.5px; }
  .citations ul { margin: 8px 0 0; padding-left: 18px; }
</style>
