<script lang="ts">
  import { onDestroy } from "svelte";
  import { currentPage } from "../stores";
  import { addBlocksToReport } from "../report/blocks";
  import type { ReportBlock } from "../report/model";

  let {
    build,
    label = "Add to report",
    disabled = false,
    small = true,
  }: {
    build: () => ReportBlock[] | Promise<ReportBlock[]>;
    label?: string;
    disabled?: boolean;
    small?: boolean;
  } = $props();

  type Phase = "idle" | "adding" | "added" | "empty" | "error";
  let phase = $state<Phase>("idle");
  let message = $state("");
  let timer: ReturnType<typeof setTimeout> | null = null;

  function settle(next: Phase, text = "") {
    phase = next;
    message = text;
    if (timer) clearTimeout(timer);
    timer = setTimeout(() => {
      phase = "idle";
      message = "";
      timer = null;
    }, 2000);
  }

  async function click() {
    if (phase === "adding") return;
    if (timer) {
      clearTimeout(timer);
      timer = null;
    }
    phase = "adding";
    try {
      const blocks = await build();
      if (blocks.length === 0) settle("empty");
      else {
        addBlocksToReport(blocks);
        settle("added");
      }
    } catch (e) {
      settle("error", e instanceof Error ? e.message : String(e));
    }
  }

  onDestroy(() => {
    if (timer) clearTimeout(timer);
  });
</script>

<span class="add-to-report">
  <button
    class="ghost"
    class:small
    onclick={click}
    disabled={disabled || phase === "adding"}
    title="Add this to the report"
  >
    {#if phase === "adding"}
      Adding…
    {:else if phase === "added"}
      Added ✓
    {:else if phase === "empty"}
      Nothing to add
    {:else}
      {label}
    {/if}
  </button>
  {#if phase === "added"}
    <button class="link" onclick={() => currentPage.set("reporting")}>View report</button>
  {:else if phase === "error"}
    <span class="err" role="alert">{message}</span>
  {/if}
</span>

<style>
  .add-to-report {
    display: inline-flex;
    align-items: center;
    gap: 8px;
  }
  .add-to-report > button:not(.link) {
    padding: 6px 12px;
    font-size: 12px;
    border: 1px solid var(--border-soft);
    border-radius: 6px;
    background: transparent;
    color: var(--muted);
    cursor: pointer;
  }
  .add-to-report > button:not(.link):hover:not(:disabled) {
    color: var(--text);
    border-color: var(--accent);
  }
  .add-to-report > button:not(.link):disabled {
    opacity: 0.5;
    cursor: not-allowed;
  }
  .add-to-report > button.small {
    padding: 3px 8px;
    font-size: 11px;
  }
  .link {
    background: none;
    border: none;
    padding: 0;
    font-size: 12px;
    color: var(--accent, #2f6fdb);
    text-decoration: underline;
    cursor: pointer;
  }
  .err {
    font-size: 12px;
    color: var(--danger, #c0392b);
  }
</style>
