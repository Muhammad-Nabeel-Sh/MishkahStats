<script lang="ts">
  import { onMount } from "svelte";
  import { getCalculatorSpec, calculate } from "../api";
  import type { Result, Block } from "../types";
  import FigureBlock from "./FigureBlock.svelte";
  import RichText from "./RichText.svelte";

  let spec = $state<any>(null);
  let error = $state("");
  let loading = $state(false);

  let selectedType = $state("");
  let selectedMode = $state("A Priori");
  let values = $state<Record<string, any>>({});
  let result = $state<Result | null>(null);

  onMount(async () => {
    try {
      spec = await getCalculatorSpec("power");
      const types = Object.keys(spec.types);
      if (types.length > 0) {
        selectedType = types[0];
        initValues();
      }
    } catch (e) {
      error = String(e);
    }
  });

  const typeDef = $derived(spec?.types?.[selectedType] ?? null);

  const visibleParams = $derived(() => {
    if (!typeDef) return [];
    const solveFor = typeDef.solve_for?.[selectedMode] ?? "n_total";
    return typeDef.params.filter(
      (p: any) => p.name !== solveFor && p.name !== "mode" && p.name !== "type",
    );
  });

  const modeSolveFor = $derived(
    typeDef?.solve_for?.[selectedMode] ?? "n_total",
  );

  const solvedLabel = $derived(() => {
    if (!typeDef) return "";
    const p = typeDef.params.find((pp: any) => pp.name === modeSolveFor);
    return p?.label ?? modeSolveFor;
  });

  function initValues() {
    if (!typeDef) return;
    const newVals: Record<string, any> = {};
    for (const p of typeDef.params) {
      newVals[p.name] = values[p.name] ?? p.default;
    }
    newVals["type"] = selectedType;
    newVals["mode"] = selectedMode;
    values = newVals;
  }

  function selectType(tid: string) {
    selectedType = tid;
    result = null;
    initValues();
  }

  function selectMode(mode: string) {
    selectedMode = mode;
    values["mode"] = mode;
    result = null;
  }

  async function run() {
    if (!selectedType) return;
    loading = true;
    error = "";
    try {
      values["type"] = selectedType;
      values["mode"] = selectedMode;
      result = await calculate("power", values);
    } catch (e) {
      error = String(e);
    } finally {
      loading = false;
    }
  }

  function renderValue(v: any): string {
    if (typeof v === "number") {
      return Number.isInteger(v)
        ? String(v)
        : v.toFixed(4).replace(/0+$/, "").replace(/\.$/, "");
    }
    return String(v);
  }

  function autoRun() {
    if (selectedType) run();
  }
</script>

<h2>Power & Sample Size Calculator</h2>
<p class="hint">
  Compute a priori, post-hoc, sensitivity, criterion, and compromise power
  analyses for 28 statistical tests. Includes power curves, distribution plots,
  and sensitivity tables.
</p>

