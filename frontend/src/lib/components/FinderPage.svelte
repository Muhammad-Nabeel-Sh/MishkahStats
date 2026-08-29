<script lang="ts">
  import { onMount } from "svelte";
  import { finderMatch, getFinderCatalog } from "../api";
  import { currentPage, pendingTestId } from "../stores";
  import type {
    ConditionalOption,
    FinderCatalog,
    FinderDefinition,
    FinderMatchResponse,
  } from "../types";
  import RichText from "./RichText.svelte";

  const OBJECTIVES = [
    "Comparison",
    "Association/Correlation",
    "Prediction",
    "Diagnostic Accuracy",
    "Survival Analysis",
    "Structure Discovery",
    "Agreement / Reliability",
    "Trend / Time Series",
    "Equivalence / Non-inferiority",
  ];
  const DV_OPTIONS = [
    "Binary/Dichotomous",
    "Categorical",
    "Ordinal",
    "Discrete",
    "Continuous",
    "Multiple Continuous",
    "Time-to-event",
  ];
  const IV_OPTIONS = [
    "Binary/Dichotomous",
    "Categorical",
    "Ordinal",
    "Discrete",
    "Continuous",
    "Multiple Continuous",
    "None",
  ];

  let catalog = $state<FinderCatalog | null>(null);
  let error = $state("");
  let view = $state<"finder" | "detail">("finder");
  let detailName = $state<string | null>(null);

  let objective = $state(OBJECTIVES[0]);
  let dependentVar = $state(DV_OPTIONS[0]);
  let independentVar = $state(IV_OPTIONS[0]);
  let groups = $state("1");
  let relation = $state("Independent");
  let distribution = $state("Normal");

  let matchResult = $state<FinderMatchResponse | null>(null);
  let selectedOption = $state<string>("");

  onMount(async () => {
    try {
      catalog = await getFinderCatalog();
    } catch (e) {
      error = String(e);
    }
  });

  const detail = $derived<FinderDefinition | null>(
    catalog?.definitions.find((d) => d.name === detailName) ?? null,
  );

  function conditional(): ConditionalOption[] | null {
    return matchResult?.conditional?.options ?? null;
  }

  async function find() {
    error = "";
    selectedOption = "";
    try {
      matchResult = await finderMatch({
        objective,
        dependent_var: dependentVar,
        independent_var: independentVar,
        groups,
        relation,
        distribution,
      });
      if (matchResult.conditional) {
        selectedOption = matchResult.conditional.options[0]?.label ?? "";
      }
    } catch (e) {
      error = String(e);
    }
  }

  const shownTests = $derived<string[]>(
    matchResult && conditional() && selectedOption
      ? (conditional()!.find((o) => o.label === selectedOption)?.tests ?? [])
      : (matchResult?.matches ?? []),
  );

  function openDetail(name: string) {
    detailName = name;
    view = "detail";
  }

  function back() {
    view = "finder";
    detailName = null;
  }

  function runInAnalyze(testId: string | null) {
    if (!testId) return;
    pendingTestId.set(testId);
    currentPage.set("analyze");
  }

  function regTitle(testId: string): string {
    return catalog?.registry_titles?.[testId] ?? testId;
  }
</script>

<h2>Statistical Test Finder</h2>
<p class="hint">
  Select your study characteristics to identify the appropriate statistical
  test.
</p>

