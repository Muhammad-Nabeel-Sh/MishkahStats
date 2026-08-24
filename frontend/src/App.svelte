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
    width: 170px;
    background: var(--panel);
    border-right: 1px solid var(--border);
    padding: 18px 12px;
    display: flex;
    flex-direction: column;
    gap: 8px;
    flex-shrink: 0;
  }

  .brand {
    font-size: 20px;
    font-weight: 700;
    color: var(--accent);
    margin-bottom: 18px;
    padding: 0 8px;
  }

  .nav-btn {
    background: transparent;
    text-align: left;
    border-radius: 8px;
    padding: 9px 12px;
    color: var(--muted);
    font-weight: 500;
  }

  .nav-btn.active {
    background: var(--panel2);
    color: var(--text);
  }

  main {
    flex: 1;
    overflow-y: auto;
    padding: 22px 26px;
  }
</style>
