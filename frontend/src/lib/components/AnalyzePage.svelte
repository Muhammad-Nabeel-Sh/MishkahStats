<script lang="ts">
  import { onMount } from "svelte";
  import { getDatasets, getTests, getTestsGrouped } from "../api";
  import { activeDatasetId, pendingTestId } from "../stores";
  import type { DatasetInfo, TestInfo } from "../types";
  import GenericDialog from "./dialogs/GenericDialog.svelte";

  let tests = $state<TestInfo[]>([]);
  let groups = $state<{ main: string; sub: string | null; tests: string[] }[]>(
    [],
  );
  let datasets = $state<DatasetInfo[]>([]);
  let selectedTestId = $state<string | null>(null);
  let dialogOpen = $state(false);
  let error = $state("");
  let expanded = $state<Record<string, boolean>>({});

  function openDialog(testId: string) {
    selectedTestId = testId;
    dialogOpen = true;
  }

  function closeDialog() {
    dialogOpen = false;
    selectedTestId = null;
  }

  function handleKeydown(e: KeyboardEvent) {
    if (e.key === "Escape" && dialogOpen) {
      closeDialog();
    }
  }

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
      // Expand all sections by default
      const m = new Set(groups.map((g) => g.main));
      const init: Record<string, boolean> = {};
      m.forEach((k) => (init[k] = true));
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
      accent: "#0891b2",
      bg: "rgba(8,145,178,0.06)",
      border: "rgba(8,145,178,0.25)",
      tag: "cyan",
    },
    "Explore & Describe": {
      accent: "#8b5cf6",
      bg: "rgba(139,92,246,0.06)",
      border: "rgba(139,92,246,0.25)",
      tag: "violet",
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

  /* icons (simple emoji for now) */
  const STEP_ICON: Record<string, string> = {};

  /* stub descriptions */
  const STUB_DESC: Record<string, string> = {
    "Data Preparation":
      "Import, clean, transform, and recode your data before analysis.",
    "Explore & Describe":
      "Descriptive statistics, frequency tables, and exploratory visualizations.",
  };

  /* group the flat groups list by main to detect sub-categories */
  const sections = $derived.by(() => {
    const map = new Map<
      string,
      { subs: { name: string; tests: string[] }[]; totalCount: number }
    >();
    for (const g of groups) {
      if (!map.has(g.main)) map.set(g.main, { subs: [], totalCount: 0 });
      const sec = map.get(g.main)!;
      sec.subs.push({ name: g.sub ?? "", tests: g.tests });
      sec.totalCount += g.tests.length;
    }
    return map;
  });
</script>

<h2>Statistical Workflow</h2>
{#if error}
  <div class="sec sec-error">{error}</div>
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
    {@const isExpanded = expanded[main] ?? true}

    <div
      class="wf-section"
      style="--accent: {colors.accent}; --bg: {colors.bg}; --border-c: {colors.border};"
    >
      <!-- svelte-ignore a11y_click_events_have_key_events -->
      <!-- svelte-ignore a11y_no_static_element_interactions -->
      <div class="wf-header" onclick={() => toggle(main)}>
        <div class="wf-badge" style="background: {colors.accent};">
          {step || ""}
        </div>
        <div class="wf-title-area">
          <span class="wf-title">{STEP_ICON[main] ?? ""} {main}</span>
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
          {#if isStub}
            <div class="wf-stub-card">
              <div class="wf-stub-icon">{STEP_ICON[main] ?? "🔧"}</div>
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
  <div class="dialog-backdrop" onclick={closeDialog} onkeydown={handleKeydown}>
    <div
      class="dialog-modal"
      role="dialog"
      aria-modal="true"
      aria-label={tests.find((t) => t.id === selectedTestId)?.name ??
        "Test configuration"}
      tabindex="-1"
      onclick={(e) => e.stopPropagation()}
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

<style>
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
  }

  .wf-header {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 14px 18px;
    cursor: pointer;
    user-select: none;
    transition: background 0.15s;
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
    background: rgba(38, 39, 48, 0.5);
    border: 1px solid rgba(255, 255, 255, 0.08);
    color: var(--text);
    border-radius: 6px;
    font-size: 13px;
    font-weight: 500;
    cursor: pointer;
    transition:
      border-color 0.15s,
      background 0.15s;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    -webkit-backdrop-filter: blur(8px);
    backdrop-filter: blur(8px);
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
    opacity: 0.7;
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
