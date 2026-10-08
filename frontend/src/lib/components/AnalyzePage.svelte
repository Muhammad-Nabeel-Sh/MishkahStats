<script lang="ts">
  import { onMount, tick } from "svelte";
  import {
    getDatasets,
    getSyntax,
    getTests,
    getTestsGrouped,
    getWindow,
    rollbackDataset,
    runSql,
    sqlFunctions,
  } from "../api";
  import type { SyntaxEntry, SqlFunctionEntry } from "../api";
  import { activeDatasetId, currentPage, pendingTestId } from "../stores";
  import type { DatasetInfo, TestInfo } from "../types";
  import GenericDialog from "./dialogs/GenericDialog.svelte";
  import { trapFocus } from "../focus-trap";

  let tests = $state<TestInfo[]>([]);
  let groups = $state<{ main: string; sub: string | null; tests: string[] }[]>(
    [],
  );
  let datasets = $state<DatasetInfo[]>([]);
  let selectedTestId = $state<string | null>(null);
  let dialogOpen = $state(false);
  let noDatasetNotice = $state(false);
  let dialogEl = $state<HTMLDivElement | null>(null);
  let error = $state("");
  let expanded = $state<Record<string, boolean>>({});
  let searchQuery = $state("");

  // Preparation history (syntax log + undo)
  let prepHistory = $state<SyntaxEntry[]>([]);
  let historyOpen = $state(false);
  let historyError = $state("");
  let undoing = $state(false);

  async function loadHistory() {
    if (!$activeDatasetId) {
      prepHistory = [];
      return;
    }
    try {
      prepHistory = await getSyntax($activeDatasetId);
    } catch (e) {
      historyError = String(e);
    }
  }

  $effect(() => {
    $activeDatasetId;
    loadHistory();
    refreshPreview();
  });

  $effect(() => {
    if ($activeDatasetId) noDatasetNotice = false;
  });

  async function undoLast() {
    if (!$activeDatasetId) return;
    undoing = true;
    historyError = "";
    try {
      await rollbackDataset($activeDatasetId);
      await loadHistory();
    } catch (e) {
      historyError = String(e);
    } finally {
      undoing = false;
    }
  }

  // SQL console
  let sqlText = $state("");
  let sqlOpen = $state(false);
  let sqlExecuting = $state(false);
  let sqlResult = $state("");
  let sqlError = $state("");

  // Dataset preview after SQL / prep operations
  let previewHead = $state<{
    columns: string[];
    rows: (string | number | boolean | null)[][];
    total: number;
  } | null>(null);

  async function refreshPreview() {
    if (!$activeDatasetId) {
      previewHead = null;
      return;
    }
    try {
      const w = await getWindow($activeDatasetId, 10, 0);
      previewHead = {
        columns: w.columns,
        rows: w.rows.slice(0, 10),
        total: w.total,
      };
    } catch {
      previewHead = null;
    }
  }

  // SQL functions modal (static list)
  let funcsModalOpen = $state(false);
  let funcs = $state<SqlFunctionEntry[]>([]);
  let funcsLoading = $state(false);
  let funcsError = $state("");
  let funcsLoaded = $state(false);

  async function openFuncsModal() {
    funcsModalOpen = true;
    if (funcsLoaded || funcsLoading) return;
    funcsLoading = true;
    funcsError = "";
    try {
      const data = await sqlFunctions("", 1500);
      funcs = data.functions;
      funcsLoaded = true;
    } catch (e) {
      funcsError = String(e);
    } finally {
      funcsLoading = false;
    }
  }

  function closeFuncsModal() {
    funcsModalOpen = false;
  }

  const funcGrouped = $derived.by(() => {
    const groups: { type: string; names: string[] }[] = [];
    for (const t of ["scalar", "aggregate", "window"]) {
      const names = funcs.filter((f) => f.type === t).map((f) => f.name);
      if (names.length) groups.push({ type: t, names });
    }
    return groups;
  });

  const SQL_EXAMPLES: { title: string; sql: string }[] = [
    {
      title: "Filter rows",
      sql: "SELECT * FROM {src} WHERE age >= 18",
    },
    {
      title: "Compute a new column",
      sql: "SELECT *, ROUND(x * 100.0 / SUM(x) OVER (), 2) AS pct FROM {src}",
    },
    {
      title: "Aggregate by group",
      sql: "SELECT group, COUNT(*) AS n, AVG(score) AS mean, MIN(score), MAX(score) FROM {src} GROUP BY group",
    },
    {
      title: "Recode with CASE",
      sql: "SELECT *, CASE WHEN x > 10 THEN 'high' ELSE 'low' END AS band FROM {src}",
    },
    {
      title: "Rank within a group (window)",
      sql: "SELECT *, RANK() OVER (PARTITION BY group ORDER BY score DESC) AS pos FROM {src}",
    },
    {
      title: "Correlation between two columns",
      sql: "SELECT corr(x, y) AS r FROM {src}",
    },
    {
      title: "String / date helpers",
      sql: "SELECT id, UPPER(name) AS upper_name, LENGTH(name) AS l, DATE_PART('year', date) AS year FROM {src}",
    },
    {
      title: "Group statistics joined back (CTE)",
      sql: "WITH grp AS (SELECT group, AVG(x) AS m FROM {src} GROUP BY group) SELECT s.*, grp.m FROM {src} s JOIN grp USING (group)",
    },
  ];

  async function executeSql() {
    if (!$activeDatasetId || !sqlText.trim()) return;
    sqlExecuting = true;
    sqlResult = "";
    sqlError = "";
    try {
      const meta = await runSql($activeDatasetId, sqlText);
      sqlResult = `Executed — dataset now has ${meta.n.toLocaleString()} rows and ${
        meta.variables.length
      } variables.`;
      sqlText = "";
      await loadHistory();
      await refreshPreview();
    } catch (e) {
      sqlError = String(e);
    } finally {
      sqlExecuting = false;
    }
  }

  function openDialog(testId: string) {
    selectedTestId = testId;
    if (!$activeDatasetId) {
      // No dataset -> tell the user instead of silently ignoring the click.
      pendingTestId.set(testId);
      noDatasetNotice = true;
      return;
    }
    pendingTestId.set(null);
    noDatasetNotice = false;
    dialogOpen = true;
  }

  function dismissNoDatasetNotice() {
    noDatasetNotice = false;
    pendingTestId.set(null);
  }

  function goToDataPage() {
    // pendingTestId is reactivated on Analyze mount once a dataset exists.
    currentPage.set("data");
  }

  function closeDialog() {
    dialogOpen = false;
    selectedTestId = null;
  }

  // Reliable Escape for both modals: a capture-phase window listener fires
  // even when focus is inside the dialog and keystrokes are not re-targeted
  // to the (non-focusable) backdrop. Focus moves into the dialog on open.
  $effect(() => {
    if (!dialogOpen && !funcsModalOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      if (dialogOpen) closeDialog();
      else if (funcsModalOpen) closeFuncsModal();
    };
    window.addEventListener("keydown", onKey, true);
    return () => window.removeEventListener("keydown", onKey, true);
  });

  $effect(() => {
    if (dialogOpen) {
      tick().then(() => dialogEl?.focus());
    }
  });

  onMount(async () => {
    try {
      [tests, groups, datasets] = await Promise.all([
        getTests(),
        getTestsGrouped(),
        getDatasets(),
      ]);
      if ($activeDatasetId == null && datasets.length > 0) {
        $activeDatasetId = datasets[0].id;
      }
      // All sections collapsed by default for minimal DOM cost.
      const m = new Set(groups.map((g) => g.main));
      const init: Record<string, boolean> = {};
      m.forEach((k) => {
        init[k] = false;
      });
      expanded = init;
      const pending = $pendingTestId;
      if (pending && tests.some((t) => t.id === pending)) {
        openDialog(pending);
      }
      pendingTestId.set(null);
    } catch (e) {
      error = String(e);
    }
  });

  const testById = $derived(new Map(tests.map((t) => [t.id, t])));

  function toggle(main: string) {
    expanded[main] = !expanded[main];
  }

  /* ---- workflow section colors ---- */
  const SECTION_COLORS: Record<
    string,
    { accent: string; bg: string; border: string; tag: string }
  > = {
    "Data Preparation": {
      accent: "#14b8a6",
      bg: "rgba(20,184,166,0.06)",
      border: "rgba(20,184,166,0.25)",
      tag: "teal",
    },
    "Explore & Describe": {
      accent: "#22c55e",
      bg: "rgba(34,197,94,0.06)",
      border: "rgba(34,197,94,0.25)",
      tag: "green",
    },
    "Tabulation": {
      accent: "#0891b2",
      bg: "rgba(8,145,178,0.06)",
      border: "rgba(8,145,178,0.25)",
      tag: "cyan",
    },
    "Assumptions & Diagnostics": {
      accent: "#f59e0b",
      bg: "rgba(245,158,11,0.06)",
      border: "rgba(245,158,11,0.25)",
      tag: "amber",
    },
    "Compare Groups": {
      accent: "#3b82f6",
      bg: "rgba(59,130,246,0.06)",
      border: "rgba(59,130,246,0.25)",
      tag: "blue",
    },
    "Association & Regression": {
      accent: "#10b981",
      bg: "rgba(16,185,129,0.06)",
      border: "rgba(16,185,129,0.25)",
      tag: "emerald",
    },
    "Reliability & Agreement": {
      accent: "#f43f5e",
      bg: "rgba(244,63,94,0.06)",
      border: "rgba(244,63,94,0.25)",
      tag: "rose",
    },
    "Prediction & Accuracy": {
      accent: "#f97316",
      bg: "rgba(249,115,22,0.06)",
      border: "rgba(249,115,22,0.25)",
      tag: "orange",
    },
    "Evidence Synthesis": {
      accent: "#a855f7",
      bg: "rgba(168,85,247,0.06)",
      border: "rgba(168,85,247,0.25)",
      tag: "purple",
    },
    "Reporting": {
      accent: "#0d9488",
      bg: "rgba(13,148,136,0.06)",
      border: "rgba(13,148,136,0.25)",
      tag: "teal",
    },
    "Mixed Models": {
      accent: "#7c3aed",
      bg: "rgba(124,58,237,0.06)",
      border: "rgba(124,58,237,0.25)",
      tag: "violet",
    },
    "Psychometrics": {
      accent: "#d946ef",
      bg: "rgba(217,70,239,0.06)",
      border: "rgba(217,70,239,0.25)",
      tag: "fuchsia",
    },
    "Causal Inference": {
      accent: "#0ea5e9",
      bg: "rgba(14,165,233,0.06)",
      border: "rgba(14,165,233,0.25)",
      tag: "sky",
    },
    "Advanced / Specialized": {
      accent: "#6366f1",
      bg: "rgba(99,102,241,0.06)",
      border: "rgba(99,102,241,0.25)",
      tag: "indigo",
    },
    "Dimension Reduction": {
      accent: "#0ea5e9",
      bg: "rgba(14,165,233,0.06)",
      border: "rgba(14,165,233,0.25)",
      tag: "sky",
    },
  };

  /* step numbers */
  const STEP_NUM: Record<string, number> = {
    "Data Preparation": 1,
    "Explore & Describe": 2,
    "Assumptions & Diagnostics": 3,
    "Compare Groups": 4,
    "Association & Regression": 5,
    "Reliability & Agreement": 6,
    "Prediction & Accuracy": 7,
    "Advanced / Specialized": 8,
    "Dimension Reduction": 9,
  };

  /* stub descriptions */
  const STUB_DESC: Record<string, string> = {};

  /* group the flat groups list by main to detect sub-categories */
  const sections = $derived.by(() => {
    const q = searchQuery.trim().toLowerCase();
    const map = new Map<
      string,
      { subs: { name: string; tests: string[] }[]; totalCount: number }
    >();
    for (const g of groups) {
      const tests = q
        ? g.tests.filter((tid) =>
            (testById.get(tid)?.name ?? tid).toLowerCase().includes(q),
          )
        : g.tests;
      if (tests.length === 0) continue;
      if (!map.has(g.main)) map.set(g.main, { subs: [], totalCount: 0 });
      const sec = map.get(g.main)!;
      sec.subs.push({ name: g.sub ?? "", tests });
      sec.totalCount += tests.length;
    }
    return map;
  });

  const matchCount = $derived(
    searchQuery.trim()
      ? [...sections.values()].reduce((n, s) => n + s.totalCount, 0)
      : tests.length,
  );