{#if error}
  <div class="callout error">{error}</div>
{/if}

{#if !spec}
  <div class="callout">Loading calculator spec…</div>
{:else}
  <div class="calc-grid">
    <div class="card type-panel">
      <h3>Test Type</h3>
      <div class="type-list">
        {#each Object.entries(spec.types) as [tid, tdef] (tid)}
          <button
            class="type-btn"
            class:active={selectedType === tid}
            onclick={() => selectType(tid)}
          >
            {(tdef as any).label}
          </button>
        {/each}
      </div>
    </div>

    <div class="card form-panel">
      {#if typeDef}
        <h3>{typeDef.label}</h3>

        <label for="calc-mode">Analysis Mode</label>
        <select
          id="calc-mode"
          onchange={(e) => selectMode((e.target as HTMLSelectElement).value)}
          value={selectedMode}
        >
          {#each Object.entries(spec.modes) as [mid, mlabel] (mid)}
            <option value={mid}>{mlabel}</option>
          {/each}
        </select>

        <div class="solve-for">
          Solving for: <strong>{solvedLabel()}</strong>
        </div>

        {#each visibleParams() as p (p.name)}
          <label for="calc-{p.name}">{p.label}</label>
          {#if p.kind === "select"}
            <select
              id="calc-{p.name}"
              bind:value={values[p.name]}
              onchange={autoRun}
            >
              {#each p.options as opt}
                <option value={opt.value}>{opt.label}</option>
              {/each}
            </select>
          {:else if p.name === "alpha"}
            <div class="slider-row">
              <input
                id="calc-{p.name}"
                type="range"
                bind:value={values[p.name]}
                min={p.min}
                max={p.max}
                step={p.step}
                oninput={autoRun}
              />
              <span class="slider-val"
                >{values[p.name]?.toFixed?.(3) ?? values[p.name]}</span
              >
            </div>
          {:else if p.name === "power"}
            <div class="slider-row">
              <input
                id="calc-{p.name}"
                type="range"
                bind:value={values[p.name]}
                min={p.min}
                max={p.max}
                step={p.step}
                oninput={autoRun}
              />
              <span class="slider-val"
                >{values[p.name]?.toFixed?.(3) ?? values[p.name]}</span
              >
            </div>
          {:else}
            <input
              id="calc-{p.name}"
              type="number"
              bind:value={values[p.name]}
              min={p.min}
              max={p.max}
              step={p.step}
            />
          {/if}
        {/each}

        <button class="calc-btn" onclick={run} disabled={loading}>
          {loading ? "Computing…" : "Calculate"}
        </button>
      {/if}
    </div>
  </div>

  {#if result}
    <div class="card result-panel">
      <h3>Results</h3>
      {#each result.blocks as block (block)}
        {#if block.type === "text"}
          <div class="text-block"><RichText text={block.content} /></div>
        {:else if block.type === "table"}
          <div class="table-wrap">
            <table>
              <thead>
                <tr>
                  {#each block.columns as col}
                    <th>{col.name}</th>
                  {/each}
                </tr>
              </thead>
              <tbody>
                {#each block.data as row}
                  <tr>
                    {#each row as cell}
                      <td>{cell}</td>
                    {/each}
                  </tr>
                {/each}
              </tbody>
            </table>
            {#if block.footnote}
              <p class="table-footnote">{block.footnote}</p>
            {/if}
          </div>
        {:else if block.type === "figure"}
          <FigureBlock {block} />
        {:else if block.type === "info"}
          <div class="callout info"><RichText text={block.content} /></div>
        {:else if block.type === "success"}
          <div class="callout success"><RichText text={block.content} /></div>
        {:else if block.type === "warning"}
          <div class="callout warning"><RichText text={block.content} /></div>
        {:else if block.type === "error"}
          <div class="callout error"><RichText text={block.content} /></div>
        {/if}
      {/each}
    </div>
  {/if}
{/if}

<style>
  .calc-grid {
    display: grid;
    grid-template-columns: 220px 1fr;
    gap: 18px;
    align-items: start;
    margin-top: 14px;
  }

  .type-panel {
    max-height: 70vh;
    overflow-y: auto;
  }

  .type-list {
    display: flex;
    flex-direction: column;
    gap: 2px;
    margin-top: 8px;
  }

  .type-btn {
    background: transparent;
    text-align: left;
    border-radius: var(--radius);
    padding: 7px 10px;
    color: var(--muted);
    font-size: 13px;
    font-weight: 500;
  }

  .type-btn.active {
    background: rgba(255, 75, 75, 0.15);
    color: var(--text);
  }

  .type-btn:hover {
    background: rgba(255, 255, 255, 0.05);
  }

  .form-panel {
    max-height: 70vh;
    overflow-y: auto;
  }

  .form-panel label {
    display: block;
    font-size: 12px;
    color: var(--muted);
    margin: 10px 0 3px;
    text-transform: uppercase;
    letter-spacing: 0.03em;
  }

  .form-panel select,
  .form-panel input {
    width: 100%;
    box-sizing: border-box;
  }

  .solve-for {
    margin: 10px 0;
    padding: 6px 10px;
    border-radius: var(--radius);
    background: rgba(255, 200, 60, 0.12);
    font-size: 13px;
    color: var(--text);
  }

  .calc-btn {
    margin-top: 16px;
    width: 100%;
  }

  .slider-row {
    display: flex;
    align-items: center;
    gap: 10px;
    margin-top: 4px;
  }

  .slider-row input[type="range"] {
    flex: 1;
    min-width: 0;
    height: 6px;
    -webkit-appearance: none;
    appearance: none;
    background: var(--border-soft);
    border-radius: 3px;
    outline: none;
  }

  .slider-row input[type="range"]::-webkit-slider-thumb {
    -webkit-appearance: none;
    appearance: none;
    width: 16px;
    height: 16px;
    border-radius: 50%;
    background: var(--accent);
    cursor: pointer;
  }

  .slider-val {
    min-width: 48px;
    text-align: right;
    font-size: 13px;
    font-weight: 600;
    color: var(--accent);
    font-variant-numeric: tabular-nums;
  }

  .result-panel {
    margin-top: 18px;
  }

  .result-panel h3 {
    margin: 0 0 12px;
  }

  .text-block {
    margin-bottom: 12px;
    font-size: 15px;
    line-height: 1.55;
  }

  .table-wrap {
    overflow-x: auto;
    margin-bottom: 16px;
  }

  table {
    width: 100%;
    border-collapse: collapse;
    font-size: 14px;
  }

  th {
    text-align: left;
    padding: 6px 10px;
    border-bottom: 2px solid var(--border-soft);
    font-weight: 600;
    color: var(--muted);
    font-size: 12px;
    text-transform: uppercase;
    letter-spacing: 0.04em;
  }

  td {
    padding: 5px 10px;
    border-bottom: 1px solid var(--border-soft);
    color: var(--text);
  }

  .table-footnote {
    margin: 6px 0 14px;
    font-size: 12px;
    color: var(--muted);
    font-style: italic;
  }

  h3 {
    margin: 0;
    font-size: 16px;
    color: var(--amber);
    text-transform: uppercase;
    letter-spacing: 0.04em;
  }

  .hint {
    color: var(--muted);
    font-size: 14px;
    margin-top: 4px;
  }
</style>