{#if error}
  <div class="callout error">{error}</div>
{/if}

{#if !catalog}
  <div class="callout">Loading test catalog…</div>
{:else if view === "detail" && detail}
  <div class="detail-header">
    <button class="secondary" onclick={back}>← Back to finder</button>
    <h3>{detail.name}</h3>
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
          {#each String(detail.post_hoc).split(",") as m}
            • {m.trim()}<br />
          {/each}
        </div>
      {/if}
      {#if (catalog.checks[detail.name] ?? []).length > 0}
        <div class="sec sec-blue">
          <h4 class="sec-title">Recommended Assumption Checks</h4>
          <div class="check-list">
            {#each catalog.checks[detail.name] as [diag, cat, desc, testId] (diag)}
              <div class="check-item">
                <div class="check-head">
                  <b>{diag}</b>
                  <span class="sub">{cat}</span>
                  {#if testId}
                    <button
                      class="mini-run"
                      onclick={() => runInAnalyze(testId as string)}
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
        <div class="sec sec-teal">
          <h4 class="sec-title">Example</h4>
          <RichText text={detail.example} />
        </div>
      {/if}
      {#if detail.realworld_apps}
        <div class="sec sec-violet">
          <h4 class="sec-title">Real-world Applications</h4>
          <RichText text={detail.realworld_apps} />
        </div>
      {/if}
      <div>
        <h4 class="sec-title">Run Analysis</h4>
        {#if detail.test_id}
          <button onclick={() => runInAnalyze(detail.test_id)}>
            Open in Analyze ▶
          </button>
        {:else}
          <div class="callout">
            This test's interactive calculator isn't ported to the desktop app
            yet.
          </div>
        {/if}
      </div>
    </div>
  </div>
{:else}
  <div class="wizard-grid">
    <div class="card">
      <h3>1. Research Objective</h3>
      <label for="f-obj">What is your goal?</label>
      <select id="f-obj" bind:value={objective}>
        {#each OBJECTIVES as o (o)}
          <option value={o}>{o}</option>
        {/each}
      </select>

      <h3>2. Variables</h3>
      <label for="f-dv">Dependent variable (outcome / Y)</label>
      <select id="f-dv" bind:value={dependentVar}>
        {#each DV_OPTIONS as o (o)}
          <option value={o}>{o}</option>
        {/each}
      </select>
      <label for="f-iv">Independent variable (predictor / X)</label>
      <select id="f-iv" bind:value={independentVar}>
        {#each IV_OPTIONS as o (o)}
          <option value={o}>{o}</option>
        {/each}
      </select>

      <h3>3. Experimental Design</h3>
      <label for="f-grp">Number of groups</label>
      <select id="f-grp" bind:value={groups}>
        <option value="1">1</option>
        <option value="2">2</option>
        <option value="More than 2">More than 2</option>
        <option value="any">any</option>
      </select>
      <label for="f-rel">Relationship type</label>
      <select id="f-rel" bind:value={relation}>
        <option value="Independent">Independent</option>
        <option value="Dependent">Dependent</option>
        <option value="any">any</option>
      </select>
      <label for="f-dist">Distribution</label>
      <select id="f-dist" bind:value={distribution}>
        <option value="Normal">Normal</option>
        <option value="Non-normal">Non-normal</option>
        <option value="any">any</option>
      </select>

      {#if conditional()}
        <h3>4. Refine Test Selection</h3>
        <p class="hint">{matchResult!.conditional!.question}</p>
        {#each conditional()! as opt (opt.label)}
          <label class="radio-row">
            <input
              type="radio"
              name="cond"
              value={opt.label}
              bind:group={selectedOption}
            />
            <span>{opt.label}</span>
          </label>
        {/each}
      {/if}

      <button onclick={find} style="margin-top: 14px">Find My Test</button>
    </div>

    <div class="card">
      <h3>Results</h3>
      {#if matchResult === null}
        <div class="callout">
          Results will appear here once you click "Find My Test".
        </div>
      {:else if shownTests.length === 0}
        <div class="callout warning">
          No matching statistical test found. Try adjusting your selections.
        </div>
      {:else}
        <div class="callout success">Recommended Statistical Test(s):</div>
        <div class="result-list">
          {#each shownTests as t (t)}
            <button class="secondary result-btn" onclick={() => openDetail(t)}>
              ▶ {t}
            </button>
          {/each}
        </div>
        <div class="callout info screen-prompt">
          <b>Screening:</b> Before running, verify the assumptions below on your
          loaded dataset (available under the
          <em>Assumptions &amp; Diagnostics</em> section).
        </div>
        {#each shownTests as t (t)}
          {#if (catalog.checks[t] ?? []).length}
            <div class="screen-checks">
              {#each catalog.checks[t] as [diag, cat, desc, testId] (t + diag)}
                <button
                  class="secondary screen-check"
                  onclick={() => testId && runInAnalyze(testId as string)}
                  disabled={!testId}
                >
                  <span class="screen-check-name">{diag}</span>
                  <span class="sub">{cat}</span>
                </button>
              {/each}
            </div>
          {/if}
        {/each}
      {/if}
    </div>
  </div>

  <h3 style="margin-top: 24px">All Statistical Tests</h3>
  <p class="hint">Click on any test name to view it directly.</p>
  {#each catalog.categories as cat (cat.main + (cat.sub ?? ""))}
    <h4 class="cat-main">{cat.main}</h4>
    {#if cat.sub}
      <p class="cat-sub">{cat.sub}:</p>
    {/if}
    <div class="test-list">
      {#each cat.tests as t (t)}
        <button class="secondary test-btn" onclick={() => openDetail(t)}>
          📌 {t}
        </button>
      {/each}
    </div>
  {/each}

  {#if catalog.registry_categories?.length}
    <h3 style="margin-top: 24px">Diagnostics & Workflow (portable)</h3>
    <p class="hint">
      Assumption checks, diagnostics, and analysis tools runnable on a loaded
      dataset.
    </p>
    {#each catalog.registry_categories as cat (cat.main + (cat.sub ?? ""))}
      <h4 class="cat-main">{cat.main}</h4>
      {#if cat.sub}
        <p class="cat-sub">{cat.sub}:</p>
      {/if}
      <div class="test-list">
        {#each cat.tests as tid (tid)}
          <button
            class="secondary test-btn"
            onclick={() => runInAnalyze(tid as string)}
          >
            ▶ {regTitle(tid as string)}
          </button>
        {/each}
      </div>
    {/each}
  {/if}
{/if}

<style>
  .hint {
    color: var(--muted);
    font-size: 14px;
    margin-top: 4px;
  }

  .wizard-grid {
    display: grid;
    grid-template-columns: minmax(320px, 1fr) minmax(280px, 0.8fr);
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

  select {
    width: 100%;
  }

  .radio-row {
    display: flex;
    align-items: flex-start;
    gap: 8px;
    font-size: 13px;
    text-transform: none;
    letter-spacing: 0;
    color: var(--text);
    margin: 6px 0;
  }

  .radio-row input {
    margin-top: 2px;
  }

  .result-list {
    display: flex;
    flex-direction: column;
    gap: 6px;
    margin-top: 10px;
  }

  .screen-prompt {
    margin-top: 12px;
  }

  .screen-checks {
    display: flex;
    flex-direction: column;
    gap: 6px;
    margin-top: 8px;
  }

  .screen-check {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    text-align: left;
  }

  .screen-check-name {
    font-weight: 500;
  }

  .result-btn {
    text-align: left;
  }

  .detail-header {
    display: flex;
    align-items: center;
    gap: 14px;
    margin-bottom: 18px;
  }

  .detail-header h3 {
    margin: 0;
  }

  .detail-grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 20px;
    margin-top: 14px;
  }

  .sec {
    position: relative;
    margin-bottom: 14px;
    padding: 14px 16px;
    border-radius: 10px;
    border: 1px solid transparent;
    border-left: 4px solid var(--border);
    font-size: 15px;
    line-height: 1.55;
    color: var(--text);
  }

  .sec :global(p) {
    margin: 0 0 8px;
  }

  .sec :global(p:last-child) {
    margin-bottom: 0;
  }

  .sec :global(.latex-block),
  .sec :global(.latex-inline) {
    background: transparent;
    border: none;
    padding: 0;
    overflow: visible;
  }

  .sec-title {
    margin: 0 0 8px;
    font-size: 12px;
    font-weight: 700;
    color: var(--amber);
    text-transform: uppercase;
    letter-spacing: 0.05em;
  }

  .sec-blue .sec-title {
    color: #4da3ff;
  }
  .sec-teal .sec-title {
    color: #21c354;
  }
  .sec-violet .sec-title {
    color: #b48cff;
  }
  .sec-amber .sec-title {
    color: #ffa421;
  }
  .sec-indigo .sec-title {
    color: #7a84ff;
  }
  .sec-slate .sec-title {
    color: #8a91a3;
  }

  .sec-blue {
    background: linear-gradient(
      180deg,
      rgba(77, 163, 255, 0.1),
      rgba(77, 163, 255, 0.04)
    );
    border-left-color: #4da3ff;
  }

  .sec-teal {
    background: linear-gradient(
      180deg,
      rgba(33, 195, 84, 0.1),
      rgba(33, 195, 84, 0.04)
    );
    border-left-color: #21c354;
  }

  .sec-violet {
    background: linear-gradient(
      180deg,
      rgba(180, 140, 255, 0.12),
      rgba(180, 140, 255, 0.04)
    );
    border-left-color: #b48cff;
  }

  .sec-amber {
    background: linear-gradient(
      180deg,
      rgba(255, 164, 33, 0.1),
      rgba(255, 164, 33, 0.04)
    );
    border-left-color: #ffa421;
  }

  .sec-indigo {
    background: linear-gradient(
      180deg,
      rgba(120, 132, 255, 0.1),
      rgba(120, 132, 255, 0.04)
    );
    border-left-color: #7a84ff;
  }

  .sec-slate {
    background: linear-gradient(
      180deg,
      rgba(163, 168, 184, 0.1),
      rgba(163, 168, 184, 0.04)
    );
    border-left-color: #8a91a3;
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
    opacity: 0.6;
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

  .cat-main {
    margin: 18px 0 2px;
    font-size: 15px;
    color: var(--text);
  }

  .cat-sub {
    color: var(--muted);
    font-size: 13px;
    margin: 0 0 6px;
  }

  .test-list {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
    gap: 6px;
    margin-bottom: 10px;
  }

  .test-btn {
    text-align: left;
    font-size: 13px;
  }
</style>
