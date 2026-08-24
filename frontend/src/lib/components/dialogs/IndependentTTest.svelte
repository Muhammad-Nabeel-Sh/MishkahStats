<script lang="ts">
  import { getLevels, getMeta } from "../../api";
  import type { DatasetMeta } from "../../types";

  let { datasetId }: { datasetId: string } = $props();

  let meta = $state<DatasetMeta | null>(null);
  let levels = $state<unknown[]>([]);
  let dv = $state("");
  let group = $state("");
  let group1 = $state<unknown>(null);
  let group2 = $state<unknown>(null);
  let alpha = $state(0.05);
  let tails = $state("two");
  let running = $state(false);
  let error = $state("");

  import { analyze } from "../../api";
  import { currentPage, results } from "../../stores";

  $effect(() => {
    const id = datasetId;
    meta = null;
    levels = [];
    dv = "";
    group = "";
    error = "";
    getMeta(id).then((m) => (meta = m)).catch((e) => (error = String(e)));
  });

  const numericVars = $derived(
    (meta?.variables ?? []).filter((v) =>
      ["DOUBLE", "FLOAT", "REAL", "DECIMAL", "BIGINT", "INTEGER", "INT", "SMALLINT", "TINYINT", "HUGEINT", "UTINYINT", "UINTEGER", "UBIGINT", "USMALLINT"].includes(
        v.type.toUpperCase()
      )
    )
  );

  async function onGroupChange() {
    levels = [];
    group1 = null;
    group2 = null;
    if (!group) return;
    try {
      const res = await getLevels(datasetId, group);
      levels = res.levels;
      if (levels.length >= 2) {
        group1 = levels[0];
        group2 = levels[1];
      }
    } catch (e) {
      error = String(e);
    }
  }

  async function run() {
    running = true;
    error = "";
    try {
      const res = await analyze({
        test_id: "independent_ttest",
        dataset_id: datasetId,
        params: { dv, group, group1, group2, alpha, tails },
      });
      results.update((r) => [...r, res]);
      currentPage.set("output");
    } catch (e) {
      error = String(e);
    } finally {
      running = false;
    }
  }
</script>

<div class="card">
  <h3>Independent Samples t-test</h3>
  {#if error}
    <div class="callout error">{error}</div>
  {/if}

  <label for="dv">Test variable (numeric)</label>
  <select id="dv" bind:value={dv}>
    <option value="">Select…</option>
    {#each numericVars as v (v.name)}
      <option value={v.name}>{v.name}</option>
    {/each}
  </select>

  <label for="grp">Grouping variable</label>
  <select id="grp" bind:value={group} onchange={onGroupChange}>
    <option value="">Select…</option>
    {#each meta?.variables ?? [] as v (v.name)}
      <option value={v.name}>{v.name}</option>
    {/each}
  </select>

  {#if levels.length > 0}
    <div style="display: flex; gap: 10px">
      <div style="flex: 1">
        <label for="g1">Group 1 level</label>
        <select id="g1" bind:value={group1}>
          {#each levels as l (String(l))}
            <option value={l as any}>{String(l)}</option>
          {/each}
        </select>
      </div>
      <div style="flex: 1">
        <label for="g2">Group 2 level</label>
        <select id="g2" bind:value={group2}>
          {#each levels as l (String(l))}
            <option value={l as any}>{String(l)}</option>
          {/each}
        </select>
      </div>
    </div>
  {/if}

  <div style="display: flex; gap: 10px">
    <div style="flex: 1">
      <label for="alpha">Alpha</label>
      <input id="alpha" type="number" bind:value={alpha} min="0.001" max="0.5" step="0.01" />
    </div>
    <div style="flex: 1">
      <label for="tails">Alternative</label>
      <select id="tails" bind:value={tails}>
        <option value="two">Two-tailed</option>
        <option value="greater">Greater</option>
        <option value="less">Less</option>
      </select>
    </div>
  </div>

  <div style="margin-top: 16px">
    <button onclick={run} disabled={running || !dv || !group || group1 == null || group2 == null}>
      {running ? "Running…" : "Run analysis"}
    </button>
  </div>
</div>
