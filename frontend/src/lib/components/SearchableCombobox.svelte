<script lang="ts">
  import type { TestGroup } from "../solvedExamples/types";

  let {
    value = $bindable(""),
    options,
    placeholder = "Type to search tests...",
  }: {
    value: string;
    options: TestGroup[];
    placeholder?: string;
  } = $props();

  // --- Search bar state ---
  let query = $state("");
  let inputFocused = $state(false);
  let inputEl = $state<HTMLInputElement | null>(null);
  let wrapEl = $state<HTMLDivElement | null>(null);

  // --- Catalog modal state ---
  let catalogOpen = $state(false);
  let selectedCatIdx = $state(0);
  let highlightedTest = $state("");
  let modalEl = $state<HTMLDivElement | null>(null);
  let modalBackdropEl = $state<HTMLDivElement | null>(null);

  // Non-disabled groups (actual categories)
  const categories = $derived(options.filter((g) => !g.disabled));

  // Tests in the selected category
  const categoryTests = $derived(categories[selectedCatIdx]?.tests ?? []);

  // Search results: filter all tests across categories
  const searchResults = $derived.by(() => {
    const q = query.toLowerCase().trim();
    if (!q) return [];
    const results: { test: string; category: string }[] = [];
    for (const group of options) {
      if (group.disabled) continue;
      for (const t of group.tests) {
        if (t.toLowerCase().includes(q)) {
          results.push({ test: t, category: group.label });
        }
      }
    }
    return results;
  });

  const showSearchDropdown = $derived(inputFocused && query.trim().length > 0);

  // --- Actions ---
  function selectTest(testName: string) {
    value = testName;
    query = "";
    catalogOpen = false;
    inputFocused = false;
    inputEl?.blur();
  }

  function handleInput(e: Event) {
    query = (e.target as HTMLInputElement).value;
  }

  function handleKeydown(e: KeyboardEvent) {
    if (!showSearchDropdown) return;
    if (e.key === "Escape") {
      query = "";
      inputEl?.blur();
    } else if (e.key === "Enter") {
      e.preventDefault();
      if (searchResults.length > 0) {
        selectTest(searchResults[0].test);
      }
    }
  }

  function openCatalog() {
    catalogOpen = true;
    // Pre-select the category containing the current value
    if (value) {
      const idx = categories.findIndex((g) => g.tests.includes(value));
      if (idx >= 0) selectedCatIdx = idx;
    }
    highlightedTest = "";
  }

  function closeCatalog() {
    catalogOpen = false;
    highlightedTest = "";
  }

  function selectFromCatalog() {
    if (highlightedTest) {
      selectTest(highlightedTest);
    }
  }

  // Close catalog on Escape
  function handleModalKeydown(e: KeyboardEvent) {
    if (e.key === "Escape") {
      e.stopPropagation();
      closeCatalog();
    } else if (e.key === "Enter" && highlightedTest) {
      e.preventDefault();
      selectFromCatalog();
    }
  }

  // Close search dropdown on click outside
  $effect(() => {
    if (!inputFocused) return;
    function onPointerDown(e: PointerEvent) {
      if (wrapEl && !wrapEl.contains(e.target as Node)) {
        inputFocused = false;
        query = "";
      }
    }
    document.addEventListener("pointerdown", onPointerDown);
    return () => document.removeEventListener("pointerdown", onPointerDown);
  });

  // Focus the modal's close button when it opens (keyboard nav)
  $effect(() => {
    if (!catalogOpen) return;
    queueMicrotask(() => {
      const closeBtn = modalEl?.querySelector<HTMLElement>(
        ".tsb-modal-head button"
      );
      closeBtn?.focus();
    });
  });

  // Portal the modal to document.body so it escapes transformed/filtered
  // ancestors that break position: fixed (same pattern as FigureBlock).
  $effect(() => {
    if (catalogOpen && modalBackdropEl) {
      const el = modalBackdropEl;
      document.body.appendChild(el);
      return () => {
        el.remove();
      };
    }
  });
</script>

