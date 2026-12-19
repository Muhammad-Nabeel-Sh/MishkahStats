<script lang="ts">
  import { onMount } from "svelte";
  import {
    finderMatch,
    getFinderCatalog,
    getFinderDefinition,
    getMeta,
    getSummary,
  } from "../api";
  import {
    answersFromVariables,
    buildFinderDecision,
    buildFinderPayload,
    type FinderVariable,
  } from "../finder";
  import { FINDER_ANSWER, kindOf } from "../defineVariables";
  import {
    activeDatasetId,
    catalogSearch,
    currentPage,
    finderContext,
    pendingTestId,
  } from "../stores";
  import type {
    ConditionalOption,
    FinderCatalog,
    FinderDefinition,
    FinderMatchResponse,
  } from "../types";
  import TestDetail from "./TestDetail.svelte";
  import type { ObjectiveSchema } from "../types";

  let catalog = $state<FinderCatalog | null>(null);
  let error = $state("");
  let view = $state<"finder" | "detail">("finder");
  let detailName = $state<string | null>(null);

  let objective = $state("");
  let answers = $state<Record<string, string>>({});

  let matchResult = $state<FinderMatchResponse | null>(null);
  let selectedOption = $state<string>("");
  let finding = $state(false);

  const schema = $derived.by((): ObjectiveSchema | null => {
    return catalog?.objectives?.find((o) => o.objective === objective) ?? null;
  });

  // The server owns the field order and labels for each objective.
  const fields = $derived(schema?.fields ?? []);

  function whenMatches(
    when: Record<string, string | string[]>,
    values: Record<string, string>,
  ): boolean {
    for (const [key, allowed] of Object.entries(when)) {
      const value = values[key];
      if (
        value === undefined ||
        value === "" ||
        value === "any" ||
        value === "Unsure"
      )
        continue;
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
      next[f] = s.fixed?.[f] ?? s.defaults?.[f] ?? s.options[f]?.[0] ?? "";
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

  // A changed study characteristic invalidates the previous recommendation;
  // showing stale results next to new answers is worse than asking for a rerun.
  function invalidate() {
    matchResult = null;
    selectedOption = "";
    error = "";
  }

  let prefillNote = $state("");

  // Deliberately a type/inference helper, not an automatic analysis choice:
  // the user picks the variables, then still confirms the answers and sees
  // the ranked matches.
  let chooser = $state<{ vars: FinderVariable[]; n: number } | null>(null);
  let chooseY = $state("");
  let chooseX = $state<string[]>([]);

  async function prefillFromDataset() {
    prefillNote = "";
    const id = $activeDatasetId;
    if (!id) {
      prefillNote = "No active dataset. Load one on the Data page first.";
      return;
    }
    try {
      const [meta, summary] = await Promise.all([
        getMeta(id),
        getSummary(id).catch(() => null),
      ]);
      const distinct = new Map(
        (summary?.variables ?? []).map((v) => [v.name, v.distinct] as const),
      );
      // The dataset's variable types, in the finder's words (the same 8
      // types as Define variables and Variable View); IDs, text and dates have none.
      const vars = meta.variables.flatMap((v): FinderVariable[] => {
        const answer = FINDER_ANSWER[kindOf(v)];
        return answer ? [{ name: v.name, answer, distinct: distinct.get(v.name) ?? null }] : [];
      });
      if (vars.length === 0) {
        prefillNote = "The active dataset has no variables the finder can use.";
        return;
      }
      chooseY = vars[0].name;
      chooseX = [];
      chooser = { vars, n: meta.n };
    } catch (e) {
      prefillNote = String(e);
    }
  }

  function applyChosen() {
    if (!chooser || !schema) return;
    const y = chooser.vars.find((v) => v.name === chooseY);
    if (!y) return;
    const xs = chooser.vars.filter((v) => chooseX.includes(v.name) && v.name !== chooseY);
    answers = answersFromVariables(answers, schema, y, xs);
    invalidate();
    const names = xs.map((v) => v.name).join(", ");
    prefillNote = xs.length
      ? `Types from ${y.name} (outcome) and ${names} (${xs.length === 1 ? "predictor" : "predictors"}). Review them before finding a test.`
      : `Types from ${y.name} (outcome), no predictor. Review them before finding a test.`;
    chooser = null;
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

  let detail = $state<FinderDefinition | null>(null);
  let detailLoading = $state(false);

  // Detail pages are loaded on demand; the catalog payload only carries the
  // wizard schema, titles and finder status.
  async function openDetail(name: string | null) {
    if (!name) return;
    detailName = name;
    detail = null;
    view = "detail";
    detailLoading = true;
    try {
      detail = await getFinderDefinition(name);
    } catch (e) {
      error = String(e);
    } finally {
      detailLoading = false;
    }
  }

  function conditional(): ConditionalOption[] | null {
    return matchResult?.conditional?.options ?? null;
  }

  async function request(refinement: string | null) {
    error = "";
    matchResult = null;
    finding = true;
    try {
      matchResult = await finderMatch(
        buildFinderPayload(objective, answers, refinement),
      );
    } catch (e) {
      error = String(e);
    } finally {
      finding = false;
    }
  }

  // Keeps the refinement chosen under "Refine Test Selection" (a changed answer
  // already clears it, in invalidate); one the new results no longer offer is dropped.
  async function find() {
    const keep = selectedOption;
    await request(keep || null);
    if (keep && !conditional()?.some((o) => o.label === keep)) {
      selectedOption = "";
      await request(null);
    }
  }

  async function chooseRefinement(label: string) {
    selectedOption = label;
    await request(label || null);
  }

  function openPowerCalculator() {
    currentPage.set("calculator");
  }

  function browseRelated(search: string) {
    catalogSearch.set(search);
    currentPage.set("test_catalog");
  }

  function back() {
    view = "finder";
    detailName = null;
    detail = null;
  }

  function runInAnalyze(testId: string | null) {
    if (!testId) return;
    finderContext.set(
      buildFinderDecision(objective, answers, selectedOption, testId),
    );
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
  <div class="sec sec-error" role="alert">{error}</div>
{/if}

{#if !catalog}
  <div class="sec sec-blue">Loading test catalog…</div>
{:else if view === "detail" && detail}
  <div class="detail-header">
    <button class="secondary" onclick={back}>← Back to finder</button>
    <h3>{detail.name}</h3>
  </div>

  <TestDetail
    {detail}
    checks={catalog.checks[detail.test_id ?? detail.name] ?? []}
    onRun={runInAnalyze}
  />
{:else if view === "detail"}
  <div class="detail-header">
    <button class="secondary" onclick={back}>← Back to finder</button>
  </div>
  <div class="sec sec-blue">
    {detailLoading ? "Loading test details…" : "Test details are unavailable."}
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
          <label for={"f-" + f}>{catalog.field_labels?.[f] ?? f}</label>
          <select id={"f-" + f} bind:value={answers[f]} onchange={invalidate}>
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
        <div class="prefill-row">
          <button class="secondary" onclick={prefillFromDataset}>
            Infer types from active dataset
          </button>
          {#if prefillNote}<span class="hint">{prefillNote}</span>{/if}
        </div>
        {#if chooser}
          <div class="sec sec-blue infer-chooser" role="group" aria-label="Choose variables">
            <p class="hint">Choose the variables to analyse; their types fill in the answers above.</p>
            <label for="f-infer-y">Outcome (Y)</label>
            <select id="f-infer-y" bind:value={chooseY}>
              {#each chooser.vars as v (v.name)}
                <option value={v.name}>{v.name} ({v.answer})</option>
              {/each}
            </select>
            <fieldset class="infer-x">
              <legend>Predictors / grouping (X), none or several</legend>
              {#each chooser.vars.filter((v) => v.name !== chooseY) as v (v.name)}
                <label class="radio-row">
                  <input type="checkbox" value={v.name} bind:group={chooseX} />
                  <span>{v.name} ({v.answer})</span>
                </label>
              {/each}
            </fieldset>
            <div class="prefill-row">
              <button onclick={applyChosen}>Use these variables</button>
              <button class="secondary" onclick={() => (chooser = null)}>Cancel</button>
            </div>
          </div>
        {/if}
      {/if}

      {#each activeHints as h (h)}
        <div class="sec sec-amber hint-note">{h}</div>
      {/each}

      {#if conditional()}
        <h3>3. Refine Test Selection (optional)</h3>
        <p class="hint">{matchResult!.conditional!.question}</p>
        <label class="radio-row">
          <input
            type="radio"
            name="cond"
            checked={selectedOption === ""}
            disabled={finding}
            onchange={() => chooseRefinement("")}
          />
          <span>All matches ({matchResult!.all_matches.length})</span>
        </label>
        {#each conditional()! as opt (opt.label)}
          <label class="radio-row">
            <input
              type="radio"
              name="cond"
              checked={selectedOption === opt.label}
              disabled={finding}
              onchange={() => chooseRefinement(opt.label)}
            />
            <span>{opt.label}</span>
          </label>
        {/each}
      {/if}

      <button onclick={find} style="margin-top: 14px" disabled={finding}>
        {finding ? "Finding…" : "Find My Test"}
      </button>
    </div>

    <div class="card" aria-live="polite">
      <h3>Results</h3>
      {#if matchResult === null}
        <div class="sec sec-blue">
          Results will appear here once you click "Find My Test".
        </div>
      {:else if matchResult.results.length === 0}
        <div class="sec sec-amber">
          No matching statistical test found. Try adjusting your selections.
        </div>
        {#each activeHints as h (h)}
          <div class="sec sec-blue hint-note">{h}</div>
        {/each}
      {:else}
        <div class="sec sec-teal">Ranked Recommendations:</div>
        {#if conditional()}
          <p class="hint">
            {selectedOption
              ? `Showing ${matchResult.matches.length} test(s) for “${selectedOption}” out of ${matchResult.all_matches.length} matches. Choose “All matches” to see the full ranked list.`
              : `Showing all ${matchResult.all_matches.length} matches, best first. Refine below if you want a narrower recommendation.`}
          </p>
        {/if}
        <div class="result-list">
          {#each matchResult.results as r (r.test_id)}
            <div class="result-item">
              <button
                class="secondary result-btn"
                onclick={() => openDetail(r.test_id)}
              >
                <span class="result-rank">{r.rank}.</span>
                {r.name}
                {#if r.requires_r}<span class="result-badge">R</span>{/if}
              </button>
              <div class="result-why">
                {#each r.reasons as reason}
                  <span class="why-item">✓ {reason}</span>
                {/each}
                {#each r.caveats as caveat}
                  <span class="caveat-item">⚠ {caveat}</span>
                {/each}
                <span class="guidance-item">◎ {r.guidance}</span>
              </div>
            </div>
          {/each}
        </div>
        <div class="result-actions">
          <button class="secondary" onclick={openPowerCalculator}>
            Plan sample size / power →
          </button>
          {#if objective === "Quality / SPC"}
            <button class="secondary" onclick={() => browseRelated("quality")}>
              Browse Quality / SPC tests →
            </button>
          {:else if objective === "Bayesian Inference"}
            <button class="secondary" onclick={() => browseRelated("bayesian")}>
              Browse Bayesian tests →
            </button>
          {/if}
        </div>
        <div class="sec sec-blue screen-prompt">
          <b>Screening:</b> Before running, verify the assumptions below on your
          loaded dataset (available under the
          <em>Assumptions &amp; Diagnostics</em> section).
        </div>
        {#each matchResult.matches as t (t)}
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
    grid-template-columns: minmax(320px, 620px) minmax(280px, 1fr);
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

  .infer-x {
    max-height: 220px;
    overflow-y: auto;
    border: 1px solid var(--border, rgba(255, 255, 255, 0.12));
    border-radius: 6px;
    padding: 6px 10px;
    margin: 8px 0 0;
  }
  .infer-x legend {
    font-size: 0.8rem;
    padding: 0 4px;
  }
  .prefill-row {
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
    margin-top: 10px;
  }

  .result-actions {
    display: flex;
    gap: 8px;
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

  .result-item {
    border: 1px solid var(--border-soft);
    border-radius: var(--radius);
    padding: 8px;
  }

  .result-btn {
    text-align: left;
    width: 100%;
  }

  .result-rank {
    color: var(--muted);
    font-variant-numeric: tabular-nums;
    margin-right: 4px;
  }

  .result-badge {
    display: inline-block;
    margin-left: 6px;
    padding: 1px 6px;
    border: 1px solid var(--border-soft);
    border-radius: 999px;
    font-size: 11px;
    color: var(--muted);
    vertical-align: middle;
  }

  .result-why {
    display: flex;
    flex-direction: column;
    gap: 2px;
    margin-top: 6px;
    font-size: 13px;
    color: var(--muted);
  }

  .why-item {
    color: var(--text);
    opacity: 0.85;
  }

  .caveat-item {
    color: var(--amber);
  }

  .guidance-item {
    color: var(--blue);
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
