<script lang="ts">
  import { onMount } from "svelte";
  import { getFinderCatalog } from "../api";
  import { currentPage, pendingTestId, catalogSearch } from "../stores";
  import type { FinderCatalog, FinderDefinition } from "../types";
  import RichText from "./RichText.svelte";

  let catalog = $state<FinderCatalog | null>(null);
  let error = $state("");
  let expanded = $state<Record<string, boolean>>({});
  let searchQuery = $state("");

  // ── View state ─────────────────────────────────────────────────────────
  let view = $state<"list" | "detail">("list");
  let detailName = $state<string | null>(null);

  const detail = $derived.by((): FinderDefinition | null => {
    const cat = catalog;
    if (!cat || !detailName) return null;
    return (
      cat.definitions.find((d) => d.name === detailName) ??
      cat.registry_details[detailName] ??
      null
    );
  });

  function openDetail(name: string | null) {
    if (!name) return;
    detailName = name;
    view = "detail";
  }

  function back() {
    view = "list";
    detailName = null;
  }

  function runInAnalyze(testId: string | null) {
    if (!testId) return;
    pendingTestId.set(testId);
    currentPage.set("analyze");
  }

  function toggle(main: string) {
    expanded[main] = !expanded[main];
  }

  /* ---- section colors: same palette as AnalyzePage ---- */
  const SECTION_COLORS: Record<
    string,
    { accent: string; bg: string; border: string }
  > = {
    "Data Preparation": {
      accent: "#14b8a6",
      bg: "rgba(20,184,166,0.06)",
      border: "rgba(20,184,166,0.25)",
    },
    "Explore & Describe": {
      accent: "#22c55e",
      bg: "rgba(34,197,94,0.06)",
      border: "rgba(34,197,94,0.25)",
    },
    "Assumptions & Diagnostics": {
      accent: "#f59e0b",
      bg: "rgba(245,158,11,0.06)",
      border: "rgba(245,158,11,0.25)",
    },
    "Compare Groups": {
      accent: "#3b82f6",
      bg: "rgba(59,130,246,0.06)",
      border: "rgba(59,130,246,0.25)",
    },
    "Association & Regression": {
      accent: "#10b981",
      bg: "rgba(16,185,129,0.06)",
      border: "rgba(16,185,129,0.25)",
    },
    "Reliability & Agreement": {
      accent: "#f43f5e",
      bg: "rgba(244,63,94,0.06)",
      border: "rgba(244,63,94,0.25)",
    },
    "Prediction & Accuracy": {
      accent: "#f97316",
      bg: "rgba(249,115,22,0.06)",
      border: "rgba(249,115,22,0.25)",
    },
    "Advanced / Specialized": {
      accent: "#6366f1",
      bg: "rgba(99,102,241,0.06)",
      border: "rgba(99,102,241,0.25)",
    },
    "Dimension Reduction": {
      accent: "#0ea5e9",
      bg: "rgba(14,165,233,0.06)",
      border: "rgba(14,165,233,0.25)",
    },
  };

  /* legacy compare-group cards share the Compare Groups color */
  const LEGACY_COLORS: Record<
    string,
    { accent: string; bg: string; border: string }
  > = {
    "One-sample": SECTION_COLORS["Compare Groups"],
    "Two-sample (Independent)": SECTION_COLORS["Compare Groups"],
    "Two-sample (Dependent/Paired)": SECTION_COLORS["Compare Groups"],
    "Multi-sample (Independent)": SECTION_COLORS["Compare Groups"],
    "Multi-sample (Dependent/Paired)": SECTION_COLORS["Compare Groups"],
    "Other Tests": {
      accent: "#888",
      bg: "rgba(136,136,136,0.06)",
      border: "rgba(136,136,136,0.25)",
    },
  };

  const COLORS = { ...SECTION_COLORS, ...LEGACY_COLORS };

  /* Card display order (workflow stage). */
  const CARD_ORDER: Record<string, number> = {
    "Assumptions & Diagnostics": 3,
    "One-sample": 41,
    "Two-sample (Independent)": 42,
    "Two-sample (Dependent/Paired)": 43,
    "Multi-sample (Independent)": 44,
    "Multi-sample (Dependent/Paired)": 45,
    "Association & Regression": 5,
    "Reliability & Agreement": 6,
    "Prediction & Accuracy": 7,
    "Advanced / Specialized": 8,
    "Dimension Reduction": 9,
    "Other Tests": 90,
  };

  interface TestItem {
    label: string;
    key: string;
  }

  /* ── Rearrangement rules (finder data is partially miscategorized) ── */

  /* Legacy cards folded into their workflow counterpart. */
  const MAIN_MERGE: Record<string, string> = {
    "Correlation & Association": "Association & Regression",
    "Regression & Prediction": "Association & Regression",
    "Survival Analysis": "Advanced / Specialized",
    "Trend / Time Series": "Advanced / Specialized",
    "Agreement / Reliability": "Reliability & Agreement",
    "Diagnostic Accuracy": "Prediction & Accuracy",
    "Structure Discovery": "Dimension Reduction",
    Diagnostics: "Assumptions & Diagnostics",
  };

  /* Legacy definitions moved to their correct (card, sub-heading). */
  const DEF_REDIRECT: Record<string, [string, string]> = {
    "Tolerance (Multicollinearity)": [
      "Assumptions & Diagnostics",
      "Multicollinearity",
    ],
    "DFBETAs (Influential Points)": ["Assumptions & Diagnostics", "Influence"],
    "Mauchly's Test of Sphericity": [
      "Assumptions & Diagnostics",
      "Other Diagnostics",
    ],
    "Robust Outlier Detection (MCD)": ["Assumptions & Diagnostics", "Outliers"],
    "Hosmer-Lemeshow Test": ["Association & Regression", "Model Diagnostics"],
    "Calibration Assessment": ["Association & Regression", "Model Diagnostics"],
  };

  /* Sub-heading for legacy tests inside a merged card. */
  const NAME_SUB: Record<string, string> = {
    "Cohen's Kappa (Agreement Analysis)": "Agreement",
    "Weighted Kappa": "Agreement",
    "Fleiss' Kappa": "Agreement",
    "Gwet's AC1": "Agreement",
    "Krippendorff's Alpha": "Agreement",
    "Bland-Altman Analysis": "Reliability",
    "Intraclass Correlation Coefficient (ICC)": "Reliability",
    "SEM & MDC (Measurement Error)": "Reliability",
    "Intra-Rater Reliability (Test-Retest)": "Reliability",
    "Sensitivity & Specificity Analysis": "Classification Metrics",
    "Likelihood Ratio Analysis": "Classification Metrics",
    "ROC Curve Analysis": "ROC Analysis",
  };

  /* Registry tests already covered by a legacy definition (skip the copy). */
  const REG_SKIP = new Set([
    "tolerance",
    "dfbetas",
    "mauchly_sphericity",
    "robust_outliers_mcd",
    "calibration",
    "non_inferiority",
    "mixed_anova",
    "permutation_test",
    "bootstrap_ci",
    "prediction_interval",
    "polynomial_regression",
    "sem_mdc",
    "intra_rater_reliability",
    "parametric_survival",
    "hierarchical_clustering",
    "discriminant_analysis",
  ]);

  const sections = $derived.by(() => {
    const map = new Map<
      string,
      { subs: { name: string; tests: TestItem[] }[]; totalCount: number }
    >();
    if (!catalog) return map;
    const q = searchQuery.trim().toLowerCase();
    const firstSeen = new Map<string, number>();

    const push = (main: string, sub: string | null, items: TestItem[]) => {
      const kept = q
        ? items.filter((i) => i.label.toLowerCase().includes(q))
        : items;
      if (kept.length === 0) return;
      let sec = map.get(main);
      if (!sec) {
        sec = { subs: [], totalCount: 0 };
        map.set(main, sec);
        firstSeen.set(main, firstSeen.size);
      }
      const name = sub ?? "";
      let group = sec.subs.find((s) => s.name === name);
      if (!group) {
        group = { name, tests: [] };
        sec.subs.push(group);
      }
      group.tests.push(...kept);
      group.tests.sort((a, b) => a.label.localeCompare(b.label));
      sec.totalCount += kept.length;
    };

    /* 1. Registry tests (workflow structure), minus copies of legacy defs. */
    for (const c of catalog.registry_categories ?? []) {
      push(
        c.main,
        c.sub,
        c.tests
          .filter((tid) => catalog.registry_details?.[tid] && !REG_SKIP.has(tid))
          .map((tid) => ({
            label: catalog.registry_titles?.[tid] ?? tid,
            key: tid,
          })),
      );
    }

    /* 2. Legacy definitions, merged/redirected into sensible cards. */
    for (const c of catalog.categories ?? []) {
      const merged = MAIN_MERGE[c.main];
      const targetMain = merged ?? c.main;
      for (const name of c.tests) {
        const redirect = DEF_REDIRECT[name];
        if (redirect) {
          push(redirect[0], redirect[1], [{ label: name, key: name }]);
        } else {
          const sub = NAME_SUB[name] ?? c.sub ?? (merged ? c.main : "");
          push(targetMain, sub, [{ label: name, key: name }]);
        }
      }
    }

    /* Order cards by workflow stage, then first appearance. */
    const ordered = new Map<
      string,
      { subs: { name: string; tests: TestItem[] }[]; totalCount: number }
    >();
    const mains = [...map.keys()].sort((a, b) => {
      const oa = CARD_ORDER[a] ?? 95;
      const ob = CARD_ORDER[b] ?? 95;
      return oa - ob || firstSeen.get(a)! - firstSeen.get(b)!;
    });
    for (const m of mains) ordered.set(m, map.get(m)!);
    return ordered;
  });

  const matchCount = $derived(
    [...sections.values()].reduce((n, s) => n + s.totalCount, 0),
  );

  onMount(async () => {
    const prefill = $catalogSearch;
    if (prefill) {
      searchQuery = prefill;
      catalogSearch.set("");
    }
    try {
      catalog = await getFinderCatalog();
      // All sections collapsed by default (search prefill keeps them open
      // via the derived sections logic).
      const m = new Set<string>();
      for (const c of catalog.categories ?? []) m.add(c.main);
      for (const c of catalog.registry_categories ?? []) m.add(c.main);
      const init: Record<string, boolean> = {};
      m.forEach((k) => {
        init[k] = false;
      });
      expanded = init;
    } catch (e) {
      error = String(e);
    }
  });
