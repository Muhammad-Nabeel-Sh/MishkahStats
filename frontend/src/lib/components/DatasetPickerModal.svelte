<script lang="ts">
  import { onMount } from "svelte";
  import {
    activeDatasetId,
    currentPage,
    datasetPicked,
    datasetPickerFocus,
    datasetPickerOpen,
    closeDatasetPicker,
    pendingTestId,
  } from "../stores";
  import { getDatasets, getTests } from "../api";
  import type { DatasetInfo, TestInfo } from "../types";

  let datasets = $state<DatasetInfo[]>([]);
  let tests = $state<TestInfo[]>([]);
  let query = $state("");
  let domainFilter = $state("");
  let error = $state("");
  // Bundled examples and the user's own data (imports, saved tables) are
  // listed apart: the examples come with domains and the tests they suit.
  let section = $state<"examples" | "yours">("examples");
  const examples = $derived(datasets.filter((d) => d.source === "builtin"));
  const yours = $derived(datasets.filter((d) => d.source !== "builtin"));

  const testName = $derived.by(() => {
    const m = new Map<string, string>();
    for (const t of tests) m.set(t.id, t.name);
    return m;
  });

  const domains = $derived(
    Array.from(new Set(examples.map((d) => d.domain).filter(Boolean))).sort() as string[],
  );

  const visible = $derived.by(() => {
    const q = query.trim().toLowerCase();
    const inSection = section === "examples" ? examples : yours;
    let list = inSection.filter((d) => {
      if (section === "examples" && domainFilter && d.domain !== domainFilter) return false;
      if (!q) return true;
      const hay = `${d.label} ${d.description ?? ""} ${d.domain ?? ""} ${(d.tags ?? []).join(" ")} ${(d.recommended_for ?? [])
        .map((id) => testName.get(id) ?? id)
        .join(" ")}`.toLowerCase();
      return hay.includes(q);
    });
    const focus = $datasetPickerFocus;
    if (focus) {
      list = [...list].sort((a, b) => {
        const af = (a.recommended_for ?? []).includes(focus) ? 0 : 1;
        const bf = (b.recommended_for ?? []).includes(focus) ? 0 : 1;
        return af - bf;
      });
    }
    return list;
  });

  async function load() {
    error = "";
    try {
      const [ds, ts] = await Promise.all([
        getDatasets(),
        tests.length ? Promise.resolve(tests) : getTests(),
      ]);
      datasets = ds;
      tests = ts;
      // Open on the section that holds the dataset in use.
      const active = ds.find((d) => d.id === $activeDatasetId);
      section = active && active.source !== "builtin" && !$datasetPickerFocus ? "yours" : "examples";
    } catch (e) {
      error = String(e);
    }
  }

  $effect(() => {
    if ($datasetPickerOpen) {
      void load();
    }
  });

  function pick(d: DatasetInfo) {
    activeDatasetId.set(d.id);
    datasetPicked.update((n) => n + 1);
    closeDatasetPicker();
  }

  function runTest(d: DatasetInfo, testId: string, e: MouseEvent) {
    e.stopPropagation();
    activeDatasetId.set(d.id);
    datasetPicked.update((n) => n + 1);
    pendingTestId.set(testId);
    currentPage.set("analyze");
    closeDatasetPicker();
  }

  function onKey(e: KeyboardEvent) {
    if (e.key === "Escape") closeDatasetPicker();
  }

  onMount(() => {
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  function recTests(d: DatasetInfo): { id: string; name: string }[] {
    return (d.recommended_for ?? [])
      .slice(0, 6)
      .map((id) => ({ id, name: testName.get(id) ?? id }));
  }
</script>

{#if $datasetPickerOpen}
  <div class="overlay" role="presentation" onclick={closeDatasetPicker}>
    <div
      class="modal"
      role="dialog"
      aria-modal="true"
      aria-label="Choose a dataset"
      onclick={(e) => e.stopPropagation()}
    >
      <header class="modal-head">
        <div>
          <h3>Choose a dataset</h3>
          <p class="muted">
            {#if section === "examples"}
              Every preset pairs a real example with the analyses it illustrates — click a test to
              run it on that dataset.
            {:else}
              Files you imported and datasets you made or saved in the app.
            {/if}
          </p>
        </div>
        <button class="ghost small" onclick={closeDatasetPicker}>Close</button>
      </header>

      {#if error}<div class="banner err">{error}</div>{/if}

      <div class="toolbar">
        <div class="section-tabs" role="tablist" aria-label="Dataset source">
          <button
            role="tab"
            aria-selected={section === "examples"}
            class:active={section === "examples"}
            onclick={() => (section = "examples")}
            >Example datasets <span class="n">{examples.length}</span></button
          >
          <button
            role="tab"
            aria-selected={section === "yours"}
            class:active={section === "yours"}
            onclick={() => (section = "yours")}
            >Your data <span class="n">{yours.length}</span></button
          >
        </div>
        <input
          type="search"
          class="search"
          placeholder={section === "examples" ? "Search datasets, domains, or tests…" : "Search your data…"}
          bind:value={query}
        />
        {#if section === "examples"}
        <div class="domain-tabs">
          <button class:active={!domainFilter} onclick={() => (domainFilter = "")}>All</button>
          {#each domains as dom (dom)}
            <button class:active={domainFilter === dom} onclick={() => (domainFilter = dom)}>{dom}</button>
          {/each}
        </div>
        {/if}
      </div>

      <div class="grid">
        {#each visible as d (d.id)}
          <button
            class="ds-card"
            class:active={d.id === $activeDatasetId}
            onclick={() => pick(d)}
          >
            <div class="ds-top">
              <span class="ds-name">{d.label}</span>
              {#if d.domain}<span class="badge">{d.domain}</span>{/if}
            </div>
            {#if d.description}<p class="ds-desc">{d.description}</p>{/if}
            <div class="ds-stats">
              <span>{d.n.toLocaleString()} rows</span>
              {#if d.n_vars}<span>{d.n_vars} vars</span>{/if}
              {#if d.license}<span class="license">{d.license}</span>{/if}
            </div>
            {#if d.tags?.length}
              <div class="ds-tags">
                {#each d.tags as tag (tag)}<span class="tag">{tag}</span>{/each}
              </div>
            {/if}
            {#if recTests(d).length}
              <div class="ds-tests">
                <span class="ds-tests-label">Use for:</span>
                {#each recTests(d) as t (t.id)}
                  <span
                    class="test-chip"
                    role="button"
                    tabindex="0"
                    title={`Run ${t.name} on ${d.label}`}
                    onclick={(e) => runTest(d, t.id, e)}
                    onkeydown={(e) => {
                      if (e.key === "Enter" || e.key === " ") runTest(d, t.id, e as unknown as MouseEvent);
                    }}
                    >{t.name}</span
                  >
                {/each}
              </div>
            {/if}
          </button>
        {/each}
        {#if !visible.length}
          <p class="muted empty">
            {#if section === "yours" && !yours.length}
              No data of your own yet. Import a file or create a dataset on the Data page.
            {:else}
              No datasets match your search.
            {/if}
          </p>
        {/if}
      </div>
    </div>
  </div>
{/if}

<style>
  .section-tabs {
    flex: 1 0 100%;
    display: flex;
    gap: 4px;
    border-bottom: 1px solid var(--border-soft);
  }
  .section-tabs button {
    background: transparent;
    border: none;
    border-bottom: 2px solid transparent;
    border-radius: 0;
    padding: 6px 12px 8px;
    color: var(--muted);
    font-size: 14px;
    box-shadow: none;
    filter: none;
  }
  .section-tabs button:hover {
    background: transparent;
    color: var(--text);
  }
  .section-tabs button.active {
    color: var(--text);
    border-bottom-color: var(--accent);
  }
  .section-tabs .n {
    font-size: 12px;
    color: var(--muted);
    margin-left: 4px;
  }
  .overlay {
    position: fixed;
    inset: 0;
    z-index: 1500;
    background: rgba(10, 11, 15, 0.68);
    backdrop-filter: blur(10px);
    -webkit-backdrop-filter: blur(10px);
    display: flex;
    align-items: flex-start;
    justify-content: center;
    padding: 4vh 18px;
    padding-top: calc(var(--chrome-top, 0px) + 4vh);
  }
  .modal {
    width: min(1080px, 100%);
    max-height: 92vh;
    display: flex;
    flex-direction: column;
    gap: 14px;
    padding: 18px 20px;
    border-radius: 16px;
    border: 1px solid var(--border-soft);
    background: rgba(24, 27, 36, 0.98);
    box-shadow: 0 30px 80px rgba(0, 0, 0, 0.6);
    overflow: hidden;
  }
  .modal-head {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 16px;
  }
  .modal-head h3 { margin: 0 0 4px; }
  .modal-head p { margin: 0; font-size: 13px; max-width: 760px; }
  .small { font-size: 12px; padding: 5px 12px; }
  .toolbar { display: flex; gap: 12px; align-items: center; flex-wrap: wrap; }
  .search {
    flex: 1;
    min-width: 240px;
    font-size: 14px;
  }
  .domain-tabs { display: flex; gap: 6px; flex-wrap: wrap; }
  .domain-tabs button {
    font-size: 12px; padding: 6px 11px; border-radius: 999px;
    background: rgba(255, 255, 255, 0.05);
    border: 1px solid var(--border-soft);
    color: var(--muted);
  }
  .domain-tabs button.active {
    color: var(--text);
    border-color: var(--accent);
    background: rgba(76, 120, 168, 0.18);
  }
  .grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
    gap: 12px;
    overflow-y: auto;
    padding: 4px 2px 8px;
  }
  .ds-card {
    text-align: left;
    display: flex;
    flex-direction: column;
    gap: 8px;
    padding: 14px;
    border-radius: 12px;
    border: 1px solid var(--border-soft);
    background: rgba(38, 39, 48, 0.5);
    color: var(--text);
    cursor: pointer;
    transition: border-color 120ms, transform 120ms, background 120ms;
  }
  .ds-card:hover { border-color: var(--accent); transform: translateY(-1px); }
  .ds-card.active { border-color: var(--accent); background: rgba(76, 120, 168, 0.14); }
  .ds-top { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
  .ds-name { font-weight: 600; font-size: 14px; }
  .badge {
    font-size: 10.5px; text-transform: uppercase; letter-spacing: 0.05em;
    padding: 2px 8px; border-radius: 999px;
    border: 1px solid var(--border-soft); color: var(--muted); white-space: nowrap;
  }
  .ds-desc { margin: 0; font-size: 12.5px; color: var(--muted); line-height: 1.45; }
  .ds-stats { display: flex; gap: 10px; flex-wrap: wrap; font-size: 11.5px; color: var(--muted); }
  .license { font-style: italic; }
  .ds-tags { display: flex; gap: 6px; flex-wrap: wrap; }
  .tag {
    font-size: 10.5px;
    padding: 2px 8px;
    border-radius: 999px;
    background: rgba(255, 255, 255, 0.06);
    border: 1px solid var(--border-soft);
    color: var(--muted);
  }
  .ds-tests { display: flex; gap: 6px; flex-wrap: wrap; align-items: center; margin-top: 2px; }
  .ds-tests-label { font-size: 11px; color: var(--muted); }
  .test-chip {
    font-size: 11.5px; padding: 3px 9px; border-radius: 999px;
    background: rgba(76, 120, 168, 0.16);
    border: 1px solid rgba(76, 120, 168, 0.4);
    color: #cfe0f5; cursor: pointer;
  }
  .test-chip:hover { background: rgba(76, 120, 168, 0.32); }
  .banner { padding: 10px 14px; border-radius: 10px; font-size: 13px; }
  .banner.err { background: rgba(228, 87, 86, 0.1); border-color: rgba(228, 87, 86, 0.4); }
  .empty { grid-column: 1 / -1; text-align: center; padding: 30px; }
</style>
