<script lang="ts">
  import { activeDatasetId } from "../stores";
  import type { DatasetMeta, Result, Block, FigureBlock as FigureBlockType, TableBlock } from "../types";
  import { analyze, getMeta } from "../api";
  import { loadExampleDataset } from "../examples";
  import FigureBlock from "./FigureBlock.svelte";
  import InlineText from "./InlineText.svelte";
  import RichText from "./RichText.svelte";

  type Kind = "efa" | "reliability" | "item_analysis" | "cfa" | "sem" | "growth" | "irt" | "dif";

  let meta = $state<DatasetMeta | null>(null);
  let loadError = $state("");
  let kind = $state<Kind>("efa");
  let items = $state<string[]>([]);
  let model = $state("F1 =~ x1 + x2 + x3\nF2 =~ x4 + x5 + x6");
  let estimator = $state("ML");
  let missing = $state("listwise");
  let nfactors = $state(1);
  let rotation = $state("oblimin");
  let fm = $state("minres");
  let polychoric = $state(false);
  let parallel = $state(false);
  let itemtype = $state("graded");
  let dim = $state(1);
  let difGroup = $state("");
  let difMethod = $state("MH");

  let result = $state<Result | null>(null);
  let busy = $state(false);
  let error = $state("");

  const variables = $derived(meta?.variables ?? []);
  const isSem = $derived(["cfa", "sem", "growth"].includes(kind));

  async function loadMeta(id: string | null) {
    meta = null;
    loadError = "";
    result = null;
    items = [];
    difGroup = "";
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
    items = items.includes(name) ? items.filter((n) => n !== name) : [...items, name];
  }

  function buildParams(): Record<string, unknown> | null {
    if (!items.length) { error = "Select at least one item / indicator variable."; return null; }
    const p: Record<string, unknown> = { variables: items };
    if (isSem) {
      if (!model.trim()) { error = "Provide lavaan model syntax."; return null; }
      p.model = model.trim();
      p.estimator = estimator;
      p.missing = missing;
    } else if (kind === "efa") {
      p.nfactors = nfactors; p.rotation = rotation; p.fm = fm;
      p.polychoric = polychoric; p.parallel = parallel;
    } else if (kind === "reliability") {
      p.nfactors = nfactors;
    } else if (kind === "irt") {
      p.itemtype = itemtype; p.dim = dim;
    } else if (kind === "dif") {
      if (!difGroup) { error = "Select a group variable."; return null; }
      p.group = difGroup;
      p.method = difMethod;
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

<div class="psy">
  <header class="head">
    <div>
      <h2>Psychometrics &amp; SEM</h2>
      <p class="muted">
        Factor analysis, reliability, structural equation models, IRT, and DIF — powered by R
        (<code>psych</code>, <code>lavaan</code>, <code>mirt</code>, <code>difR</code>).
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
          <option value="efa">Exploratory factor analysis</option>
          <option value="reliability">Reliability (ω / α)</option>
          <option value="item_analysis">Item analysis</option>
          <option value="cfa">Confirmatory factor analysis</option>
          <option value="sem">Structural equation model</option>
          <option value="growth">Latent growth curve</option>
          <option value="irt">Item response theory</option>
          <option value="dif">Differential item functioning</option>
        </select>
      </label>

      <div class="field"><span>{isSem ? "Observed variables" : "Items / indicators"}</span>
        <div class="var-list">
          {#each variables as v (v.name)}
            <label class="var"><input type="checkbox" checked={items.includes(v.name)} onchange={() => toggle(v.name)} /><span>{v.label || v.name}</span></label>
          {/each}
        </div>
      </div>

      {#if isSem}
        <label class="field"><span>lavaan model syntax</span>
          <textarea rows="5" bind:value={model}></textarea>
        </label>
        <div class="two">
          <label class="field"><span>Estimator</span>
            <select bind:value={estimator}>
              <option value="ML">ML</option>
              <option value="MLR">MLR (robust)</option>
              <option value="WLSMV">WLSMV</option>
            </select>
          </label>
          <label class="field"><span>Missing</span>
            <select bind:value={missing}>
              <option value="listwise">Listwise</option>
              <option value="fiml">FIML</option>
            </select>
          </label>
        </div>
      {:else if kind === "efa"}
        <div class="two">
          <label class="field"><span>Factors</span><input type="number" min="1" max="20" bind:value={nfactors} /></label>
          <label class="field"><span>Extraction</span>
            <select bind:value={fm}>
              <option value="minres">Minres</option>
              <option value="ml">Maximum likelihood</option>
              <option value="pa">Principal axis</option>
            </select>
          </label>
        </div>
        <label class="field"><span>Rotation</span>
          <select bind:value={rotation}>
            <option value="oblimin">Oblimin</option>
            <option value="varimax">Varimax</option>
            <option value="promax">Promax</option>
            <option value="none">None</option>
          </select>
        </label>
        <label class="check"><input type="checkbox" bind:checked={polychoric} /><span>Polychoric correlations</span></label>
        <label class="check"><input type="checkbox" bind:checked={parallel} /><span>Parallel analysis</span></label>
      {:else if kind === "reliability"}
        <label class="field"><span>Factors</span><input type="number" min="1" max="10" bind:value={nfactors} /></label>
      {:else if kind === "irt"}
        <div class="two">
          <label class="field"><span>Model</span>
            <select bind:value={itemtype}>
              <option value="Rasch">Rasch (1PL)</option>
              <option value="2PL">2PL</option>
              <option value="3PL">3PL</option>
              <option value="graded">Graded response</option>
              <option value="gpcm">GPCM</option>
              <option value="nominal">Nominal</option>
            </select>
          </label>
          <label class="field"><span>Dimensions</span><input type="number" min="1" max="5" bind:value={dim} /></label>
        </div>
      {:else if kind === "dif"}
        <label class="field"><span>Group variable</span>
          <select bind:value={difGroup}><option value="">—</option>
            {#each variables as v (v.name)}<option value={v.name}>{v.label || v.name}</option>{/each}
          </select>
        </label>
        <label class="field"><span>Method</span>
          <select bind:value={difMethod}>
            <option value="MH">Mantel-Haenszel</option>
            <option value="logistic">Logistic regression</option>
          </select>
        </label>
      {/if}

      <button class="primary" onclick={run} disabled={busy || !meta}>{busy ? "Running…" : "Run"}</button>
    </aside>

    <section class="output">
      {#if error}<div class="banner err">{error}</div>{/if}
      {#if result}
        <div class="result-head"><h3>{result.title}</h3></div>
        {#each result.blocks as b, j (`pb-${j}`)}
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
            <FigureBlock block={b} cacheKey={`psy-${j}-${b.title}`} />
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
  .psy { display: flex; flex-direction: column; gap: 16px; padding: 4px 2px 40px; }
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
