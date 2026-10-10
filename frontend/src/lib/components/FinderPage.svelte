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
  import type { ObjectiveSchema } from "../types";

  const FIELD_ORDER = [
    "dependent_var",
    "independent_var",
    "groups",
    "relation",
    "distribution",
  ];
  const FIELD_LABELS: Record<string, string> = {
    dependent_var: "Dependent variable (outcome / Y)",
    independent_var: "Independent variable (predictor / X)",
    groups: "Number of groups / raters",
    relation: "Relationship type",
    distribution: "Distribution",
  };
  const FIELD_DEFAULTS: Record<string, string> = {
    dependent_var: "Continuous",
    independent_var: "None",
    groups: "1",
    relation: "Independent",
    distribution: "Normal",
  };

  let catalog = $state<FinderCatalog | null>(null);
  let error = $state("");
  let view = $state<"finder" | "detail">("finder");
  let detailName = $state<string | null>(null);

  let objective = $state("");
  let answers = $state<Record<string, string>>({});

  let matchResult = $state<FinderMatchResponse | null>(null);
  let selectedOption = $state<string>("");

  const schema = $derived.by((): ObjectiveSchema | null => {
    return catalog?.objectives?.find((o) => o.objective === objective) ?? null;
  });

  const fields = $derived.by((): string[] => {
    const s = schema;
    if (!s) return [];
    return FIELD_ORDER.filter((f) => s.fields.includes(f));
  });

  function whenMatches(
    when: Record<string, string | string[]>,
    values: Record<string, string>,
  ): boolean {
    for (const [key, allowed] of Object.entries(when)) {
      const value = values[key];
      if (value === undefined || value === "" || value === "any") continue;
      if (Array.isArray(allowed)) {
        if (!allowed.includes(value)) return false;
      } else if (value !== allowed) {
        return false;
      }
    }
    return true;
  }

  const activeHints = $derived.by((): string[] => {
    const s = schema;
    if (!s) return [];
    return (s.hints ?? [])
      .filter((h) => whenMatches(h.when, answers))
      .map((h) => h.message);
  });

  function resetAnswers(s: ObjectiveSchema | null): Record<string, string> {
    const next: Record<string, string> = {};
    if (!s) return next;
    for (const f of s.fields) {
      next[f] = s.fixed?.[f] ?? FIELD_DEFAULTS[f] ?? s.options[f]?.[0] ?? "";
    }
    for (const [f, v] of Object.entries(s.fixed ?? {})) next[f] = v;
    return next;
  }

  function selectObjective(name: string) {
    objective = name;
    const s = catalog?.objectives?.find((o) => o.objective === name) ?? null;
    answers = resetAnswers(s);
    matchResult = null;
    selectedOption = "";
  }

  function onObjectiveChange(e: Event) {
    selectObjective((e.target as HTMLSelectElement).value);
  }

  onMount(async () => {
    try {
      catalog = await getFinderCatalog();
      const first = catalog.objectives?.[0];
      if (first) selectObjective(first.objective);
    } catch (e) {
      error = String(e);
    }
  });

  const detail = $derived.by((): FinderDefinition | null => {
    const cat = catalog;
    if (!cat) return null;
    return (
      cat.definitions.find((d) => d.name === detailName) ??
      (detailName ? (cat.registry_details[detailName] ?? null) : null) ??
      null
    );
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

  // Matches may be legacy definition names or registry test ids (R-backed
  // analyses); resolve both to the canonical registry title so the Finder,
  // Catalog, and Analyze pages show the same label.
  function labelFor(idOrName: string): string {
    const titles = catalog?.registry_titles;
    if (!titles) return idOrName;
    if (titles[idOrName]) return titles[idOrName];
    const testId = catalog?.definitions.find(
      (d) => d.name === idOrName,
    )?.test_id;
    return (testId && titles[testId]) ?? idOrName;
  }

  async function find() {
    error = "";
    selectedOption = "";
    try {
      const payload: {
        objective: string;
        dependent_var?: string;
        independent_var?: string;
        groups?: string;
        relation?: string;
        distribution?: string;
      } = { objective };
      for (const key of FIELD_ORDER) {
        const value = answers[key];
        if (value) (payload as Record<string, string>)[key] = value;
      }
      matchResult = await finderMatch(payload);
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
      <select id="f-obj" value={objective} onchange={onObjectiveChange}>
        {#each catalog.objectives as o (o.objective)}
          <option value={o.objective}>{o.objective}</option>
        {/each}
      </select>

      {#if schema}
        <h3>2. Study Characteristics</h3>
        {#each fields as f (f)}
          <label for={"f-" + f}>{FIELD_LABELS[f] ?? f}</label>
          <select id={"f-" + f} bind:value={answers[f]}>
            {#each schema.options[f] ?? [] as o (o)}
              <option value={o}>{o}</option>
            {/each}
          </select>
        {/each}
        {#if Object.keys(schema.fixed).length > 0}
          <p class="hint">
            Fixed for this objective:
            {Object.values(schema.fixed).join(", ")}.
          </p>
        {/if}
      {/if}

      {#each activeHints as h (h)}
        <div class="sec sec-amber hint-note">{h}</div>
      {/each}

      {#if conditional()}
        <h3>3. Refine Test Selection</h3>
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
        {#each activeHints as h (h)}
          <div class="sec sec-blue hint-note">{h}</div>
        {/each}
      {:else}
        <div class="sec sec-teal">Recommended Statistical Test(s):</div>
        <div class="result-list">
          {#each shownTests as t (t)}
            <button class="secondary result-btn" onclick={() => openDetail(t)}>
              ▶ {labelFor(t)}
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
{/if}

<style>
  .hint {
    color: var(--muted);
    font-size: 14px;
    margin-top: 4px;
  }

  .hint-note {
    font-size: 14px;
    margin-top: 12px;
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
</style>
