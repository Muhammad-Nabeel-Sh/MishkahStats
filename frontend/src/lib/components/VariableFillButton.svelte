<script lang="ts">
  import { getVariables, getWindow } from "../api";
  import { activeDatasetId } from "../stores";
  import type { VariableInfo } from "../types";

  let {
    oninsert,
    hint = "Insert values from a dataset variable",
  }: {
    /** Called with the chosen column's numeric values as comma-joined text. */
    oninsert: (csv: string) => void;
    hint?: string;
  } = $props();

  let open = $state(false);
  let loading = $state(false);
  let numericVars = $state<{ name: string; label: string }[]>([]);
  let fetchError = $state("");
  let anchorEl = $state<HTMLDivElement | null>(null);

  async function toggle() {
    if (open) {
      open = false;
      return;
    }
    const dsId = $activeDatasetId;
    if (!dsId) {
      fetchError = "No active dataset selected. Open a dataset first.";
      open = true;
      return;
    }
    if (numericVars.length === 0) {
      loading = true;
      fetchError = "";
      try {
        let vars: VariableInfo[] = [];
        try {
          vars = await getVariables(dsId);
        } catch {
          vars = [];
        }
        numericVars = vars
          .filter((v) => v.measure === "scale" || v.measure === "continuous")
          .map((v) => ({ name: v.name, label: v.label || v.name }));
      } catch (e) {
        fetchError = String(e);
      } finally {
        loading = false;
      }
    }
    open = !open;
  }

  async function pick(name: string) {
    open = false;
    const dsId = $activeDatasetId;
    if (!dsId) return;
    loading = true;
    fetchError = "";
    try {
      const win = await getWindow(dsId);
      const idx = win.columns.indexOf(name);
      if (idx < 0) throw new Error(`Variable "${name}" not found.`);
      const vals = win.rows
        .map((r) => r[idx])
        .filter(
          (v): v is number =>
            typeof v === "number" || (typeof v === "string" && v.trim() !== "" && !Number.isNaN(Number(v)))
        )
        .map((v) => (typeof v === "string" ? Number(v) : v));
      oninsert(vals.join(", "));
    } catch (e) {
      fetchError = String(e);
      open = true;
    } finally {
      loading = false;
    }
  }
</script>

<div class="vf-anchor" bind:this={anchorEl}>
  <button
    type="button"
    class="vf-btn"
    title={hint}
    onclick={toggle}
    disabled={loading}
  >
    {loading ? "…" : "▾ Variable"}
  </button>
  {#if open}
    <div class="vf-menu">
      {#if fetchError}
        <span class="vf-error">{fetchError}</span>
      {/if}
      {#if numericVars.length === 0 && !fetchError}
        <span class="vf-empty">
          {loading ? "Loading variables..." : "No numeric (scale) variables in the active dataset."}
        </span>
      {/if}
      {#each numericVars as v (v.name)}
        <button type="button" class="vf-item" onclick={() => pick(v.name)}>
          {v.label}
        </button>
      {/each}
    </div>
  {/if}
</div>
