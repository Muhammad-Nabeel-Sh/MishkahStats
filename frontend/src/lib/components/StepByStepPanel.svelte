<script lang="ts">
  import { getWindow } from "../api";
  import RichText from "./RichText.svelte";
  import InlineText from "./InlineText.svelte";
  import { downloadCsv } from "../solvedExamples/math";
  import { stepsTestFor, buildStepsInputs } from "../solvedExamples/comp/registry";
  import type { ProduceResult } from "../solvedExamples/comp/types";

  type SbsStep = {
    num: number;
    title: string;
    formula?: string;
    subresult?: string;
    table?: { columns: string[]; data: unknown[][] };
    csv_data?: string;
    csv_filename?: string;
  };

  let {
    datasetId,
    testId,
    params,
    hideWhenUnavailable = false,
    steps = null,
  }: {
    datasetId: string;
    testId: string;
    params: Record<string, unknown>;
    hideWhenUnavailable?: boolean;
    /** Engine-provided steps (from `result.steps`); when present no local compute runs. */
    steps?: SbsStep[] | null;
  } = $props();

  const engineSteps = $derived(steps && steps.length > 0 ? steps : null);
  const def = $derived(stepsTestFor(testId));
  const available = $derived(!!engineSteps || !!def);
  const paramSig = $derived(JSON.stringify(params));

  let open = $state(false);
  let loading = $state(false);
  let error = $state("");
  let result = $state<ProduceResult | null>(null);
  let lastSig = $state("");

  async function compute() {
    if (!def || engineSteps) return;
    loading = true;
    error = "";
    try {
      const w = await getWindow(datasetId, 1_000_000, 0);
      const inputs = buildStepsInputs(
        def,
        { columns: w.columns, rows: w.rows },
        params,
      );
      result = def.compute(inputs);
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
      result = null;
    } finally {
      loading = false;
    }
  }

  // Lazily compute on first expand, and recompute when the selection changes.
  $effect(() => {
    const sig = paramSig;
    if (!open || engineSteps) return;
    if (sig === lastSig && result) return;
    lastSig = sig;
    compute();
  });

  // Engine steps carry raw LaTeX; local solver steps already include delimiters.
  function formulaText(f?: string): string {
    if (!f) return "";
    return f.includes("$") ? f : `$$${f}$$`;
  }
</script>

{#snippet stepCard(step: SbsStep)}
  <div class="step">
    <div class="step-header">
      <span class="step-num">Step {step.num}:</span>
      <span class="step-title"><InlineText text={step.title} /></span>
    </div>
    {#if step.formula}
      <div class="step-formula"><RichText text={formulaText(step.formula)} /></div>
    {/if}
    {#if step.subresult}
      <div class="step-subresult"><RichText text={step.subresult} /></div>
    {/if}
    {#if step.table}
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              {#each step.table.columns as col}<th>{col}</th>{/each}
            </tr>
          </thead>
          <tbody>
            {#each step.table.data as row}
              <tr>{#each row as cell}<td>{cell}</td>{/each}</tr>
            {/each}
          </tbody>
        </table>
        {#if step.csv_data}
          <button
            class="csv-btn"
            onclick={() =>
              downloadCsv(
                step.csv_data ?? "",
                step.csv_filename ?? "table.csv",
              )}
          >
            Download as CSV
          </button>
        {/if}
      </div>
    {/if}
  </div>
{/snippet}

{#if available}
  <div class="sbs">
    <button
      class="sbs-toggle"
      onclick={() => (open = !open)}
      aria-expanded={open}
    >
      <span class="sbs-chevron" class:open>{open ? "▾" : "▸"}</span>
      Step-by-step explanation
    </button>

    {#if open}
      <div class="sbs-body">
        <p class="sbs-note">
          {engineSteps
            ? "Computed by the engine as part of this analysis."
            : "Derived from the variables selected above — the same data as the analysis."}
        </p>
        {#if engineSteps}
          {#each engineSteps as step}{@render stepCard(step)}{/each}
        {:else if loading}
          <p class="sbs-note">Computing…</p>
        {:else if error}
          <div class="sec sec-error">{error}</div>
        {:else if result}
          {#each result.steps as step}{@render stepCard(step)}{/each}

          {#if result.summary}
            <h4 class="sbs-summary-title">Summary of Results</h4>
            <div class="table-wrap">
              <table>
                <thead>
                  <tr>
                    {#each result.summary.columns as col}<th>{col}</th>{/each}
                  </tr>
                </thead>
                <tbody>
                  {#each result.summary.data as row}
                    <tr>{#each row as cell}<td>{cell}</td>{/each}</tr>
                  {/each}
                </tbody>
              </table>
            </div>
          {/if}
        {/if}
      </div>
    {/if}
  </div>
{:else if !hideWhenUnavailable}
  <p class="sbs-unavailable">
    Step-by-step is not yet available for this test.
  </p>
{/if}

<style>
  .sbs {
    margin-top: 16px;
    border-top: 1px solid var(--border-soft);
    padding-top: 12px;
  }

  .sbs-toggle {
    display: flex;
    align-items: center;
    gap: 8px;
    background: rgba(255, 255, 255, 0.04);
    border: 1px solid var(--border-c);
    color: var(--text);
    border-radius: 8px;
    padding: 8px 14px;
    font-size: 13px;
    font-weight: 600;
    cursor: pointer;
  }

  .sbs-toggle:hover {
    border-color: var(--accent);
    background: rgba(255, 255, 255, 0.08);
  }

  .sbs-chevron {
    font-size: 12px;
    color: var(--muted);
  }

  .sbs-body {
    margin-top: 12px;
  }

  .sbs-note {
    color: var(--muted);
    font-size: 12.5px;
    margin: 0 0 10px;
  }

  .sbs-unavailable {
    margin-top: 14px;
    color: var(--muted);
    font-size: 12.5px;
    font-style: italic;
  }

  .sbs-summary-title {
    margin: 18px 0 8px;
    font-size: 13px;
    text-transform: uppercase;
    letter-spacing: 0.4px;
    color: var(--accent);
  }

  .step {
    margin-bottom: 14px;
    padding: 12px 14px;
    border: 1px solid rgba(200, 200, 255, 0.12);
    border-radius: var(--radius);
    background: rgba(50, 50, 50, 0.03);
  }

  .step-header {
    margin-bottom: 6px;
  }

  .step-num {
    font-weight: 700;
    color: var(--accent);
    margin-right: 4px;
  }

  .step-title {
    font-weight: 600;
    color: var(--text);
  }

  .step-formula {
    margin: 6px 0;
  }

  .step-subresult {
    margin: 6px 0;
    color: var(--muted);
    font-size: 14px;
  }

  .table-wrap {
    overflow-x: auto;
    margin: 10px 0;
  }

  table {
    width: 100%;
    border-collapse: collapse;
    font-size: 13px;
  }

  th {
    text-align: left;
    padding: 6px 10px;
    border-bottom: 2px solid var(--border-soft);
    font-weight: 600;
    color: var(--muted);
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.4px;
  }

  td {
    padding: 5px 10px;
    border-bottom: 1px solid rgba(255, 255, 255, 0.05);
  }

  .csv-btn {
    margin-top: 6px;
    font-size: 12px;
    padding: 4px 10px;
    border-radius: 6px;
    background: rgba(255, 255, 255, 0.06);
    border: 1px solid var(--border-soft);
    color: var(--text);
    cursor: pointer;
  }

  .csv-btn:hover {
    background: rgba(255, 255, 255, 0.12);
  }
</style>
