<script lang="ts">
  import type { FinderDefinition } from "../types";
  import RichText from "./RichText.svelte";
  import AddToReportButton from "./AddToReportButton.svelte";
  import { getTestCitations } from "../api";
  import { methodsBlocks } from "../report/methods";

  let {
    detail,
    checks = [],
    finderStatus,
    finderReason,
    onRun,
  }: {
    detail: FinderDefinition;
    checks?: [string, string, string, string | null][];
    finderStatus?: "findable" | "catalog_only";
    finderReason?: string;
    onRun: (testId: string | null) => void;
  } = $props();

  async function buildMethods() {
    const citations = detail.test_id ? await getTestCitations(detail.test_id) : [];
    return methodsBlocks(detail, citations, {
      kind: "other",
      label: "Test catalog",
      testId: detail.test_id ?? undefined,
    });
  }
</script>

<div class="detail-actions">
  <AddToReportButton build={buildMethods} small />
</div>

<div class="detail-grid">
  <div class="col">
    {#if detail.core_assumptions}
      <div class="sec sec-blue">
        <h4 class="sec-title">Core Assumptions</h4>
        <RichText text={detail.core_assumptions} />
      </div>
    {/if}
    {#if detail.explanation}
      <div class="sec sec-indigo">
        <h4 class="sec-title">Explanation</h4>
        <RichText text={detail.explanation} />
      </div>
    {/if}
    {#if detail.formula}
      <div class="sec sec-amber">
        <h4 class="sec-title">Formulae</h4>
        <RichText text={detail.formula} />
      </div>
    {/if}
    {#if detail.decision_rules}
      <div class="sec sec-teal">
        <h4 class="sec-title">Decision Rules</h4>
        <RichText text={detail.decision_rules} />
      </div>
    {/if}
    {#if detail.interpretation}
      <div class="sec sec-violet">
        <h4 class="sec-title">Interpretation</h4>
        <RichText text={detail.interpretation} />
      </div>
    {/if}
    {#if detail.post_hoc}
      <div class="sec sec-slate">
        <h4 class="sec-title">Available Post-Hoc Tests</h4>
        {#each String(detail.post_hoc).split(",") as method}
          • {method.trim()}<br />
        {/each}
      </div>
    {/if}
    {#if checks.length > 0}
      <div class="sec sec-orange">
        <h4 class="sec-title">Recommended Assumption Checks</h4>
        <div class="check-list">
          {#each checks as [diag, cat, desc, testId] (diag)}
            <div class="check-item">
              <div class="check-head">
                <b>{diag}</b>
                <span class="sub">{cat}</span>
                {#if testId}
                  <button
                    class="mini-run"
                    onclick={() => onRun(testId as string)}
                  >
                    Run ▶
                  </button>
                {:else}
                  <span class="sub unported">not ported</span>
                {/if}
              </div>
              <p class="muted">{desc}</p>
            </div>
          {/each}
        </div>
      </div>
    {/if}
  </div>
  <div class="col">
    {#if detail.example}
      <div class="sec sec-cyan">
        <h4 class="sec-title">Example</h4>
        <RichText text={detail.example} />
      </div>
    {/if}
    {#if detail.realworld_apps}
      <div class="sec sec-pink">
        <h4 class="sec-title">Real-world Applications</h4>
        <RichText text={detail.realworld_apps} />
      </div>
    {/if}
    {#if finderStatus === "catalog_only"}
      <div class="sec sec-slate">
        <h4 class="sec-title">Test Finder</h4>
        <p class="muted">
          Not offered by the Test Finder:
          {finderReason ?? "catalog-only analysis."}
        </p>
      </div>
    {/if}
    <div>
      <h4 class="sec-title">Run Analysis</h4>
      {#if detail.test_id}
        <button onclick={() => onRun(detail.test_id ?? null)}>
          Open in Analyze ▶
        </button>
      {:else}
        <div class="sec sec-blue">
          This test's interactive calculator isn't ported to the desktop app yet.
        </div>
      {/if}
    </div>
  </div>
</div>

<style>
  .detail-actions {
    display: flex;
    justify-content: flex-end;
    margin-bottom: 8px;
  }
  .detail-grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 20px;
    margin-top: 14px;
  }

  .check-item {
    border: 1px solid var(--border-soft);
    border-radius: var(--radius);
    padding: 8px 12px;
    margin-bottom: 6px;
    font-size: 15px;
  }

  .check-head {
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
  }

  .check-head .sub {
    margin-left: 0;
  }

  .mini-run {
    margin-left: auto;
    font-size: 12px;
    padding: 3px 10px;
    border-radius: var(--radius);
    background: rgba(84, 162, 75, 0.15);
    color: var(--text);
    border: 1px solid rgba(84, 162, 75, 0.35);
  }

  .mini-run:hover {
    background: rgba(84, 162, 75, 0.25);
  }

  .unported {
    font-style: italic;
    opacity: 0.75;
  }

  .check-item .sub {
    margin-left: 8px;
    font-size: 12px;
    color: var(--muted);
    font-style: italic;
  }

  .check-item p {
    margin: 4px 0 0;
    color: var(--muted);
    font-size: 15px;
  }

  .muted {
    color: var(--muted);
  }
</style>
