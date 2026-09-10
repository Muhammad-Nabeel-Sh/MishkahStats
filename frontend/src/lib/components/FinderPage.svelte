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

  const detail = $derived.by((): FinderDefinition | null => {
    const cat = catalog;
    if (!cat) return null;
    return cat.definitions.find((d) => d.name === detailName)
      ?? (detailName ? cat.registry_details[detailName] ?? null : null)
      ?? null;
  });

  // Registry tests with an authored explanation page open the detail view;
  // the rest jump straight into the Analyze section.
  function openDetail(name: string | null) {
    if (!name) return;
    detailName = name;
    view = "detail";
  }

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

  let query = $state("");
  // Which main categories are expanded. Default: all expanded.
  let openMains = $state<Record<string, boolean>>({});
  let toast = $state("");

  interface ListItem {
    label: string;
    kind: "def" | "reg";
    id: string;
  }
  interface ListSection {
    main: string;
    sub: string | null;
    key: string;
    tests: ListItem[];
  }

  // Merge legacy definitions (all have detail pages) with registry tests that
  // have an authored explanation page. Run-only registry tests are omitted.
  const allSections = $derived.by((): ListSection[] => {
    if (!catalog) return [];
    const out: ListSection[] = [];
    for (const c of catalog.categories) {
      out.push({
        main: c.main,
        sub: c.sub,
        key: c.main + (c.sub ?? ""),
        tests: c.tests.map((t) => ({ label: t, kind: "def" as const, id: t })),
      });
    }
    if (catalog.registry_categories && catalog.registry_details) {
      const details = catalog.registry_details;
      const titles = catalog.registry_titles;
      for (const c of catalog.registry_categories) {
        const kept = c.tests.filter((tid) => details[tid]);
        if (!kept.length) continue;
        out.push({
          main: c.main,
          sub: c.sub,
          key: c.main + (c.sub ?? ""),
          tests: kept.map((tid) => ({
            label: titles?.[tid] ?? tid,
            kind: "reg" as const,
            id: tid,
          })),
        });
      }
    }
    return out;
  });

  const q = $derived(query.trim().toLowerCase());

  const visibleSections = $derived.by(() => {
    if (!q) return allSections;
    const out: ListSection[] = [];
    for (const s of allSections) {
      const tests = s.tests.filter((t) => t.label.toLowerCase().includes(q));
      if (tests.length) out.push({ ...s, tests });
    }
    return out;
  });

  function toggleMain(key: string, open: boolean) {
    openMains[key] = open;
  }

  function isOpen(key: string) {
    return q ? true : openMains[key] !== false;
  }

  function openListItem(item: ListItem) {
    if (item.kind === "reg" && catalog?.registry_details?.[item.id]) {
      openDetail(item.id);
      return;
    }
    const def = catalog?.definitions.find((d) => d.name === item.id);
    if (def) {
      openDetail(item.id);
    } else {
      toast = `No detail page for "${item.label}" yet.`;
      setTimeout(() => (toast = ""), 2000);
    }
  }
</script>

<h2>Statistical Test Finder</h2>
<p class="hint">
  Select your study characteristics to identify the appropriate statistical
  test.
</p>

{#if error}
  <div class="sec sec-error">{error}</div>
{/if}

{#if !catalog}
  <div class="sec sec-blue">Loading test catalog…</div>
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
        <div class="sec sec-orange">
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
      <div>
        <h4 class="sec-title">Run Analysis</h4>
        {#if detail.test_id}
          <button onclick={() => runInAnalyze(detail.test_id)}>
            Open in Analyze ▶
          </button>
        {:else}
          <div class="sec sec-blue">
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
        <div class="sec sec-blue">
          Results will appear here once you click "Find My Test".
        </div>
      {:else if shownTests.length === 0}
        <div class="sec sec-amber">
          No matching statistical test found. Try adjusting your selections.
        </div>
      {:else}
        <div class="sec sec-teal">Recommended Statistical Test(s):</div>
        <div class="result-list">
          {#each shownTests as t (t)}
            <button class="secondary result-btn" onclick={() => openDetail(t)}>
              ▶ {t}
            </button>
          {/each}
        </div>
        <div class="sec sec-blue screen-prompt">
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
  <p class="hint">
    Tests with detailed explanation pages. Click a test name to view its page.
  </p>
  <input
    class="test-search"
    type="search"
    placeholder="Search tests by name…"
    bind:value={query}
  />
  {#if toast}
    <div class="sec sec-amber" style="margin-top: 8px">{toast}</div>
  {/if}
  {#if visibleSections.length === 0}
    <div class="sec sec-blue" style="margin-top: 8px">
      No tests match “{query}”.
    </div>
  {:else}
    {#each visibleSections as sec (sec.key)}
      {@const open = isOpen(sec.key)}
      <details
        class="cat-block"
        {open}
        ontoggle={(e) =>
          toggleMain(sec.key, (e.currentTarget as HTMLDetailsElement).open)}
      >
        <summary class="cat-head">
          <span class="chev">{open ? "▾" : "▸"}</span>
          <span class="cat-main">{sec.main}</span>
          {#if sec.sub}
            <span class="cat-sub">{sec.sub}</span>
          {/if}
          <span class="count">{sec.tests.length}</span>
        </summary>
        <div class="test-list">
          {#each sec.tests as item (sec.key + item.id)}
            <button
              class="secondary test-btn"
              onclick={() => openListItem(item)}
            >
              {item.kind === "reg" ? "📕" : "📖"}
              {item.label}
            </button>
          {/each}
        </div>
      </details>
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

  .test-search {
    width: 100%;
    max-width: 420px;
    margin: 10px 0 6px;
    padding: 8px 12px;
    border: 1px solid var(--border-soft);
    border-radius: var(--radius);
    background: var(--card-bg);
    color: var(--text);
  }

  .cat-block {
    margin: 0;
    border-bottom: 1px solid var(--border-soft);
  }

  .cat-head {
    display: flex;
    align-items: center;
    gap: 8px;
    cursor: pointer;
    padding: 8px 4px;
    list-style: none;
    user-select: none;
  }

  .cat-head::-webkit-details-marker {
    display: none;
  }

  .chev {
    color: var(--muted);
    font-size: 12px;
    width: 14px;
  }

  .cat-main {
    font-size: 15px;
    font-weight: 600;
    color: var(--text);
  }

  .cat-sub {
    font-size: 12px;
    color: var(--muted);
    font-style: italic;
  }

  .count {
    margin-left: auto;
    font-size: 12px;
    color: var(--muted);
    background: rgba(255, 255, 255, 0.05);
    border-radius: 999px;
    padding: 1px 8px;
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
