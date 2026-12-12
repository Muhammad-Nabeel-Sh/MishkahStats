<script lang="ts">
  import { onMount } from "svelte";
  import { calculate, getCalculatorSpec } from "../api";
  import type { Block, Result } from "../types";
  import FigureBlock from "./FigureBlock.svelte";
  import RichText from "./RichText.svelte";
  import InlineText from "./InlineText.svelte";
  import AddToReportButton from "./AddToReportButton.svelte";
  import { tablesFromResult } from "../report/blocks";

  let spec = $state<any>(null);
  let error = $state("");
  let running = $state(false);

  let method = $state("");
  let values = $state<Record<string, any>>({});
  let result = $state<Result | null>(null);

  onMount(async () => {
    try {
      spec = await getCalculatorSpec("trial_design");
      const methods = Object.keys(spec?.methods ?? {});
      if (methods.length) selectMethod(methods[0]);
    } catch (e) {
      error = String(e);
    }
  });

  const methodDef = $derived(spec?.methods?.[method] ?? null);

  function defaultsFor(id: string): Record<string, any> {
    const m = spec?.methods?.[id];
    const out: Record<string, any> = {};
    for (const p of m?.params ?? []) out[p.name] = p.default;
    return out;
  }

  function selectMethod(id: string) {
    method = id;
    values = defaultsFor(id);
    result = null;
    error = "";
  }

  function whenOk(p: any): boolean {
    if (!p.when) return true;
    for (const [dep, want] of Object.entries(p.when)) {
      const allowed = Array.isArray(want) ? want : [want];
      if (!allowed.includes(values[dep])) return false;
    }
    return true;
  }

  const visibleParams = $derived((methodDef?.params ?? []).filter(whenOk));

  function sectionClass(block: Block): string {
    switch (block.type) {
      case "warning":
        return "sec-amber";
      case "error":
        return "sec-error";
      case "success":
        return "sec-teal";
      case "info":
        return "sec-blue";
      default:
        return "sec-slate";
    }
  }

  async function run() {
    running = true;
    error = "";
    try {
      result = await calculate("trial_design", { method, ...values });
    } catch (e) {
      error = String(e);
    } finally {
      running = false;
    }
  }
</script>

<h2>Trial Design</h2>
<p class="hint">
  Group-sequential boundaries, prediction-model sample size (development and
  external validation), and cluster-randomised power — computed with the bundled
  R runtime (<code>gsDesign</code>, <code>pmsampsize</code>, <code>pmvalsampsize</code>,
  <code>WebPower</code>).
</p>

{#if error}
  <div class="sec sec-error">{error}</div>
{/if}

{#if !spec}
  <div class="sec sec-blue">Loading trial-design methods…</div>
{:else}
  <div class="td-grid">
    <div class="card">
      <h3>Design</h3>
      <label for="td-method">Method</label>
      <select
        id="td-method"
        value={method}
        onchange={(e) => selectMethod((e.target as HTMLSelectElement).value)}
      >
        {#each Object.entries(spec.methods) as [id, m] (id)}
          <option value={id}>{(m as any).label}</option>
        {/each}
      </select>
      {#if methodDef?.description}
        <p class="hint">{methodDef.description}</p>
      {/if}

      {#each visibleParams as p (p.name)}
        <label for={"td-" + p.name}>{p.label}</label>
        {#if p.kind === "select"}
          <select id={"td-" + p.name} bind:value={values[p.name]}>
            {#each p.options as o (o.value)}
              <option value={o.value}>{o.label}</option>
            {/each}
          </select>
        {:else}
          <input
            id={"td-" + p.name}
            type="number"
            bind:value={values[p.name]}
            min={p.min}
            max={p.max}
            step={p.step ?? 1}
          />
        {/if}
      {/each}

      <button onclick={run} disabled={running} style="margin-top: 14px">
        {running ? "Computing…" : "Run design"}
      </button>
    </div>

    <div class="card">
      <h3>Results</h3>
      {#if !result}
        <div class="sec sec-blue">
          Results will appear here once the design is computed.
        </div>
      {:else}
        <div class="actions">
          <AddToReportButton
            disabled={!result}
            build={() => (result ? tablesFromResult(result, { kind: "other", label: "Trial design" }) : [])}
          />
        </div>
        {#each result.blocks as block, i (i)}
          {#if block.type === "table"}
            <div class="table-wrap">
              {#if block.title}<h4 class="sec-title">{block.title}</h4>{/if}
              <table>
                <thead>
                  <tr>
                    {#each block.columns as col}
                      <th><InlineText text={col.name} /></th>
                    {/each}
                  </tr>
                </thead>
                <tbody>
                  {#each block.data as row}
                    <tr>
                      {#each row as cell}
                        <td><InlineText text={String(cell)} /></td>
                      {/each}
                    </tr>
                  {/each}
                </tbody>
              </table>
              {#if block.footnote}
                <p class="table-footnote"><InlineText text={block.footnote} /></p>
              {/if}
            </div>
          {:else if block.type === "figure"}
            <FigureBlock {block} bare />
          {:else if block.type === "text"}
            <div class="sec {sectionClass(block)}"><RichText text={block.content} /></div>
          {:else}
            <div class="sec {sectionClass(block)}"><RichText text={block.content} /></div>
          {/if}
        {/each}
      {/if}
    </div>
  </div>
{/if}

<style>
  .hint {
    color: var(--muted);
    font-size: 14px;
    margin-top: 4px;
  }
  .td-grid {
    display: grid;
    grid-template-columns: minmax(300px, 0.85fr) minmax(340px, 1.15fr);
    gap: 18px;
    align-items: start;
  }
  label {
    display: block;
    font-size: 12px;
    color: var(--muted);
    margin: 10px 0 3px;
    text-transform: uppercase;
    letter-spacing: 0.03em;
  }
  select,
  input[type="number"] {
    width: 100%;
  }
  .table-wrap {
    overflow-x: auto;
    margin: 8px 0 12px;
  }
  table {
    width: 100%;
    border-collapse: collapse;
    font-size: 14px;
  }
  th,
  td {
    border: 1px solid var(--border-soft);
    padding: 5px 8px;
    text-align: left;
  }
  th {
    background: var(--accent-soft, rgba(77, 163, 255, 0.12));
    font-weight: 600;
  }
  .table-footnote {
    color: var(--muted);
    font-size: 12px;
    margin: 4px 0 0;
  }
</style>
