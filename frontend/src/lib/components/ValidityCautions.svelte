<script lang="ts">
  import { analyze } from "../api";
  import { runs } from "../stores";
  import type { Caution, RunEntry } from "../types";

  interface Props {
    cautions: Caution[];
    entry?: RunEntry;
  }

  let { cautions, entry }: Props = $props();

  let busy = $state<string | null>(null);
  let note = $state<string | null>(null);
  let collapsed = $state(false);

  const highs = $derived(cautions.filter((c) => c.severity === "high").length);

  function sevClass(sev: string | undefined): string {
    if (sev === "high") return "sev-high";
    if (sev === "medium") return "sev-med";
    return "sev-info";
  }

  async function runAction(c: Caution) {
    const action = c.action;
    if (!action || !entry || busy) return;
    if (action.kind === "open_test") {
      note = `Open “${action.test_id}” from the Test Catalog to run it.`;
      return;
    }
    busy = c.code;
    note = null;
    try {
      const params = (action.params as Record<string, unknown>) ?? entry.params;
      const result = await analyze({
        test_id: action.test_id ?? entry.testId,
        dataset_id: entry.datasetId,
        params,
      });
      runs.update((r) => [
        ...r,
        {
          id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
          ts: Date.now(),
          title: result.title,
          datasetId: entry.datasetId,
          testId: action.test_id ?? entry.testId,
          params,
          result,
        },
      ]);
      note = `Ran “${action.test_id}” — see the new result below.`;
    } catch (e) {
      note = String(e);
    } finally {
      busy = null;
    }
  }
</script>

{#if cautions.length}
  <div class="cautions">
    <button class="cautions-head" onclick={() => (collapsed = !collapsed)} aria-expanded={!collapsed}>
      <span class="icon" aria-hidden="true">⚠</span>
      <span>Validity &amp; assumptions ({cautions.length})</span>
      {#if highs}<span class="badge">{highs} high</span>{/if}
      <span class="chev">{collapsed ? "▸" : "▾"}</span>
    </button>
    {#if !collapsed}
      <ul class="caution-list">
        {#each cautions as c (c.code + (c.title ?? ""))}
          <li class={sevClass(c.severity)}>
            <div class="c-title">{c.title}</div>
            {#if c.detail}<div class="c-detail">{c.detail}</div>{/if}
            {#if c.recommend}<div class="c-rec">{c.recommend}</div>{/if}
            {#if c.action}
              <button
                class="secondary small"
                onclick={() => runAction(c)}
                disabled={busy !== null}
              >
                {busy === c.code
                  ? "Running…"
                  : c.action.kind === "rerun"
                    ? `Run ${c.action.test_id}`
                    : `Open ${c.action.test_id}`}
              </button>
            {/if}
          </li>
        {/each}
      </ul>
      {#if note}<div class="muted note">{note}</div>{/if}
    {/if}
  </div>
{/if}

<style>
  .cautions {
    margin: 10px 0;
    border: 1px solid rgba(255, 164, 33, 0.35);
    border-radius: 10px;
    background: rgba(255, 164, 33, 0.07);
    overflow: hidden;
  }
  .cautions-head {
    display: flex;
    align-items: center;
    gap: 8px;
    width: 100%;
    background: transparent;
    border: none;
    color: var(--text);
    padding: 9px 14px;
    font-size: 13px;
    font-weight: 600;
    cursor: pointer;
  }
  .cautions-head:hover {
    background: rgba(255, 255, 255, 0.04);
  }
  .icon {
    color: var(--amber, #ffa421);
  }
  .badge {
    background: rgba(255, 75, 75, 0.25);
    color: #ffb4b4;
    border-radius: 10px;
    padding: 1px 8px;
    font-size: 11px;
  }
  .chev {
    margin-left: auto;
    color: var(--muted);
  }
  .caution-list {
    list-style: none;
    margin: 0;
    padding: 0 14px 12px;
  }
  .caution-list li {
    border-left: 3px solid var(--muted);
    padding: 4px 0 4px 10px;
    margin: 8px 0;
  }
  li.sev-high {
    border-left-color: #ff4b4b;
  }
  li.sev-med {
    border-left-color: #ffa421;
  }
  li.sev-info {
    border-left-color: #4da3ff;
  }
  .c-title {
    font-weight: 600;
    font-size: 13px;
  }
  .c-detail {
    font-size: 12.5px;
    color: var(--text);
    opacity: 0.9;
    margin-top: 2px;
  }
  .c-rec {
    font-size: 12.5px;
    color: var(--muted);
    margin-top: 2px;
  }
  .small {
    padding: 3px 10px;
    font-size: 12px;
    margin-top: 6px;
  }
  .note {
    padding: 0 14px 10px;
    font-size: 12px;
  }
</style>