<div class="tsb-wrap" bind:this={wrapEl}>
  <!-- Search bar -->
  <div class="tsb-bar" class:focused={inputFocused || showSearchDropdown}>
    <span class="tsb-icon">
      <svg
        width="16"
        height="16"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        stroke-width="2"
        stroke-linecap="round"
        stroke-linejoin="round"
      >
        <circle cx="11" cy="11" r="8" /><line
          x1="21"
          y1="21"
          x2="16.65"
          y2="16.65"
        />
      </svg>
    </span>

    {#if !inputFocused && !showSearchDropdown && value}
      <span
        class="tsb-selected-text"
        role="button"
        tabindex="0"
        onclick={() => {
          inputFocused = true;
          setTimeout(() => inputEl?.focus(), 0);
        }}
        onkeydown={(e) => {
          if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            inputFocused = true;
            setTimeout(() => inputEl?.focus(), 0);
          }
        }}
      >
        {value}
      </span>
    {:else}
      <input
        bind:this={inputEl}
        type="text"
        class="tsb-input"
        {placeholder}
        value={query}
        oninput={handleInput}
        onkeydown={handleKeydown}
        onfocus={() => (inputFocused = true)}
        onblur={() => {
          if (!catalogOpen) {
            setTimeout(() => {
              if (!wrapEl?.contains(document.activeElement)) {
                inputFocused = false;
                query = "";
              }
            }, 150);
          }
        }}
      />
    {/if}

    {#if showSearchDropdown}
      <button
        class="tsb-icon-btn"
        onclick={() => {
          query = "";
          inputEl?.focus();
        }}
        tabindex="-1"
        title="Clear"
      >
        <svg
          width="14"
          height="14"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          stroke-width="2"
        >
          <line x1="18" y1="6" x2="6" y2="18" /><line
            x1="6"
            y1="6"
            x2="18"
            y2="18"
          />
        </svg>
      </button>
    {/if}

    <button
      class="tsb-icon-btn tsb-catalog-btn"
      onclick={openCatalog}
      tabindex="-1"
      title="Browse test catalog"
    >
      <svg
        width="16"
        height="16"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        stroke-width="2"
        stroke-linecap="round"
        stroke-linejoin="round"
      >
        <rect x="3" y="3" width="7" height="7" /><rect
          x="14"
          y="3"
          width="7"
          height="7"
        /><rect x="3" y="14" width="7" height="7" /><rect
          x="14"
          y="14"
          width="7"
          height="7"
        />
      </svg>
    </button>
  </div>

  <!-- Search results dropdown -->
  {#if showSearchDropdown}
    <div class="tsb-search-dropdown">
      {#if searchResults.length === 0}
        <div class="tsb-empty">No matching tests</div>
      {:else}
        {#each searchResults as r}
          <button
            class="tsb-search-item"
            class:selected={r.test === value}
            onclick={() => selectTest(r.test)}
          >
            <span class="tsb-search-name">{r.test}</span>
            <span class="tsb-search-cat">{r.category}</span>
          </button>
        {/each}
      {/if}
    </div>
  {/if}
</div>

<!-- Catalog modal (portal to body) -->
{#if catalogOpen}
  <!-- svelte-ignore a11y_no_static_element_interactions -->
  <div
    class="tsb-modal-backdrop"
    bind:this={modalBackdropEl}
    onclick={closeCatalog}
    onkeydown={handleModalKeydown}
  >
    <!-- svelte-ignore a11y_no_static_element_interactions -->
    <div
      class="tsb-modal"
      bind:this={modalEl}
      onclick={(e) => e.stopPropagation()}
      onkeydown={handleModalKeydown}
    >
      <div class="tsb-modal-head">
        <h3>Test Catalog</h3>
        <button class="tsb-icon-btn" onclick={closeCatalog} title="Close">
          <svg
            width="18"
            height="18"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="2"
          >
            <line x1="18" y1="6" x2="6" y2="18" /><line
              x1="6"
              y1="6"
              x2="18"
              y2="18"
            />
          </svg>
        </button>
      </div>

      <div class="tsb-modal-body">
        <!-- Column 1: Categories -->
        <div class="tsb-col tsb-col-cats">
          {#each categories as cat, idx}
            <button
              class="tsb-cat-item"
              class:active={idx === selectedCatIdx}
              onclick={() => {
                selectedCatIdx = idx;
                highlightedTest = "";
              }}
            >
              {cat.label}
              <span class="tsb-cat-count">{cat.tests.length}</span>
            </button>
          {/each}
        </div>

        <!-- Column 2: Tests -->
        <div class="tsb-col tsb-col-tests">
          {#each categoryTests as test}
            <button
              class="tsb-test-item"
              class:highlighted={test === highlightedTest}
              class:selected={test === value}
              onclick={() => {
                highlightedTest = test;
              }}
              ondblclick={() => selectTest(test)}
            >
              {test}
            </button>
          {/each}
          {#if categoryTests.length === 0}
            <div class="tsb-empty">No tests in this category</div>
          {/if}
        </div>
      </div>

      <div class="tsb-modal-foot">
        <span class="tsb-foot-hint">
          {#if highlightedTest}
            <kbd>Enter</kbd> to select &middot; <kbd>Dbl-click</kbd> a test to select
          {:else}
            Click a test, then click Select &middot; <kbd>Esc</kbd> to close
          {/if}
        </span>
        <button
          class="tsb-select-btn"
          disabled={!highlightedTest}
          onclick={selectFromCatalog}
        >
          Select Test
        </button>
      </div>
    </div>
  </div>
{/if}

<style>
  /* ── Search bar ── */
  .tsb-wrap {
    position: relative;
    width: 100%;
  }

  .tsb-bar {
    display: flex;
    align-items: center;
    width: 100%;
    min-height: 40px;
    padding: 0 6px 0 12px;
    box-sizing: border-box;
    border: 1px solid var(--border-soft);
    border-radius: var(--radius);
    background: rgba(255, 255, 255, 0.04);
    color: var(--text);
    transition:
      border-color 0.15s,
      box-shadow 0.15s;
  }

  .tsb-bar:hover {
    border-color: rgba(255, 255, 255, 0.2);
  }

  .tsb-bar.focused {
    border-color: var(--accent);
    box-shadow: 0 0 0 1px var(--accent);
  }

  .tsb-icon {
    display: flex;
    align-items: center;
    color: var(--muted);
    margin-right: 8px;
    flex-shrink: 0;
  }

  .tsb-input {
    flex: 1;
    min-width: 0;
    border: none;
    outline: none;
    background: transparent;
    color: var(--text);
    font-size: 14px;
    font-family: inherit;
    padding: 8px 0;
    caret-color: var(--accent);
  }

  .tsb-input::placeholder {
    color: var(--muted);
    opacity: 0.7;
  }

  .tsb-selected-text {
    flex: 1;
    font-size: 14px;
    padding: 8px 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    cursor: text;
    color: var(--text);
  }

  .tsb-icon-btn {
    display: flex;
    align-items: center;
    justify-content: center;
    width: 28px;
    height: 28px;
    border: none;
    border-radius: 6px;
    background: transparent;
    color: var(--muted);
    cursor: pointer;
    padding: 0;
    flex-shrink: 0;
    transition:
      background 0.12s,
      color 0.12s;
  }

  .tsb-icon-btn:hover {
    background: rgba(255, 255, 255, 0.08);
    color: var(--text);
  }

  .tsb-catalog-btn {
    margin-left: 2px;
  }

  /* ── Search dropdown ── */
  .tsb-search-dropdown {
    position: absolute;
    top: calc(100% + 4px);
    left: 0;
    right: 0;
    z-index: 50;
    max-height: 320px;
    overflow-y: auto;
    padding: 4px 0;
    border-radius: var(--radius);
    background: rgba(32, 35, 46, 0.97);
    border: 1px solid var(--border-soft);
    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.45);
    backdrop-filter: blur(12px);
  }

  .tsb-empty {
    padding: 14px;
    color: var(--muted);
    font-size: 13px;
    text-align: center;
  }

  .tsb-search-item {
    display: flex;
    align-items: center;
    justify-content: space-between;
    width: 100%;
    padding: 8px 14px;
    border: none;
    border-radius: 0;
    background: transparent;
    color: var(--text);
    font-size: 14px;
    font-family: inherit;
    text-align: left;
    cursor: pointer;
    gap: 12px;
  }

  .tsb-search-item:hover {
    background: rgba(77, 163, 255, 0.12);
  }

  .tsb-search-item.selected {
    color: var(--accent);
    font-weight: 600;
  }

  .tsb-search-name {
    flex: 1;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .tsb-search-cat {
    font-size: 11px;
    color: var(--muted);
    white-space: nowrap;
    flex-shrink: 0;
  }

  /* ── Catalog modal ── */
  .tsb-modal-backdrop {
    position: fixed;
    inset: 0;
    z-index: 99999;
    display: flex;
    align-items: center;
    justify-content: center;
    background: rgba(0, 0, 0, 0.55);
    backdrop-filter: blur(4px);
    -webkit-backdrop-filter: blur(4px);
  }

  .tsb-modal {
    width: 660px;
    max-width: 92vw;
    height: 520px;
    max-height: 82vh;
    display: flex;
    flex-direction: column;
    border-radius: 12px;
    background: #1a1d27;
    border: 1px solid var(--border-soft);
    box-shadow: 0 24px 64px rgba(0, 0, 0, 0.55);
    overflow: hidden;
    animation: tsb-modal-in 0.18s ease-out;
  }

  @keyframes tsb-modal-in {
    from {
      opacity: 0;
      transform: scale(0.96) translateY(8px);
    }
    to {
      opacity: 1;
      transform: scale(1) translateY(0);
    }
  }

  .tsb-modal-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 16px 20px;
    border-bottom: 1px solid var(--border-soft);
    flex-shrink: 0;
  }

  .tsb-modal-head h3 {
    margin: 0;
    font-size: 16px;
    font-weight: 600;
    color: var(--text);
    text-transform: none;
    letter-spacing: 0;
  }

  .tsb-modal-body {
    display: flex;
    flex: 1;
    min-height: 0;
  }

  /* Column 1: Categories */
  .tsb-col-cats {
    width: 230px;
    flex-shrink: 0;
    border-right: 1px solid var(--border-soft);
    overflow-y: auto;
    padding: 6px 0;
  }

  .tsb-cat-item {
    display: flex;
    align-items: center;
    justify-content: space-between;
    width: 100%;
    padding: 8px 16px;
    border: none;
    border-radius: 0;
    background: transparent;
    color: var(--muted);
    font-size: 13px;
    font-family: inherit;
    text-align: left;
    cursor: pointer;
    transition:
      background 0.1s,
      color 0.1s;
  }

  .tsb-cat-item:hover {
    background: rgba(255, 255, 255, 0.05);
    color: var(--text);
  }

  .tsb-cat-item.active {
    background: rgba(77, 163, 255, 0.12);
    color: var(--accent);
    font-weight: 600;
  }

  .tsb-cat-count {
    font-size: 11px;
    color: var(--muted);
    background: rgba(255, 255, 255, 0.06);
    padding: 1px 6px;
    border-radius: 8px;
    min-width: 18px;
    text-align: center;
  }

  .tsb-cat-item.active .tsb-cat-count {
    background: rgba(77, 163, 255, 0.2);
    color: var(--accent);
  }

  /* Column 2: Tests */
  .tsb-col-tests {
    flex: 1;
    overflow-y: auto;
    padding: 6px 0;
    min-width: 0;
  }

  .tsb-test-item {
    display: block;
    width: 100%;
    padding: 7px 16px;
    border: none;
    border-radius: 0;
    background: transparent;
    color: var(--text);
    font-size: 13px;
    font-family: inherit;
    text-align: left;
    cursor: pointer;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    transition: background 0.1s;
  }

  .tsb-test-item:hover {
    background: rgba(255, 255, 255, 0.05);
  }

  .tsb-test-item.highlighted {
    background: rgba(77, 163, 255, 0.15);
    color: var(--accent);
  }

  .tsb-test-item.selected {
    color: var(--accent);
    font-weight: 600;
  }

  .tsb-test-item.selected.highlighted {
    background: rgba(77, 163, 255, 0.2);
  }

  /* Modal footer */
  .tsb-modal-foot {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 12px 20px;
    border-top: 1px solid var(--border-soft);
    flex-shrink: 0;
  }

  .tsb-foot-hint {
    font-size: 12px;
    color: var(--muted);
  }

  .tsb-foot-hint kbd {
    display: inline-block;
    padding: 1px 5px;
    font-size: 11px;
    font-family: inherit;
    border: 1px solid var(--border-soft);
    border-radius: 3px;
    background: rgba(255, 255, 255, 0.06);
    color: var(--text);
  }

  .tsb-select-btn {
    padding: 7px 20px;
    border: none;
    border-radius: var(--radius);
    background: var(--accent);
    color: #fff;
    font-size: 13px;
    font-weight: 600;
    font-family: inherit;
    cursor: pointer;
    transition: background 0.12s;
  }

  .tsb-select-btn:hover:not(:disabled) {
    background: var(--accent-hover);
  }

  .tsb-select-btn:disabled {
    opacity: 0.4;
    cursor: not-allowed;
  }

  /* ── Scrollbar ── */
  .tsb-search-dropdown::-webkit-scrollbar,
  .tsb-col-cats::-webkit-scrollbar,
  .tsb-col-tests::-webkit-scrollbar {
    width: 5px;
  }

  .tsb-search-dropdown::-webkit-scrollbar-track,
  .tsb-col-cats::-webkit-scrollbar-track,
  .tsb-col-tests::-webkit-scrollbar-track {
    background: transparent;
  }

  .tsb-search-dropdown::-webkit-scrollbar-thumb,
  .tsb-col-cats::-webkit-scrollbar-thumb,
  .tsb-col-tests::-webkit-scrollbar-thumb {
    background: rgba(255, 255, 255, 0.12);
    border-radius: 3px;
  }

  .tsb-search-dropdown::-webkit-scrollbar-thumb:hover,
  .tsb-col-cats::-webkit-scrollbar-thumb:hover,
  .tsb-col-tests::-webkit-scrollbar-thumb:hover {
    background: rgba(255, 255, 255, 0.22);
  }

  /* ── Responsive ── */
  @media (max-width: 700px) {
    .tsb-modal {
      width: 95vw;
      height: 85vh;
    }
    .tsb-col-cats {
      width: 140px;
    }
  }
</style>
