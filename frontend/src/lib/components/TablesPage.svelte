<script lang="ts">
  import { tt } from "../i18n";
  // Typed data tables (Prism style): enter data in the layout its design suggests;
  // the table's type picks the analyses, which rerun whenever a value changes.
  import { analyze, engineBase, engineFetch } from "../api";
  import { activeDatasetId } from "../stores";
  import BlockRenderer from "./BlockRenderer.svelte";
  import type { Result } from "../types";

  type Kind = "xy" | "column" | "grouped" | "contingency" | "survival";
  const KINDS: { value: Kind; label: string; hint: string }[] = [
    { value: "column", label: "Column", hint: "One column per group; one value per cell." },
    { value: "xy", label: "XY", hint: "X in the first column, Y replicates in the others." },
    { value: "grouped", label: "Grouped", hint: "Rows and columns are two factors; put replicates in a cell, separated by commas." },
    { value: "contingency", label: "Contingency", hint: "Row labels, column labels and counts." },
    { value: "survival", label: "Survival", hint: "Time, event (1 = event, 0 = censored) and group per subject." },
  ];
  const TEMPLATES: Record<Kind, { columns: string[]; rows: string[][] }> = {
    column: { columns: ["Control", "Treated"], rows: [["4.1", "5.6"], ["3.9", "6.0"], ["4.4", "5.1"], ["4.0", "5.8"]] },
    xy: { columns: ["X", "Y1", "Y2"], rows: [["1", "2.1", "2.0"], ["2", "3.9", "4.2"], ["3", "6.2", "5.8"], ["4", "8.1", "7.9"]] },
    grouped: { columns: ["", "Male", "Female"], rows: [["Young", "5.1, 4.8", "5.9, 6.2"], ["Old", "6.3, 6.6", "7.4, 7.1"]] },
    contingency: { columns: ["", "Improved", "Not improved"], rows: [["Drug", "28", "12"], ["Placebo", "15", "25"]] },
    survival: { columns: ["Time", "Event", "Group"], rows: [["5", "1", "A"], ["8", "0", "A"], ["12", "1", "A"], ["3", "1", "B"], ["6", "1", "B"], ["9", "0", "B"]] },
  };

  let kind = $state<Kind>("column");
  let name = $state("my_table");
  let columns = $state<string[]>([...TEMPLATES.column.columns]);
  let rows = $state<string[][]>(TEMPLATES.column.rows.map((r) => [...r]));
  let live = $state(true);
  let datasetId = $state<string | null>(null);
  let analyses = $state<{ test_id: string; params: Record<string, unknown>; title: string }[]>([]);
  let results = $state<Record<string, Result>>({});
  let error = $state("");
  let busy = $state(false);
  let timer: ReturnType<typeof setTimeout> | null = null;

  function setKind(k: Kind) {
    kind = k;
    columns = [...TEMPLATES[k].columns];
    rows = TEMPLATES[k].rows.map((r) => [...r]);
    datasetId = null;
    results = {};
    changed();
  }

  function changed() {
    if (!live) return;
    if (timer) clearTimeout(timer);
    timer = setTimeout(recompute, 700);
  }

  async function recompute() {
    busy = true;
    error = "";
    try {
      const res = await engineFetch(`${engineBase()}/api/tables/save`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ kind, name, columns, rows, dataset_id: datasetId }),
      });
      if (!res.ok) throw new Error((await res.json()).detail ?? res.statusText);
      const out = await res.json();
      datasetId = out.dataset.id;
      activeDatasetId.set(out.dataset.id);
      analyses = out.analyses;
      const next: Record<string, Result> = {};
      for (const a of analyses) {
        next[a.test_id] = await analyze({ test_id: a.test_id, dataset_id: out.dataset.id, params: a.params });
      }
      results = next;
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
    } finally {
      busy = false;
    }
  }

  function addRow() {
    rows = [...rows, columns.map(() => "")];
  }
  function addColumn() {
    columns = [...columns, `Column ${columns.length + 1}`];
    rows = rows.map((r) => [...r, ""]);
  }
  function removeRow(i: number) {
    rows = rows.filter((_, k) => k !== i);
    changed();
  }

  $effect(() => {
    void recompute();
  });
</script>

<h2>{$tt("Data Tables")}</h2>
<p class="muted">Pick the table that matches your experiment; it chooses the analyses and reruns them as you type.</p>

<div class="kinds">
  {#each KINDS as k}
    <button class={kind === k.value ? "primary small" : "ghost small"} onclick={() => setKind(k.value)}>{k.label}</button>
  {/each}
  <label class="live"><input type="checkbox" bind:checked={live} /> Recompute as I type</label>
  {#if !live}<button class="small" onclick={recompute}>Recompute</button>{/if}
  <label>Name <input type="text" bind:value={name} onchange={changed} /></label>
</div>
<p class="hint">{KINDS.find((k) => k.value === kind)?.hint}</p>

<div class="grid-wrap">
  <table class="data-grid">
    <thead>
      <tr>
        {#each columns as _, j}
          <th><input aria-label={`Column ${j + 1} title`} bind:value={columns[j]} oninput={changed} /></th>
        {/each}
        <th><button class="ghost tiny" onclick={addColumn} title="Add a column">+</button></th>
      </tr>
    </thead>
    <tbody>
      {#each rows as row, i}
        <tr>
          {#each row as _, j}
            <td><input aria-label={`Row ${i + 1}, column ${j + 1}`} bind:value={rows[i][j]} oninput={changed} /></td>
          {/each}
          <td><button class="ghost tiny" onclick={() => removeRow(i)} title="Remove this row">×</button></td>
        </tr>
      {/each}
    </tbody>
  </table>
  <button class="ghost small" onclick={addRow}>Add row</button>
</div>

{#if error}<div class="sec sec-error">{error}</div>{/if}
{#if busy}<p class="muted">Recomputing…</p>{/if}

{#each analyses as a (a.test_id)}
  {#if results[a.test_id]}
    <section class="card result">
      <h3>{a.title}</h3>
      <BlockRenderer blocks={results[a.test_id].blocks} cacheKey={`table-${a.test_id}`} />
    </section>
  {/if}
{/each}

<style>
  .kinds { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; margin: 8px 0; }
  .live { display: flex; gap: 4px; align-items: center; margin-left: 12px; }
  .hint { font-size: 0.85rem; opacity: 0.8; margin: 4px 0 8px; }
  .grid-wrap { overflow-x: auto; margin-bottom: 12px; }
  .data-grid { border-collapse: collapse; }
  .data-grid th, .data-grid td { padding: 2px; }
  .data-grid input { width: 7.5rem; padding: 4px 6px; }
  .data-grid th input { font-weight: 600; }
  .result { margin-top: 12px; }
</style>
