<script lang="ts">
  import RichText from "./RichText.svelte";
  import InlineText from "./InlineText.svelte";

  type SbsStep = {
    num: number;
    title: string;
    formula?: string;
    subresult?: string;
    table?: { columns: string[]; data: unknown[][] };
  };

  let { steps = null }: { steps?: SbsStep[] | null } = $props();

  const engineSteps = $derived(steps && steps.length > 0 ? steps : null);
  let open = $state(false);

  // Engine steps carry raw LaTeX; wrap it in math delimiters for the renderer.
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
      <div class="step-formula">
        <RichText text={formulaText(step.formula)} />
      </div>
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
              <tr
                >{#each row as cell}<td>{cell}</td>{/each}</tr
              >
            {/each}
          </tbody>
        </table>
      </div>
    {/if}
  </div>
{/snippet}

{#if engineSteps}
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
        <p class="sbs-note">Computed by the engine as part of this analysis.</p>
        {#each engineSteps as step}{@render stepCard(step)}{/each}
      </div>
    {/if}
  </div>
{:else}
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
    width: 100%;
    /* background: rgba(255, 255, 255, 0.04); */
    background: linear-gradient(90deg, #14349f 0%, #630e82 70%);
    border: 1px solid var(--border-c);
    color: var(--text);
    border-radius: 8px;
    padding: 8px 14px;
    font-size: 15pt;
    font-weight: 600;
    cursor: pointer;
  }

  .sbs-toggle:hover {
    border-color: var(--accent);
    /* background: rgba(255, 255, 255, 0.08); */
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
</style>
