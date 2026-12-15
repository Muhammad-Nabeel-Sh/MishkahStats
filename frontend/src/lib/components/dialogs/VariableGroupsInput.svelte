<script lang="ts">
  import type { VariableGroup } from "../../variableGroups";

  let {
    value,
    columns,
    idPrefix = "vg",
    onchange,
  }: {
    value: VariableGroup[];
    columns: string[];
    idPrefix?: string;
    onchange: (v: VariableGroup[]) => void;
  } = $props();

  // Columns already placed in a group are not offered again.
  const used = $derived(new Set(value.flatMap((g) => g.columns)));
  const free = $derived(columns.filter((c) => !used.has(c)));

  function update(i: number, patch: Partial<VariableGroup>) {
    onchange(value.map((g, j) => (j === i ? { ...g, ...patch } : g)));
  }

  function addGroup() {
    onchange([...value, { name: `group${value.length + 1}`, columns: [] }]);
  }

  function removeGroup(i: number) {
    onchange(value.filter((_, j) => j !== i));
  }

  function addColumn(i: number, col: string) {
    if (!col) return;
    update(i, { columns: [...value[i].columns, col] });
  }

  function removeColumn(i: number, k: number) {
    update(i, { columns: value[i].columns.filter((_, j) => j !== k) });
  }

  function move(i: number, k: number, d: -1 | 1) {
    const cols = [...value[i].columns];
    const t = k + d;
    if (t < 0 || t >= cols.length) return;
    [cols[k], cols[t]] = [cols[t], cols[k]];
    update(i, { columns: cols });
  }
</script>

<div class="vg">
  {#each value as g, i (i)}
    <fieldset class="vg-group">
      <legend>Group {i + 1}</legend>
      <div class="vg-head">
        <label for={`${idPrefix}-name-${i}`}>New column name</label>
        <input
          id={`${idPrefix}-name-${i}`}
          type="text"
          value={g.name}
          oninput={(e) => update(i, { name: (e.target as HTMLInputElement).value })}
        />
        <button
          type="button"
          class="tiny"
          onclick={() => removeGroup(i)}
          aria-label={`Remove group ${g.name || i + 1}`}>Remove group</button
        >
      </div>
      {#if g.columns.length}
        <ol class="vg-cols" aria-label={`Columns in ${g.name || `group ${i + 1}`}, in stacking order`}>
          {#each g.columns as c, k (c)}
            <li>
              <span class="vg-col">{c}</span>
              <button
                type="button"
                class="tiny"
                disabled={k === 0}
                onclick={() => move(i, k, -1)}
                aria-label={`Move ${c} up`}>↑</button
              >
              <button
                type="button"
                class="tiny"
                disabled={k === g.columns.length - 1}
                onclick={() => move(i, k, 1)}
                aria-label={`Move ${c} down`}>↓</button
              >
              <button
                type="button"
                class="tiny"
                onclick={() => removeColumn(i, k)}
                aria-label={`Remove ${c} from ${g.name || `group ${i + 1}`}`}>×</button
              >
            </li>
          {/each}
        </ol>
      {:else}
        <p class="field-help">No columns yet. The order here is the order they stack in.</p>
      {/if}
      <label for={`${idPrefix}-add-${i}`} class="vg-add-label">Add a column</label>
      <select
        id={`${idPrefix}-add-${i}`}
        value=""
        onchange={(e) => {
          const el = e.target as HTMLSelectElement;
          addColumn(i, el.value);
          el.value = "";
        }}
      >
        <option value="">Choose a column…</option>
        {#each free as c (c)}
          <option value={c}>{c}</option>
        {/each}
      </select>
    </fieldset>
  {/each}
  <button type="button" class="tiny" onclick={addGroup}>Add group</button>
</div>

<style>
  .vg {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .vg-group {
    border: 1px solid rgba(255, 255, 255, 0.09);
    border-radius: 6px;
    padding: 6px 10px 10px;
    margin: 0;
  }
  .vg-group legend {
    font-size: 12px;
    padding: 0 4px;
  }
  .vg-head {
    display: flex;
    align-items: center;
    gap: 6px;
    flex-wrap: wrap;
    margin-bottom: 6px;
  }
  .vg-head input {
    flex: 1;
    min-width: 120px;
  }
  .vg-cols {
    list-style: decimal inside;
    margin: 0 0 6px;
    padding: 0;
  }
  .vg-cols li {
    display: flex;
    align-items: center;
    gap: 4px;
    padding: 2px 0;
    font-size: 13px;
  }
  .vg-col {
    flex: 1;
  }
  .vg-add-label {
    display: block;
    font-size: 12px;
    margin-bottom: 2px;
  }
  .tiny {
    padding: 3px 9px;
    font-size: 12px;
    border-radius: 6px;
    background: rgba(255, 255, 255, 0.06);
    border: 1px solid var(--border-soft);
    color: var(--text);
    cursor: pointer;
    align-self: flex-start;
  }
  .tiny:hover:not(:disabled) {
    background: rgba(255, 255, 255, 0.12);
  }
  .tiny:disabled {
    opacity: 0.4;
    cursor: default;
  }
</style>
