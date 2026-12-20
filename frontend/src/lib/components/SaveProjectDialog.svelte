<script lang="ts">
  // Asks which datasets that nothing in the project uses go into the project file.
  import { trapFocus } from "../focus-trap";
  import type { UnusedDataset } from "../api";

  let { datasets, onanswer }: {
    datasets: UnusedDataset[];
    /** The ids to include, or null when the user does not save after all. */
    onanswer: (include: string[] | null) => void;
  } = $props();

  let picked = $state<string[]>([]);

  function onKey(e: KeyboardEvent) {
    if (e.key !== "Escape" || e.defaultPrevented) return;
    e.preventDefault();
    onanswer(null);
  }
</script>

<svelte:window onkeydown={onKey} />

<div class="sp-backdrop" use:trapFocus>
  <div class="sp-modal" role="dialog" aria-modal="true" aria-labelledby="sp-title">
    <h4 id="sp-title">Include these datasets?</h4>
    <p class="sub">
      No result, data table or report uses {datasets.length === 1 ? "this dataset" : "these datasets"}. Tick what
      belongs in the project file. Leave out data that a person you share the file with should not see.
    </p>
    <div class="list">
      {#each datasets as d (d.id)}
        <label class="chk">
          <input type="checkbox" value={d.id} bind:group={picked} />
          <span>{d.label === d.id ? d.id : `${d.label} (${d.id})`}</span>
          <small>{d.n.toLocaleString()} {d.n === 1 ? "row" : "rows"}</small>
        </label>
      {/each}
    </div>
    <div class="btns">
      {#if datasets.length > 1}
        <button type="button" class="b2" onclick={() => (picked = datasets.map((d) => d.id))}>Tick all</button>
      {/if}
      <span class="right">
        <button type="button" class="b2" onclick={() => onanswer(null)}>Cancel</button>
        <button type="button" class="b1" onclick={() => onanswer([...picked])}>
          {picked.length === 0
            ? `Save without ${datasets.length === 1 ? "it" : "them"}`
            : `Save with ${picked.length} dataset${picked.length === 1 ? "" : "s"}`}
        </button>
      </span>
    </div>
  </div>
</div>

<style>
  .sp-backdrop {
    position: fixed;
    inset: 0;
    z-index: 80;
    background: rgba(0, 0, 0, 0.55);
    display: flex;
    align-items: center;
    justify-content: center;
    padding-top: var(--chrome-top, 0px);
  }
  .sp-modal {
    width: 460px;
    max-width: calc(100vw - 32px);
    max-height: calc(100vh - 32px);
    overflow: auto;
    background: var(--panel);
    color: var(--text);
    border: 1px solid var(--border);
    border-radius: 12px;
    box-shadow: 0 20px 60px rgba(0, 0, 0, 0.6);
    padding: 18px 20px 14px;
  }
  h4 { margin: 0 0 3px; font-size: 18px; font-weight: 600; }
  .sub { margin: 0 0 12px; font-size: 12.5px; color: var(--muted); }
  .list {
    padding: 6px 10px;
    border: 1px solid var(--border);
    border-radius: 8px;
    max-height: 240px;
    overflow: auto;
    font-size: 12.5px;
  }
  .chk { display: flex; gap: 8px; align-items: center; margin: 0; padding: 3px 0; color: var(--text); }
  .chk span { flex: 1; min-width: 0; overflow-wrap: anywhere; }
  small { color: var(--muted); font-size: 11.5px; }
  .btns { display: flex; align-items: center; gap: 10px; margin-top: 14px; }
  .right { margin-left: auto; display: flex; gap: 8px; }
  .b1, .b2 {
    padding: 5px 14px;
    border-radius: 6px;
    font: inherit;
    font-size: 12.5px;
    cursor: pointer;
    border: 1px solid var(--border);
  }
  .b1 { background: var(--accent); color: #fff; border-color: var(--accent); }
  .b2 { background: var(--panel2); color: var(--text); }
</style>
