<script lang="ts">
  import { trapFocus } from "../focus-trap";
  import type { PipelineExample } from "../api";

  interface Props {
    examples: PipelineExample[];
    onuse: (example: PipelineExample) => void;
    onclose: () => void;
  }

  let { examples, onuse, onclose }: Props = $props();

  let query = $state("");
  let category = $state("All");
  let selectedId = $state<string | null>(null);

  const categories = $derived.by(() => {
    const seen: string[] = [];
    for (const e of examples) if (!seen.includes(e.category)) seen.push(e.category);
    return ["All", ...seen];
  });

  const filtered = $derived.by(() => {
    const q = query.trim().toLowerCase();
    return examples.filter((e) => {
      if (category !== "All" && e.category !== category) return false;
      if (!q) return true;
      return (
        e.title.toLowerCase().includes(q) ||
        e.description.toLowerCase().includes(q) ||
        e.id.toLowerCase().includes(q)
      );
    });
  });

  const grouped = $derived.by(() => {
    const groups: { category: string; items: PipelineExample[] }[] = [];
    for (const e of filtered) {
      let g = groups.find((x) => x.category === e.category);
      if (!g) {
        g = { category: e.category, items: [] };
        groups.push(g);
      }
      g.items.push(e);
    }
    return groups;
  });

  const selected = $derived(examples.find((e) => e.id === selectedId) ?? null);

  $effect(() => {
    const list = filtered;
    if (!list.length) return;
    if (!selectedId || !list.some((e) => e.id === selectedId)) {
      selectedId = list[0].id;
    }
  });

  function onKey(e: KeyboardEvent) {
    if (e.key === "Escape") onclose();
  }

  function stepLabel(step: PipelineExample["steps"][number]): string {
    return step.title || step.test_id || step.kind;
  }
</script>

<svelte:window onkeydown={onKey} />

