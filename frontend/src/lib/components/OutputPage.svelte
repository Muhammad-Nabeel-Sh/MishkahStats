<script lang="ts">
  import { results } from "../stores";
  import type { Block, Column, Result } from "../types";
  import FigureBlock from "./FigureBlock.svelte";

  function formatCell(value: string | number, col: Column): string {
    if (typeof value === "string") return value;
    if (col.type === "int") return String(Math.round(value));
    const fmt = col.format ?? ".3f";
    const match = fmt.match(/\.(\d+)f/);
    if (match) return value.toFixed(parseInt(match[1], 10));
    return String(value);
  }

  function isCallout(b: Block): b is Extract<Block, { type: "text" }> {
    return ["text", "info", "success", "warning", "error"].includes(b.type);
  }

  function isTable(b: Block): b is Extract<Block, { type: "table" }> {
    return b.type === "table";
  }

  function isFigure(b: Block): b is Extract<Block, { type: "figure" }> {
    return b.type === "figure";
  }
</script>

<h2>Output</h2>
{#if $results.length === 0}
  <div class="callout">No results yet. Run an analysis from the Analyze tab.</div>
{/if}

{#each $results as res, i (i)}
  <div class="result-head">
    <strong>{res.title}</strong>
    {#if res.dataset_id}
      <span class="muted"> · dataset: {res.dataset_id}</span>
    {/if}
    <button
      class="ghost small"
      onclick={() => results.update((r) => r.filter((_, j) => j !== i))}
    >
      Remove
    </button>
  </div>

  {#each res.blocks as b, j (`${i}-${j}`)}
    {#if isCallout(b)}
      <div class="callout {b.type}">{b.content}</div>
    {:else if isTable(b)}
      <div class="card">
        <h4>{b.title}</h4>
        <table class="block-table">
          <thead>
            <tr>
              {#each b.columns as c (c.name)}
                <th>{c.name}</th>
              {/each}
            </tr>
          </thead>
          <tbody>
            {#each b.data as row}
              <tr>
                {#each row as cell, ci (ci)}
                  <td>{formatCell(cell, b.columns[ci])}</td>
                {/each}
              </tr>
            {/each}
          </tbody>
        </table>
        {#if b.footnote}
          <div class="muted" style="margin-top: 8px">{b.footnote}</div>
        {/if}
      </div>
    {:else if isFigure(b)}
      <FigureBlock block={b} />
    {/if}
  {/each}

  {#if res.syntax}
    <details class="card">
      <summary>Syntax</summary>
      <pre>{res.syntax}</pre>
    </details>
  {/if}
{/each}

<style>
  .result-head {
    display: flex;
    align-items: center;
    gap: 10px;
    margin: 18px 0 8px;
    font-size: 16px;
  }

  .muted {
    color: var(--muted);
    font-size: 12px;
  }

  .small {
    margin-left: auto;
    padding: 4px 10px;
    font-size: 12px;
  }

  pre {
    font-family: Consolas, monospace;
    font-size: 13px;
    white-space: pre-wrap;
  }
</style>