</script>

<h2>Test Catalog</h2>
<p class="hint">
  All statistical tests with detailed explanation pages. Click a test name to
  view its page.
</p>

{#if error}
  <div class="sec sec-error">{error}</div>
{/if}

{#if !catalog}
  <div class="sec sec-blue">Loading test catalog…</div>
{:else if view === "detail" && detail}
  <div class="detail-header">
    <button class="secondary" onclick={back}>← Back to catalog</button>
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
  <div class="catalog-search">
    <input
      type="search"
      placeholder="Search tests — e.g. Chi-square, ANOVA, Shapiro-Wilk…"
      bind:value={searchQuery}
      aria-label="Search tests"
    />
    <span class="catalog-search-count">
      {matchCount}
      {matchCount === 1 ? "test" : "tests"}
    </span>
  </div>

  <div class="workflow">
    {#each [...sections.entries()] as [main, sec]}
      {@const colors = COLORS[main] ?? {
        accent: "#888",
        bg: "rgba(136,136,136,0.06)",
        border: "rgba(136,136,136,0.25)",
      }}
      {@const isExpanded = searchQuery.trim() ? true : (expanded[main] ?? false)}

      <div
        class="wf-section"
        style="--accent: {colors.accent}; --bg: {colors.bg}; --border-c: {colors.border};"
      >
        <div
          class="wf-header"
          role="button"
          tabindex="0"
          aria-expanded={isExpanded}
          onclick={() => toggle(main)}
          onkeydown={(e) => {
            if (e.key === "Enter" || e.key === " ") {
              e.preventDefault();
              toggle(main);
            }
          }}
        >
          <div class="wf-badge" style="background: {colors.accent};"></div>
          <div class="wf-title-area">
            <span class="wf-title">{main}</span>
            <span class="wf-count"
              >{sec.totalCount} test{sec.totalCount !== 1 ? "s" : ""}</span
            >
          </div>
          <span class="wf-chevron" class:open={isExpanded}>▾</span>
        </div>

        {#if isExpanded}
          <div class="wf-body">
            {#each sec.subs as subGroup}
              <div class="wf-sub">
                {#if subGroup.name}
                  <h4 class="wf-sub-title">{subGroup.name}</h4>
                {/if}
                <div class="wf-test-grid">
                  {#each subGroup.tests as item (item.key)}
                    <button
                      class="wf-test-btn"
                      onclick={() => openDetail(item.key)}
                    >
                      {item.label}
                    </button>
                  {/each}
                </div>
              </div>
            {/each}
          </div>
        {/if}
      </div>
    {/each}
  </div>
{/if}

<style>
  .hint {
    color: var(--muted);
    font-size: 14px;
    margin-top: 4px;
  }

  .catalog-search {
    display: flex;
    align-items: center;
    gap: 12px;
    margin-bottom: 16px;
  }

  .catalog-search input {
    flex: 1;
    max-width: 420px;
    padding: 8px 12px;
    border: 1px solid var(--border-soft);
    border-radius: var(--radius);
    background: var(--card-bg);
    color: var(--text);
  }

  .catalog-search-count {
    font-size: 12px;
    color: var(--muted);
  }

  .workflow {
    display: flex;
    flex-direction: column;
    gap: 14px;
  }

  .wf-section {
    background: var(--bg);
    border: 1px solid var(--border-c);
    border-radius: var(--radius);
    overflow: hidden;
    border-left: 4px solid var(--accent);
    content-visibility: auto;
    contain-intrinsic-size: auto 240px;
  }

  .wf-header {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 14px 18px;
    cursor: pointer;
    user-select: none;
  }

  .wf-header:hover {
    background: rgba(255, 255, 255, 0.02);
  }

  .wf-badge {
    width: 12px;
    height: 12px;
    border-radius: 4px;
    flex-shrink: 0;
  }

  .wf-title-area {
    flex: 1;
    display: flex;
    align-items: baseline;
    gap: 10px;
    min-width: 0;
  }

  .wf-title {
    font-weight: 600;
    font-size: 15px;
    color: var(--text);
  }

  .wf-count {
    font-size: 12px;
    color: var(--muted);
  }

  .wf-chevron {
    font-size: 14px;
    color: var(--muted);
    transition: transform 0.2s;
  }

  .wf-chevron.open {
    transform: rotate(0deg);
  }

  .wf-body {
    padding: 0 18px 16px;
    border-top: 1px solid rgba(255, 255, 255, 0.04);
  }

  .wf-sub {
    margin-top: 12px;
  }

  .wf-sub:first-child {
    margin-top: 14px;
  }

  .wf-sub-title {
    font-size: 13px;
    font-weight: 600;
    color: var(--accent);
    margin: 0 0 8px;
    letter-spacing: 0.3px;
    text-transform: uppercase;
    opacity: 0.9;
  }

  .wf-test-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
    gap: 6px;
  }

  .wf-test-btn {
    text-align: left;
    padding: 8px 12px;
    background: rgba(255, 255, 255, 0.04);
    border: 1px solid var(--border-c);
    color: var(--text);
    border-radius: 6px;
    font-size: 13px;
    font-weight: 500;
    cursor: pointer;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .wf-test-btn:hover {
    background: rgba(62, 64, 78, 0.6);
    border-color: var(--accent);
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