</script>

<h2>Statistical Workflow</h2>
{#if error}
  <div class="sec sec-error">{error}</div>
{/if}

<div class="analyze-search">
  <input
    type="search"
    placeholder="Search tests — e.g. Chi-square, ANOVA, Shapiro-Wilk…"
    bind:value={searchQuery}
    aria-label="Search tests"
  />
  <span class="analyze-search-count">
    {matchCount}
    {matchCount === 1 ? "test" : "tests"}
  </span>
</div>

{#if noDatasetNotice}
  <div class="no-dataset-notice" role="alert">
    <span>
      Select a dataset on the Data page first — analyses need a loaded dataset.
    </span>
    <button class="btn-sm" onclick={goToDataPage}>Go to Data page</button>
    <button class="btn-sm ghost" onclick={dismissNoDatasetNotice}
      >Dismiss</button
    >
  </div>
{/if}

<div class="workflow">
  {#each [...sections.entries()] as [main, sec]}
    {@const colors = SECTION_COLORS[main] ?? {
      accent: "#888",
      bg: "rgba(136,136,136,0.06)",
      border: "rgba(136,136,136,0.25)",
      tag: "",
    }}
    {@const step = STEP_NUM[main] ?? 0}
    {@const isStub = sec.totalCount === 0}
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
        <div class="wf-badge" style="background: {colors.accent};">
          {step || ""}
        </div>
        <div class="wf-title-area">
          <span class="wf-title">{main}</span>
          {#if isStub}
            <span class="wf-stub-tag">Coming Soon</span>
          {:else}
            <span class="wf-count"
              >{sec.totalCount} test{sec.totalCount !== 1 ? "s" : ""}</span
            >
          {/if}
        </div>
        <span class="wf-chevron" class:open={isExpanded}>▾</span>
      </div>

      {#if isExpanded}
        <div class="wf-body">
          {#if main === "Data Preparation"}
            <details class="dataset-preview" open>
              <summary>
                Dataset preview
                {#if previewHead}
                  <span class="hint"
                    >({previewHead.rows.length} of {previewHead.total} rows)</span
                  >
                {/if}
              </summary>
              {#if previewHead}
                <div class="preview-table-wrap">
                  <table class="preview-table">
                    <thead>
                      <tr>
                        {#each previewHead.columns as c (c)}
                          <th>{c}</th>
                        {/each}
                      </tr>
                    </thead>
                    <tbody>
                      {#each previewHead.rows as row, i (i)}
                        <tr>
                          {#each row as cell, j (j)}
                            <td>{cell == null ? "∅" : String(cell)}</td>
                          {/each}
                        </tr>
                      {/each}
                    </tbody>
                  </table>
                </div>
              {:else}
                <p class="hint">No dataset selected.</p>
              {/if}
            </details>

            <details class="prep-history" bind:open={historyOpen}>
              <summary>Preparation history ({prepHistory.length})</summary>
              {#if historyError}
                <div class="sec sec-error">{historyError}</div>
              {/if}
              {#if prepHistory.length === 0}
                <p class="hint">No preparation steps yet.</p>
              {:else}
                <button class="secondary" onclick={undoLast} disabled={undoing}>
                  {undoing ? "Undoing…" : "Undo last prep"}
                </button>
                <ul class="prep-history-list">
                  {#each prepHistory.slice().reverse() as h, i (i)}
                    <li>
                      <code>{h.syntax}</code>
                      <span class="hint"
                        >{h.ts.replace("T", " ").slice(0, 19)}</span
                      >
                    </li>
                  {/each}
                </ul>
              {/if}
            </details>

            <details class="sql-console" bind:open={sqlOpen}>
              <summary>
                <span>SQL console</span>
                <button
                  class="sql-help"
                  title="Available SQL functions"
                  aria-label="Available SQL functions"
                  onclick={(e) => {
                    e.preventDefault();
                    e.stopPropagation();
                    openFuncsModal();
                  }}
                >
                  ?
                </button>
              </summary>
              <p class="hint">
                Active dataset: <code>{$activeDatasetId ?? "none"}</code>. Write
                one <code>SELECT</code> (or <code>WITH … SELECT</code>)
                statement; its result replaces this dataset. Reference it by its
                name (e.g.
                <code>SELECT * FROM anscombe WHERE age &gt;= 18</code>) or as
                <code>{"{src}"}</code>. Other datasets can be joined by their
                id. A checkpoint is saved before execution, so "Undo last prep"
                can roll it back.
              </p>
              <textarea
                class="sql-textarea"
                rows="5"
                spellcheck="false"
                placeholder={"SELECT * FROM anscombe WHERE ..."}
                bind:value={sqlText}
              ></textarea>
              {#if sqlError}
                <div class="sec sec-error" style="margin-top: 8px">
                  {sqlError}
                </div>
              {/if}
              {#if sqlResult}
                <div class="sec sec-green" style="margin-top: 8px">
                  {sqlResult}
                </div>
              {/if}
              <div style="margin-top: 8px">
                <button
                  onclick={executeSql}
                  disabled={sqlExecuting || !sqlText.trim()}
                >
                  {sqlExecuting ? "Executing…" : "Execute"}
                </button>
              </div>
            </details>
          {/if}
          {#if isStub}
            <div class="wf-stub-card">
              <div class="wf-stub-icon"></div>
              <p>{STUB_DESC[main] ?? "This module is under development."}</p>
            </div>
          {:else}
            {#each sec.subs as subGroup}
              {#if subGroup.tests.length > 0}
                <div class="wf-sub">
                  {#if subGroup.name}
                    <h4 class="wf-sub-title">{subGroup.name}</h4>
                  {/if}
                  <div class="wf-test-grid">
                    {#each subGroup.tests as tid (tid)}
                      {#if testById.get(tid)}
                        <button
                          class="wf-test-btn"
                          class:selected={selectedTestId === tid}
                          onclick={() => openDialog(tid)}
                        >
                          {testById.get(tid)!.name}
                        </button>
                      {/if}
                    {/each}
                  </div>
                </div>
              {/if}
            {/each}
          {/if}
        </div>
      {/if}
    </div>
  {/each}
</div>

{#if dialogOpen && selectedTestId && $activeDatasetId}
  <!-- svelte-ignore a11y_click_events_have_key_events a11y_no_static_element_interactions -->
  <div class="dialog-backdrop" onclick={closeDialog}>
    <div
      bind:this={dialogEl}
      class="dialog-modal"
      role="dialog"
      aria-modal="true"
      aria-label={tests.find((t) => t.id === selectedTestId)?.name ??
        "Test configuration"}
      tabindex="-1"
      onclick={(e) => e.stopPropagation()}
      use:trapFocus
    >
      <div class="dialog-header">
        <h3>
          {tests.find((t) => t.id === selectedTestId)?.name ?? "Configure test"}
        </h3>
        <button class="dialog-close" onclick={closeDialog} title="Close (Esc)"
          >✕</button
        >
      </div>
      <div class="dialog-body">
        {#if tests.find((t) => t.id === selectedTestId)?.spec}
          <GenericDialog
            test={tests.find((t) => t.id === selectedTestId)!}
            datasetId={$activeDatasetId}
            onPrepApplied={refreshPreview}
          />
        {:else}
          <div class="sec sec-blue">
            Dialog for "{selectedTestId}" lands in a later phase.
          </div>
        {/if}
      </div>
    </div>
  </div>
{/if}

{#if funcsModalOpen}
  <!-- svelte-ignore a11y_click_events_have_key_events a11y_no_static_element_interactions -->
  <div class="dialog-backdrop" onclick={closeFuncsModal}>
    <div
      class="dialog-modal"
      role="dialog"
      aria-modal="true"
      aria-label="Available SQL functions"
      tabindex="-1"
      onclick={(e) => e.stopPropagation()}
      use:trapFocus
    >
      <div class="dialog-header">
        <h3>Available SQL functions</h3>
        <button
          class="dialog-close"
          onclick={closeFuncsModal}
          title="Close (Esc)">✕</button
        >
      </div>
      <div class="dialog-body">
        {#if funcsLoading}
          <p class="hint">Loading functions…</p>
        {:else if funcsError}
          <div class="sec sec-error">{funcsError}</div>
        {:else if funcs.length === 0}
          <p class="hint">No functions available.</p>
        {:else}
          <p class="hint">
            {funcs.length} functions available in SELECT statements ({"{src}"}
            is the active dataset).
          </p>
          <div class="sql-examples">
            <h4 class="func-group-title">Examples</h4>
            {#each SQL_EXAMPLES as ex (ex.title)}
              <div class="sql-example">
                <span class="sql-example-title">{ex.title}</span>
                <pre><code>{ex.sql}</code></pre>
              </div>
            {/each}
          </div>
          <div class="func-list">
            {#each funcGrouped as g (g.type)}
              <h4 class="func-group-title">{g.type}</h4>
              <ul>
                {#each g.names as name (g.type + ":" + name)}
                  <li><code>{name}</code></li>
                {/each}
              </ul>
            {/each}
          </div>
        {/if}
      </div>
    </div>
  </div>
{/if}

<style>
  .analyze-search {
    display: flex;
    align-items: center;
    gap: 10px;
    margin-bottom: 14px;
  }

  .analyze-search input {
    flex: 1;
    max-width: 420px;
    padding: 6px 10px;
    border: 1px solid var(--border-c);
    border-left: 4px solid #ffffff;
    background: rgba(82, 76, 66, 0.08);
    border-radius: var(--radius);
  }

  .analyze-search-count {
    font-size: 12px;
    color: var(--muted);
  }

  .no-dataset-notice {
    display: flex;
    align-items: center;
    gap: 12px;
    flex-wrap: wrap;
    padding: 12px 16px;
    margin-bottom: 14px;
    border: 1px solid var(--border-c);
    border-left: 4px solid #f59e0b;
    background: rgba(245, 158, 11, 0.08);
    border-radius: var(--radius);
    font-size: 14px;
  }

  .no-dataset-notice span {
    flex: 1;
    min-width: 220px;
  }

  .no-dataset-notice .btn-sm {
    padding: 6px 14px;
    border-radius: 6px;
    border: 1px solid var(--border-c);
    cursor: pointer;
    font-size: 13px;
    color: var(--text);
    background: var(--card);
    transition: background 0.15s;
  }

  .no-dataset-notice .btn-sm:hover {
    background: rgba(255, 255, 255, 0.06);
  }

  .no-dataset-notice .btn-sm.ghost {
    background: transparent;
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
    width: 30px;
    height: 30px;
    border-radius: 8px;
    display: flex;
    align-items: center;
    justify-content: center;
    font-weight: 700;
    font-size: 14px;
    color: #fff;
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

  .wf-stub-tag {
    font-size: 11px;
    color: var(--accent);
    background: rgba(255, 255, 255, 0.05);
    border: 1px solid var(--border-c);
    padding: 1px 8px;
    border-radius: 10px;
    font-weight: 600;
    letter-spacing: 0.3px;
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

  .prep-history {
    margin: 14px 0 6px;
    border: 1px solid var(--border-soft);
    border-radius: 8px;
    padding: 8px 12px;
    background: rgba(8, 145, 178, 0.05);
  }

  .prep-history summary {
    cursor: pointer;
    font-weight: 600;
    font-size: 13px;
  }

  .prep-history .secondary {
    margin: 8px 0;
  }

  .prep-history-list {
    margin: 6px 0 2px;
    padding-left: 18px;
    max-height: 200px;
    overflow-y: auto;
  }

  .prep-history-list li {
    margin: 4px 0;
    display: flex;
    gap: 10px;
    align-items: baseline;
    flex-wrap: wrap;
  }

  .prep-history-list code {
    font-size: 12px;
  }

  .dataset-preview {
    margin: 6px 0 4px;
    border: 1px solid var(--border-soft);
    border-radius: 8px;
    padding: 8px 12px;
    background: rgba(139, 92, 246, 0.05);
  }

  .dataset-preview summary {
    cursor: pointer;
    font-weight: 600;
    font-size: 13px;
  }

  .preview-table-wrap {
    margin-top: 8px;
    max-height: 300px;
    overflow: auto;
    border: 1px solid var(--border-soft);
    border-radius: 6px;
  }

  .preview-table {
    width: 100%;
    border-collapse: collapse;
    font-size: 12px;
  }

  .preview-table th,
  .preview-table td {
    text-align: left;
    padding: 5px 10px;
    border-bottom: 1px solid rgba(255, 255, 255, 0.05);
    white-space: nowrap;
    max-width: 260px;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .preview-table thead th {
    position: sticky;
    top: 0;
    background: var(--bg);
    color: var(--accent);
    font-weight: 600;
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.4px;
    z-index: 1;
  }

  .sql-console {
    margin: 8px 0 6px;
    border: 1px solid var(--border-soft);
    border-radius: 8px;
    padding: 8px 12px;
    background: rgba(8, 145, 178, 0.08);
  }

  .sql-console summary {
    cursor: pointer;
    font-weight: 600;
    font-size: 13px;
    display: flex;
    align-items: center;
  }

  .sql-textarea {
    width: 100%;
    margin-top: 8px;
    font-family: var(--font-mono);
    font-size: 13px;
    line-height: 1.5;
    background: rgba(0, 0, 0, 0.3);
    color: #e8e8e8;
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 10px 12px;
    resize: vertical;
    min-height: 96px;
  }

  .sql-help {
    background: rgba(255, 255, 255, 0.06);
    border: 1px solid var(--border);
    border-radius: 50%;
    width: 18px;
    height: 18px;
    line-height: 1;
    font-size: 11px;
    font-weight: 700;
    color: #c8c8c8;
    cursor: pointer;
    padding: 0;
    margin-left: 8px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
  }

  .sql-help:hover {
    color: #fff;
    border-color: var(--accent);
  }

  .sql-examples {
    margin: 8px 0 2px;
    padding-bottom: 4px;
    border-bottom: 1px dashed var(--border-soft);
  }

  .sql-example {
    margin: 6px 0;
  }

  .sql-example-title {
    display: block;
    font-size: 11.5px;
    font-weight: 600;
    color: #c8c8c8;
    margin-bottom: 3px;
  }

  .sql-example pre {
    margin: 0;
    background: rgba(0, 0, 0, 0.35);
    border: 1px solid var(--border-soft);
    border-radius: 6px;
    padding: 6px 10px;
    overflow-x: auto;
  }

  .sql-example pre code {
    font-size: 11.5px;
    line-height: 1.45;
    color: #b8e6ff;
    font-family: var(--font-mono);
  }

  .func-list {
    max-height: 55vh;
    overflow-y: auto;
    padding: 4px 2px 6px;
  }

  .func-group-title {
    margin: 12px 0 4px;
    font-size: 12px;
    text-transform: uppercase;
    letter-spacing: 0.5px;
    color: var(--accent);
    opacity: 0.9;
  }

  .func-list ul {
    margin: 0;
    padding-left: 18px;
    columns: 3;
    column-gap: 18px;
    font-size: 12.5px;
  }

  .func-list li {
    margin: 1px 0;
    break-inside: avoid;
  }

  .func-list code {
    font-size: 12px;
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

  .wf-test-btn.selected {
    border-color: var(--accent);
    background: rgba(255, 75, 75, 0.1);
    color: var(--text);
  }

  /* stub cards */
  .wf-stub-card {
    margin-top: 14px;
    padding: 28px 24px;
    background: rgba(255, 255, 255, 0.02);
    border: 1px dashed var(--border-c);
    border-radius: 8px;
    text-align: center;
    opacity: 0.85;
  }

  .wf-stub-icon {
    font-size: 32px;
    margin-bottom: 8px;
  }

  .wf-stub-card p {
    color: var(--muted);
    font-size: 14px;
    margin: 0;
    max-width: 400px;
    margin-inline: auto;
  }

  .dialog-backdrop {
    position: fixed;
    inset: 0;
    z-index: 1000;
    background: rgba(0, 0, 0, 0.55);
    -webkit-backdrop-filter: blur(10px);
    backdrop-filter: blur(10px);
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 24px;
  }

  .dialog-modal {
    background: rgba(38, 39, 48, 0.22);
    -webkit-backdrop-filter: blur(20px) saturate(140%);
    backdrop-filter: blur(20px) saturate(140%);
    border: 1px solid rgba(255, 255, 255, 0.1);
    border-radius: 14px;
    min-width: 620px;
    max-width: min(950px, 92vw);
    max-height: 88vh;
    overflow-y: auto;
    box-shadow: 0 18px 60px rgba(0, 0, 0, 0.55);
    outline: none;
  }

  .dialog-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 18px 22px 0;
  }

  .dialog-header h3 {
    margin: 0;
    font-size: 1.1rem;
  }

  .dialog-close {
    background: transparent;
    border: 1px solid rgba(255, 255, 255, 0.1);
    color: var(--muted);
    font-size: 16px;
    cursor: pointer;
    padding: 4px 10px;
    border-radius: 8px;
    line-height: 1;
    transition:
      background 0.15s,
      color 0.15s;
  }

  .dialog-close:hover {
    background: rgba(255, 255, 255, 0.08);
    color: var(--text);
  }

  .dialog-body {
    padding: 16px 22px 22px;
  }

  .dialog-body :global(.card) {
    background: transparent;
    border: none;
    padding: 0;
    margin-bottom: 0;
    box-shadow: none;
    backdrop-filter: none;
  }
</style>
