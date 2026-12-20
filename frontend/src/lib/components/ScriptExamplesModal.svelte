<script lang="ts">
  import { trapFocus } from "../focus-trap";
  import type { ScriptExample } from "../api";

  interface Props {
    examples: ScriptExample[];
    onuse: (example: ScriptExample) => void;
    onclose: () => void;
  }

  let { examples, onuse, onclose }: Props = $props();

  let query = $state("");
  let category = $state<string>("All");
  let langFilter = $state<"all" | "python" | "r">("all");
  let selectedId = $state<string | null>(null);

  const categories = $derived.by(() => {
    const seen: string[] = [];
    for (const e of examples) {
      if (!seen.includes(e.category)) seen.push(e.category);
    }
    return ["All", ...seen];
  });

  const LANGS: { value: "all" | "python" | "r"; label: string }[] = [
    { value: "all", label: "All" },
    { value: "python", label: "Python" },
    { value: "r", label: "R" },
  ];

  const filtered = $derived.by(() => {
    const q = query.trim().toLowerCase();
    return examples.filter((e) => {
      if (langFilter !== "all" && e.language !== langFilter) return false;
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
    const groups: { category: string; items: ScriptExample[] }[] = [];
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

  // Keep a valid selection: preselect the first result, and re-select when the
  // current one is filtered out.
  $effect(() => {
    const list = filtered;
    if (!list.length) return;
    if (!selectedId || !list.some((e) => e.id === selectedId)) {
      selectedId = list[0].id;
    }
  });

  function copyCode() {
    if (selected) navigator.clipboard?.writeText(selected.source);
  }

  function onKey(e: KeyboardEvent) {
    if (e.key === "Escape") onclose();
  }
</script>

<svelte:window onkeydown={onKey} />

<!-- svelte-ignore a11y_click_events_have_key_events a11y_no_static_element_interactions -->
<div class="dialog-backdrop" onclick={onclose}>
  <div
    class="dialog-modal ex-modal"
    role="dialog"
    aria-modal="true"
    aria-label="Example scripts"
    tabindex="-1"
    use:trapFocus
    onclick={(e) => e.stopPropagation()}
  >
    <div class="dialog-header">
      <h3>Example scripts</h3>
      <span class="muted">{examples.length} examples</span>
      <button class="dialog-close" onclick={onclose} title="Close (Esc)">✕</button>
    </div>

    <div class="ex-toolbar">
      <input
        class="ex-search"
        type="search"
        placeholder="Search examples…"
        bind:value={query}
      />
      <div class="ex-cats ex-langs">
        {#each LANGS as l (l.value)}
          <button
            class="ex-cat"
            class:active={langFilter === l.value}
            onclick={() => (langFilter = l.value)}>{l.label}</button
          >
        {/each}
      </div>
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
      <aside class="ex-list" aria-label="Examples">
        {#if grouped.length === 0}
          <p class="muted">No examples match “{query}”.</p>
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
          <div class="ex-preview-head">
            <div>
              <h4>{selected.title}</h4>
              <p class="muted">{selected.description}</p>
            </div>
          </div>
          <div class="ex-meta">
            <span class="pill">{selected.category}</span>
            <span class="pill lang">{selected.language}</span>
            {#if selected.dataset}
              <span class="pill">dataset: {selected.dataset}</span>
            {/if}
          </div>
          <pre class="ex-code">{selected.source}</pre>
          <div class="ex-actions">
            <button onclick={() => onuse(selected)}>Use this example</button>
            <button class="secondary" onclick={copyCode}>Copy code</button>
          </div>
        {:else}
          <p class="muted">Select an example to preview its code.</p>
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
    padding-top: calc(var(--chrome-top, 0px) + 24px);
  }
  .dialog-modal {
    background: rgba(38, 39, 48, 0.35);
    -webkit-backdrop-filter: blur(20px) saturate(140%);
    backdrop-filter: blur(20px) saturate(140%);
    border: 1px solid rgba(255, 255, 255, 0.1);
    border-radius: 14px;
    box-shadow: 0 18px 60px rgba(0, 0, 0, 0.55);
    outline: none;
  }
  .ex-modal {
    width: min(1080px, 94vw);
    height: min(720px, 88vh);
    display: flex;
    flex-direction: column;
    overflow: hidden;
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
    color: var(--text, #fafafa);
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
  .ex-langs {
    border-bottom: none;
    padding-bottom: 4px;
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
    color: var(--text, #fafafa);
  }
  .ex-body {
    display: grid;
    grid-template-columns: minmax(280px, 360px) 1fr;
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
    color: inherit;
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
  .ex-preview-head h4 {
    margin: 0 0 4px;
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
  .pill.lang {
    background: rgba(33, 195, 84, 0.16);
    color: #8be0a8;
  }
  .ex-code {
    font-family: var(--font-mono, monospace);
    font-size: 12.5px;
    line-height: 1.5;
    white-space: pre-wrap;
    background: rgba(0, 0, 0, 0.28);
    border: 1px solid rgba(255, 255, 255, 0.06);
    border-radius: 10px;
    padding: 12px;
    max-height: 46vh;
    overflow: auto;
  }
  .ex-actions {
    display: flex;
    gap: 10px;
    margin-top: 12px;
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
