<script lang="ts">
  import { activeDatasetId } from "../stores";
  import type { DatasetMeta, Result, Block, FigureBlock as FigureBlockType, TableBlock } from "../types";
  import { analyze, getMeta } from "../api";
  import { loadExampleDataset } from "../examples";
  import FigureBlock from "./FigureBlock.svelte";
  import InlineText from "./InlineText.svelte";
  import RichText from "./RichText.svelte";

  type ModelKind =
    | "linear_mixed" | "glmm" | "mmrm" | "gee" | "ordinal_mixed"
    | "emmeans_compare" | "mixed_slopes" | "mixed_influence" | "mixed_diagnostics";
  type MissingKind = "missing_patterns" | "multiple_imputation";

  let meta = $state<DatasetMeta | null>(null);
  let loadError = $state("");
  let tab = $state<"model" | "missing">("model");

  let modelKind = $state<ModelKind>("linear_mixed");
  let yVar = $state("");
  let groupVars = $state<string[]>([]);
  let fixedVars = $state<string[]>([]);
  let randomVars = $state<string[]>([]);
  let reTerms = $state("");
  let family = $state("binomial");
  let corstr = $state("exchangeable");
  let link = $state("logit");
  let spec = $state("");
  let byVar = $state("");
  let contrast = $state("pairwise");
  let trendVar = $state("");
  let reml = $state(true);
  let pMethod = $state("satterthwaite");
  let type3 = $state(false);
  let robust = $state(false);
  let zeroInflated = $state(false);

  // MMRM
  let mmOutcome = $state("");
  let mmTime = $state("");
  let mmSubject = $state("");
  let mmGroup = $state("");
  let mmCovs = $state<string[]>([]);
  let covStruct = $state("us");

  let missingKind = $state<MissingKind>("missing_patterns");
  let missVars = $state<string[]>([]);
  let miOutcome = $state("");
  let miPredictors = $state<string[]>([]);
  let miModel = $state("linear");
  let miM = $state(5);
  let miMaxit = $state(5);
  let miSeed = $state(123);

  let result = $state<Result | null>(null);
  let busy = $state(false);
  let error = $state("");

  const variables = $derived(meta?.variables ?? []);
  const lmerFamily = $derived(
    ["linear_mixed", "glmm", "ordinal_mixed", "emmeans_compare", "mixed_slopes", "mixed_influence", "mixed_diagnostics"].includes(modelKind),
  );

  async function loadMeta(id: string | null) {
    meta = null;
    loadError = "";
    result = null;
    yVar = ""; groupVars = []; fixedVars = []; randomVars = []; missVars = [];
    miOutcome = ""; miPredictors = []; mmOutcome = ""; mmTime = ""; mmSubject = ""; mmGroup = ""; mmCovs = [];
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

  function toggle(list: string[], name: string): string[] {
    return list.includes(name) ? list.filter((n) => n !== name) : [...list, name];
  }

  function buildParams(): Record<string, unknown> | null {
    if (tab === "missing") {
      if (missingKind === "missing_patterns") {
        if (!missVars.length) { error = "Select at least one variable."; return null; }
        return { variables: missVars };
      }
      if (!miOutcome || !miPredictors.length) { error = "Select an outcome and predictors."; return null; }
      return { outcome: miOutcome, predictors: miPredictors, model_type: miModel, m: miM, maxit: miMaxit, seed: miSeed };
    }

    if (modelKind === "mmrm") {
      if (!mmOutcome || !mmTime || !mmSubject) {
        error = "MMRM needs an outcome, a time factor, and a subject id.";
        return null;
      }
      const p: Record<string, unknown> = {
        outcome: mmOutcome, time: mmTime, subject: mmSubject, cov_struct: covStruct,
      };
      if (mmGroup) p.group = [mmGroup];
      if (mmCovs.length) p.covariates = mmCovs;
      return p;
    }

    if (!yVar || !groupVars.length || !fixedVars.length) {
      error = "Select a dependent variable, at least one fixed effect, and at least one grouping variable.";
      return null;
    }
    const p: Record<string, unknown> = {
      y: yVar, fixed: fixedVars, random: randomVars, group: groupVars,
    };
    if (reTerms.trim()) p.re_terms = reTerms.trim();

    if (modelKind === "linear_mixed") {
      p.reml = reml; p.p_method = pMethod; p.type3 = type3; p.robust = robust;
    } else if (modelKind === "glmm") {
      p.family = family; p.zero_inflated = zeroInflated; p.type3 = type3;
    } else if (modelKind === "gee") {
      p.family = family; p.corstr = corstr;
    } else if (modelKind === "ordinal_mixed") {
      p.link = link;
    } else if (modelKind === "emmeans_compare") {
      p.spec = spec || fixedVars[0]; p.contrast = contrast; if (byVar) p.by = byVar;
    } else if (modelKind === "mixed_slopes") {
      p.trend_var = trendVar; p.spec = spec || fixedVars.find((v) => v !== trendVar) || fixedVars[0];
    } else if (modelKind === "mixed_diagnostics") {
      p.family = family;
    }
    return p;
  }

  const testId = $derived(tab === "missing" ? `r_${missingKind}` : `r_${modelKind}`);

  async function run() {
    error = "";
    if (!meta) { error = "Load a dataset on the Data page first."; return; }
    const params = buildParams();
    if (!params) return;
    busy = true;
    try {
      result = await analyze({ test_id: testId, dataset_id: meta.id, params });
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

<div class="mixed">
  <header class="head">
    <div>
      <h2>Mixed Models &amp; Missing Data</h2>
      <p class="muted">
        Multilevel / GEE / repeated-measures models and multiple imputation, powered by R
        (<code>lme4</code>, <code>glmmTMB</code>, <code>mmrm</code>, <code>geepack</code>, <code>mice</code>).
      </p>
    </div>
    <div class="head-right">
      <button class="ghost small" onclick={() => loadExampleDataset(`r_${modelKind}`)}>Load example</button>
      <div class="tabs">
        <button class:active={tab === "model"} onclick={() => { tab = "model"; result = null; }}>Model</button>
        <button class:active={tab === "missing"} onclick={() => { tab = "missing"; result = null; }}>Missing data</button>
      </div>
    </div>
  </header>

  {#if !$activeDatasetId}
    <div class="banner info">Select a dataset on the <strong>Data</strong> page to begin.</div>
  {:else if loadError}
    <div class="banner err">{loadError}</div>
  {/if}

  <div class="layout">
    <aside class="panel">
      {#if tab === "model"}
        <label class="field"><span>Model</span>
          <select bind:value={modelKind}>
            <option value="linear_mixed">Linear mixed model</option>
            <option value="glmm">Generalized linear mixed model</option>
            <option value="mmrm">Repeated measures (MMRM)</option>
            <option value="gee">GEE</option>
            <option value="ordinal_mixed">Ordinal mixed model</option>
            <option value="emmeans_compare">Estimated marginal means</option>
            <option value="mixed_slopes">Simple slopes</option>
            <option value="mixed_influence">Cluster influence</option>
            <option value="mixed_diagnostics">Diagnostics</option>
          </select>
        </label>

        {#if modelKind === "mmrm"}
          <label class="field"><span>Outcome</span>
            <select bind:value={mmOutcome}><option value="">—</option>
              {#each variables as v (v.name)}<option value={v.name}>{v.label || v.name}</option>{/each}
            </select>
          </label>
          <div class="two">
            <label class="field"><span>Time (factor)</span>
              <select bind:value={mmTime}><option value="">—</option>
                {#each variables as v (v.name)}<option value={v.name}>{v.label || v.name}</option>{/each}
              </select>
            </label>
            <label class="field"><span>Subject id</span>
              <select bind:value={mmSubject}><option value="">—</option>
                {#each variables as v (v.name)}<option value={v.name}>{v.label || v.name}</option>{/each}
              </select>
            </label>
          </div>
          <label class="field"><span>Treatment group (optional)</span>
            <select bind:value={mmGroup}><option value="">None</option>
              {#each variables as v (v.name)}<option value={v.name}>{v.label || v.name}</option>{/each}
            </select>
          </label>
          <div class="field"><span>Covariates (optional)</span>
            <div class="var-list short">
              {#each variables as v (v.name)}
                <label class="var"><input type="checkbox" checked={mmCovs.includes(v.name)} onchange={() => (mmCovs = toggle(mmCovs, v.name))} /><span>{v.label || v.name}</span></label>
              {/each}
            </div>
          </div>
          <label class="field"><span>Covariance structure</span>
            <select bind:value={covStruct}>
              <option value="us">Unstructured</option>
              <option value="ar1">AR(1)</option>
              <option value="cs">Compound symmetry</option>
              <option value="toep">Toeplitz</option>
              <option value="ad">Ante-dependence</option>
            </select>
          </label>
        {:else}
          <label class="field"><span>Dependent variable</span>
            <select bind:value={yVar}><option value="">—</option>
              {#each variables as v (v.name)}<option value={v.name}>{v.label || v.name}</option>{/each}
            </select>
          </label>
          <div class="field"><span>Fixed effects</span>
            <div class="var-list">
              {#each variables as v (v.name)}
                <label class="var"><input type="checkbox" checked={fixedVars.includes(v.name)} onchange={() => (fixedVars = toggle(fixedVars, v.name))} /><span>{v.label || v.name}</span></label>
              {/each}
            </div>
          </div>
          {#if lmerFamily}
            <div class="field"><span>Random slopes (optional; intercept always included)</span>
              <div class="var-list short">
                {#each variables as v (v.name)}
                  <label class="var"><input type="checkbox" checked={randomVars.includes(v.name)} onchange={() => (randomVars = toggle(randomVars, v.name))} /><span>{v.label || v.name}</span></label>
                {/each}
              </div>
            </div>
          {/if}
          <div class="field"><span>Grouping variable(s) — select several for crossed/nested</span>
            <div class="var-list short">
              {#each variables as v (v.name)}
                <label class="var"><input type="checkbox" checked={groupVars.includes(v.name)} onchange={() => (groupVars = toggle(groupVars, v.name))} /><span>{v.label || v.name}</span></label>
              {/each}
            </div>
          </div>
          {#if lmerFamily}
            <label class="field"><span>Advanced random terms (one per line)</span>
              <textarea rows="2" placeholder="1 | id&#10;1 | school/class" bind:value={reTerms}></textarea>
            </label>
          {/if}

          {#if modelKind === "linear_mixed"}
            <label class="field"><span>p-values</span>
              <select bind:value={pMethod}>
                <option value="satterthwaite">Satterthwaite</option>
                <option value="kenward-roger">Kenward–Roger</option>
                <option value="asymptotic">Asymptotic (z)</option>
              </select>
            </label>
            <label class="check"><input type="checkbox" bind:checked={type3} /><span>Type III tests</span></label>
            <label class="check"><input type="checkbox" bind:checked={robust} /><span>Cluster-robust SE (CR2)</span></label>
            <label class="check"><input type="checkbox" bind:checked={reml} /><span>REML estimation</span></label>
          {/if}
          {#if modelKind === "glmm"}
            <label class="field"><span>Family</span>
              <select bind:value={family}>
                <option value="binomial">Binomial</option>
                <option value="poisson">Poisson</option>
                <option value="nbinom">Negative binomial (NB2)</option>
                <option value="nbinom1">Negative binomial (NB1)</option>
                <option value="gamma">Gamma</option>
                <option value="beta">Beta</option>
                <option value="tweedie">Tweedie</option>
                <option value="gaussian">Gaussian</option>
              </select>
            </label>
            <label class="check"><input type="checkbox" bind:checked={zeroInflated} /><span>Zero-inflated</span></label>
            <label class="check"><input type="checkbox" bind:checked={type3} /><span>Type III tests</span></label>
          {/if}
          {#if modelKind === "gee"}
            <label class="field"><span>Family</span>
              <select bind:value={family}>
                <option value="gaussian">Gaussian</option>
                <option value="binomial">Binomial</option>
                <option value="poisson">Poisson</option>
              </select>
            </label>
            <label class="field"><span>Working correlation</span>
              <select bind:value={corstr}>
                <option value="exchangeable">Exchangeable</option>
                <option value="independence">Independence</option>
                <option value="ar1">AR(1)</option>
                <option value="unstructured">Unstructured</option>
              </select>
            </label>
          {/if}
          {#if modelKind === "ordinal_mixed"}
            <label class="field"><span>Link</span>
              <select bind:value={link}>
                <option value="logit">Logit</option>
                <option value="probit">Probit</option>
                <option value="cloglog">Complementary log-log</option>
              </select>
            </label>
          {/if}
          {#if modelKind === "mixed_diagnostics"}
            <label class="field"><span>Family</span>
              <select bind:value={family}>
                <option value="gaussian">Gaussian</option>
                <option value="binomial">Binomial</option>
                <option value="poisson">Poisson</option>
              </select>
            </label>
          {/if}
          {#if modelKind === "emmeans_compare"}
            <label class="field"><span>Factor for EMMs (blank = first fixed effect)</span>
              <input type="text" bind:value={spec} placeholder="e.g. trt" />
            </label>
            <label class="field"><span>Slice by (optional)</span>
              <input type="text" bind:value={byVar} placeholder="e.g. time" />
            </label>
            <label class="field"><span>Contrast</span>
              <select bind:value={contrast}>
                <option value="pairwise">Pairwise</option>
                <option value="trt.vs.ctrl">Treatment vs control</option>
                <option value="eff">Effect (deviation)</option>
                <option value="poly">Polynomial</option>
                <option value="consec">Consecutive</option>
              </select>
            </label>
          {/if}
          {#if modelKind === "mixed_slopes"}
            <label class="field"><span>Continuous variable (slope)</span>
              <input type="text" bind:value={trendVar} placeholder="e.g. time" />
            </label>
            <label class="field"><span>Factor to compare slopes across</span>
              <input type="text" bind:value={spec} placeholder="e.g. trt" />
            </label>
          {/if}
        {/if}
      {:else}
        <label class="field"><span>Missing-data analysis</span>
          <select bind:value={missingKind}>
            <option value="missing_patterns">Missing-data patterns</option>
            <option value="multiple_imputation">Multiple imputation (pooled)</option>
          </select>
        </label>
        {#if missingKind === "missing_patterns"}
          <div class="field"><span>Variables</span>
            <div class="var-list">
              {#each variables as v (v.name)}
                <label class="var"><input type="checkbox" checked={missVars.includes(v.name)} onchange={() => (missVars = toggle(missVars, v.name))} /><span>{v.label || v.name}</span></label>
              {/each}
            </div>
          </div>
        {:else}
          <label class="field"><span>Outcome</span>
            <select bind:value={miOutcome}><option value="">—</option>
              {#each variables as v (v.name)}<option value={v.name}>{v.label || v.name}</option>{/each}
            </select>
          </label>
          <div class="field"><span>Predictors</span>
            <div class="var-list">
              {#each variables as v (v.name)}
                <label class="var"><input type="checkbox" checked={miPredictors.includes(v.name)} onchange={() => (miPredictors = toggle(miPredictors, v.name))} /><span>{v.label || v.name}</span></label>
              {/each}
            </div>
          </div>
          <label class="field"><span>Analysis model</span>
            <select bind:value={miModel}>
              <option value="linear">Linear</option>
              <option value="logistic">Logistic</option>
              <option value="cox">Cox</option>
            </select>
          </label>
          <div class="two">
            <label class="field"><span>Imputations (m)</span><input type="number" min="2" max="50" bind:value={miM} /></label>
            <label class="field"><span>Iterations</span><input type="number" min="1" max="50" bind:value={miMaxit} /></label>
          </div>
          <label class="field"><span>Seed</span><input type="number" bind:value={miSeed} /></label>
        {/if}
      {/if}

      <button class="primary" onclick={run} disabled={busy || !meta}>{busy ? "Running…" : "Run"}</button>
    </aside>

    <section class="output">
      {#if error}<div class="banner err">{error}</div>{/if}
      {#if result}
        <div class="result-head"><h3>{result.title}</h3></div>
        {#each result.blocks as b, j (`mb-${j}`)}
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
            <FigureBlock block={b} cacheKey={`mixed-${j}-${b.title}`} />
          {/if}
        {/each}
        {#if result.citations?.length}
          <details class="citations"><summary>References</summary>
            <ul>{#each result.citations as c (c)}<li><RichText text={c} /></li>{/each}</ul>
          </details>
        {/if}
      {:else}
        <div class="empty">
          <p class="muted">Configure a model on the left and press <strong>Run</strong>.</p>
        </div>
      {/if}
    </section>
  </div>
</div>

<style>
  .mixed { display: flex; flex-direction: column; gap: 16px; padding: 4px 2px 40px; }
  .head { display: flex; align-items: flex-start; justify-content: space-between; gap: 16px; flex-wrap: wrap; }
  .head h2 { margin: 0 0 4px; }
  .head-right { display: flex; align-items: center; gap: 12px; }
  .tabs { display: flex; gap: 6px; }
  .tabs button {
    font-size: 13px; padding: 7px 14px; border-radius: 8px;
    background: rgba(255,255,255,0.05); border: 1px solid var(--border-soft); color: var(--muted);
  }
  .tabs button.active { color: var(--text); border-color: var(--accent); background: rgba(76,120,168,0.15); }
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
  .two { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
  .check { display: flex; align-items: center; gap: 8px; font-size: 13px; }
  .var-list {
    max-height: 180px; overflow-y: auto; border: 1px solid var(--border-soft);
    border-radius: 8px; padding: 6px; background: rgba(20,21,28,0.5);
    display: flex; flex-direction: column; gap: 2px;
  }
  .var-list.short { max-height: 110px; }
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
