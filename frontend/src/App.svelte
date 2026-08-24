<script lang="ts">
  import { currentPage } from "./lib/stores";
  import type { Page } from "./lib/stores";
  import DataPage from "./lib/components/DataPage.svelte";
  import AnalyzePage from "./lib/components/AnalyzePage.svelte";
  import OutputPage from "./lib/components/OutputPage.svelte";

  const nav: { id: Page; label: string }[] = [
    { id: "data", label: "Data" },
    { id: "analyze", label: "Analyze" },
    { id: "output", label: "Output" },
  ];
</script>

<div class="shell">
  <aside>
    <div class="brand">Statistics<br />Desktop</div>
    {#each nav as item (item.id)}
      <button
        class:active={$currentPage === item.id}
        class="nav-btn"
        onclick={() => currentPage.set(item.id)}
      >
        {item.label}
      </button>
    {/each}
  </aside>
  <main>
    {#if $currentPage === "data"}
      <DataPage />
    {:else if $currentPage === "analyze"}
      <AnalyzePage />
    {:else}
      <OutputPage />
    {/if}
  </main>
</div>

<style>
  .shell {
    display: flex;
    width: 100%;
    height: 100%;
  }

  aside {
    width: 230px;
    background: var(--panel);
    border-right: 1px solid var(--border-soft);
    padding: 20px 12px;
    display: flex;
    flex-direction: column;
    gap: 4px;
    flex-shrink: 0;
  }

  .brand {
    font-size: 22px;
    font-weight: 700;
    color: var(--accent);
    margin-bottom: 22px;
    padding: 0 10px;
    letter-spacing: -0.01em;
  }

  .nav-btn {
    background: transparent;
    text-align: left;
    border-radius: var(--radius);
    padding: 9px 14px;
    color: var(--muted);
    font-weight: 500;
    font-size: 15px;
  }

  .nav-btn.active {
    background: rgba(255, 75, 75, 0.18);
    color: var(--text);
  }

  main {
    flex: 1;
    overflow-y: auto;
    padding: 26px 32px;
  }
</style>