<!-- svelte-ignore a11y_click_events_have_key_events a11y_no_static_element_interactions -->
<div class="dialog-backdrop" onclick={onclose}>
  <div
    class="dialog-modal ex-modal"
    role="dialog"
    aria-modal="true"
    aria-label="Preset pipelines"
    tabindex="-1"
    use:trapFocus
    onclick={(e) => e.stopPropagation()}
  >
    <div class="dialog-header">
      <h3>Preset pipelines</h3>
      <span class="muted">{examples.length} presets</span>
      <button class="dialog-close" onclick={onclose} title="Close (Esc)">✕</button>
    </div>

    <div class="ex-toolbar">
      <input
        class="ex-search"
        type="search"
        placeholder="Search presets…"
        bind:value={query}
      />
      <div class="ex-cats">
        {#each categories as c (c)}
          <button
            class="ex-cat"
            class:active={category === c}
            onclick={() => (category = c)}>{c}</button
          >
        {/each}
      </div>
    </div>

    <div class="ex-body">
      <aside class="ex-list" aria-label="Presets">
        {#if grouped.length === 0}
          <p class="muted">No presets match “{query}”.</p>
        {/if}
        {#each grouped as g (g.category)}
          <div class="ex-group">
            <div class="ex-group-title">{g.category}</div>
            {#each g.items as ex (ex.id)}
              <button
                class="ex-item"
                class:active={selectedId === ex.id}
                onclick={() => (selectedId = ex.id)}
                ondblclick={() => onuse(ex)}
              >
                <span class="ex-item-title">{ex.title}</span>
                <span class="ex-item-desc">{ex.description}</span>
              </button>
            {/each}
          </div>
        {/each}
      </aside>

      <section class="ex-preview" aria-label="Preview">
        {#if selected}
          <h4>{selected.title}</h4>
          <p class="muted">{selected.description}</p>
          <div class="ex-meta">
            <span class="pill">{selected.category}</span>
            <span class="pill">{selected.steps.length} steps</span>
            {#if selected.dataset}
              <span class="pill">dataset: {selected.dataset}</span>
            {/if}
          </div>
          <ol class="step-list">
            {#each selected.steps as step, i (i)}
              <li>
                <span class="kind {step.kind}">{step.kind}</span>
                <span>{stepLabel(step)}</span>
              </li>
            {/each}
          </ol>
          <div class="ex-actions">
            <button onclick={() => onuse(selected)}>Use this pipeline</button>
          </div>
        {:else}
          <p class="muted">Select a preset to preview its steps.</p>
        {/if}
      </section>
    </div>
  </div>
</div>

<style>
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
    color-scheme: dark;
    padding-top: calc(var(--chrome-top, 0px) + 24px);
  }
  .dialog-modal {
    background: rgba(38, 39, 48, 0.55);
    -webkit-backdrop-filter: blur(20px) saturate(140%);
    backdrop-filter: blur(20px) saturate(140%);
    border: 1px solid rgba(255, 255, 255, 0.1);
    border-radius: 14px;
    box-shadow: 0 18px 60px rgba(0, 0, 0, 0.55);
    outline: none;
  }
  .ex-modal {
    width: min(1000px, 94vw);
    height: min(680px, 88vh);
    display: flex;
    flex-direction: column;
    overflow: hidden;
    color: var(--text);
  }
  .dialog-header {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 16px 20px 12px;
    border-bottom: 1px solid rgba(255, 255, 255, 0.08);
  }
  .dialog-header h3 {
    margin: 0;
    font-size: 1.05rem;
    color: var(--text);
  }
  .dialog-header .muted {
    margin-left: auto;
  }
  .dialog-close {
    background: transparent;
    border: 1px solid rgba(255, 255, 255, 0.1);
    color: var(--muted);
    font-size: 15px;
    cursor: pointer;
    padding: 4px 10px;
    border-radius: 8px;
    line-height: 1;
  }
  .dialog-close:hover {
    background: rgba(255, 255, 255, 0.08);
    color: var(--text);
  }
  .ex-toolbar {
    padding: 12px 20px 0;
  }
  .ex-search {
    width: 100%;
    margin-bottom: 10px;
  }
  .ex-cats {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    padding-bottom: 10px;
    border-bottom: 1px solid rgba(255, 255, 255, 0.08);
  }
  .ex-cat {
    background: rgba(255, 255, 255, 0.05);
    border: 1px solid rgba(255, 255, 255, 0.1);
    color: var(--muted);
    border-radius: 20px;
    padding: 4px 12px;
    font-size: 12px;
    cursor: pointer;
  }
  .ex-cat.active {
    background: var(--accent-soft, rgba(77, 163, 255, 0.18));
    border-color: var(--accent, #4da3ff);
    color: var(--text);
  }
  .ex-body {
    display: grid;
    grid-template-columns: minmax(260px, 340px) 1fr;
    flex: 1;
    min-height: 0;
  }
  .ex-list {
    overflow-y: auto;
    padding: 12px 12px 16px;
    border-right: 1px solid rgba(255, 255, 255, 0.08);
  }
  .ex-group-title {
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--muted);
    margin: 12px 6px 6px;
  }
  .ex-item {
    display: flex;
    flex-direction: column;
    gap: 2px;
    width: 100%;
    text-align: left;
    background: transparent;
    border: 1px solid transparent;
    border-radius: 9px;
    padding: 8px 10px;
    cursor: pointer;
    color: var(--text);
  }
  .ex-item:hover {
    background: rgba(255, 255, 255, 0.05);
  }
  .ex-item.active {
    background: var(--accent-soft, rgba(77, 163, 255, 0.16));
    border-color: var(--accent, #4da3ff);
  }
  .ex-item-title {
    font-weight: 600;
    font-size: 13px;
  }
  .ex-item-desc {
    font-size: 12px;
    color: var(--muted);
  }
  .ex-preview {
    overflow-y: auto;
    padding: 16px 20px;
    min-width: 0;
  }
  .ex-preview h4 {
    margin: 0 0 4px;
    color: var(--text);
  }
  .ex-meta {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    margin: 10px 0;
  }
  .pill {
    font-size: 11px;
    background: rgba(76, 120, 168, 0.2);
    color: #9dc0ec;
    border-radius: 12px;
    padding: 2px 10px;
  }
  .step-list {
    list-style: none;
    padding: 0;
    margin: 8px 0;
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .step-list li {
    display: flex;
    align-items: center;
    gap: 10px;
    background: rgba(0, 0, 0, 0.22);
    border: 1px solid rgba(255, 255, 255, 0.07);
    border-radius: 9px;
    padding: 7px 10px;
    font-size: 13px;
    color: var(--text);
  }
  .kind {
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    border-radius: 12px;
    padding: 2px 8px;
    background: rgba(76, 120, 168, 0.22);
    color: #9dc0ec;
  }
  .kind.script {
    background: rgba(56, 189, 248, 0.2);
    color: #9ad9ff;
  }
  .kind.prep {
    background: rgba(234, 179, 8, 0.18);
    color: #f4d47a;
  }
  .ex-actions {
    display: flex;
    gap: 10px;
    margin-top: 14px;
  }
  .muted {
    color: var(--muted);
    font-size: 12px;
  }
  @media (max-width: 760px) {
    .ex-body {
      grid-template-columns: 1fr;
    }
    .ex-list {
      border-right: none;
      border-bottom: 1px solid rgba(255, 255, 255, 0.08);
      max-height: 40%;
    }
  }
</style>
