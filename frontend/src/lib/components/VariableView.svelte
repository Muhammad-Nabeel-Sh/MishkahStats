<script lang="ts">
  import { addColumn, removeColumns, updateVariables } from "../api";
  import type { VariableInfo } from "../types";
  import { datasetEdited, spreadsheetReload, variablesUpdated } from "../stores";

  let {
    datasetId,
    variables,
  }: { datasetId: string; variables: VariableInfo[] } = $props();

  let edits = $state<Record<string, { label: string; measure: string }>>({});
  let busy = $state(false);
  let error = $state("");
  let saved = $state(false);
  let newVarName = $state("");
  let newVarType = $state("VARCHAR");

  // Two-step remove confirmation (second click within 5 s performs it).
  let confirmRemove = $state<string | null>(null);
  let confirmRemoveTimer: ReturnType<typeof setTimeout> | null = null;

  function requestRemoveVariable(name: string) {
    if (confirmRemove === name) {
      if (confirmRemoveTimer) clearTimeout(confirmRemoveTimer);
      confirmRemoveTimer = null;
      confirmRemove = null;
      onRemoveVariable(name);
      return;
    }
    confirmRemove = name;
    if (confirmRemoveTimer) clearTimeout(confirmRemoveTimer);
    confirmRemoveTimer = setTimeout(() => (confirmRemove = null), 5000);
  }

  $effect(() => {
    if (confirmRemove) {
      const onKey = (e: KeyboardEvent) => {
        if (e.key === "Escape") {
          if (confirmRemoveTimer) clearTimeout(confirmRemoveTimer);
          confirmRemoveTimer = null;
          confirmRemove = null;
        }
      };
      window.addEventListener("keydown", onKey, true);
      return () => window.removeEventListener("keydown", onKey, true);
    }
  });

  function edit(name: string) {
    const v = variables.find((x) => x.name === name);
    if (v && !edits[name]) {
      edits[name] = { label: v.label ?? name, measure: v.measure ?? "nominal" };
    }
  }

  async function save() {
    busy = true;
    error = "";
    saved = false;
    try {
      const payload = Object.entries(edits).map(([name, e]) => ({
        name,
        label: e.label,
        measure: e.measure,
      }));
      await updateVariables(datasetId, payload);
      edits = {};
      saved = true;
      variablesUpdated.update((n) => n + 1);
    } catch (e) {
      error = String(e);
    } finally {
      busy = false;
    }
  }

  async function onAddVariable() {
    if (!newVarName.trim()) return;
    busy = true;
    error = "";
    try {
      await addColumn(datasetId, newVarName.trim(), newVarType);
      newVarName = "";
      variablesUpdated.update((n) => n + 1);
      spreadsheetReload.update((n) => n + 1);
      datasetEdited.update((n) => n + 1);
    } catch (e) {
      error = String(e);
    } finally {
      busy = false;
    }
  }

  async function onRemoveVariable(name: string) {
    busy = true;
    error = "";
    try {
      await removeColumns(datasetId, [name]);
      variablesUpdated.update((n) => n + 1);
      spreadsheetReload.update((n) => n + 1);
      datasetEdited.update((n) => n + 1);
    } catch (e) {
      error = String(e);
    } finally {
      busy = false;
    }
  }
</script>

<div class="card">
  <div style="display: flex; align-items: center; gap: 10px">
    <h3 style="margin: 0">Variable View</h3>
    <span style="flex: 1"></span>
    {#if Object.keys(edits).length > 0}
      <button onclick={save} disabled={busy}>{busy ? "Saving…" : "Save changes"}</button>
    {/if}
  </div>

  <div class="add-row">
    <input
      type="text"
      placeholder="New variable name…"
      bind:value={newVarName}
      style="flex: 1"
    />
    <select bind:value={newVarType} style="width: 130px">
      <option value="VARCHAR">Text</option>
      <option value="DOUBLE">Numeric</option>
      <option value="BIGINT">Integer</option>
      <option value="BOOLEAN">Boolean</option>
      <option value="DATE">Date</option>
    </select>
    <button onclick={onAddVariable} disabled={busy || !newVarName.trim()}>
      {busy ? "…" : "Add variable"}
    </button>
  </div>

  {#if saved}
    <div class="sec sec-teal">Variables saved.</div>
  {/if}
  {#if error}
    <div class="sec sec-error">{error}</div>
  {/if}

  <table class="block-table">
    <caption class="sr-only">Variables in dataset {datasetId}</caption>
    <thead>
      <tr>
        <th scope="col">Name</th>
        <th scope="col">Type</th>
        <th scope="col">Label</th>
        <th scope="col">Measure</th>
        <th scope="col">Value Labels</th>
        <th scope="col">Missing</th>
        <th scope="col"></th>
      </tr>
    </thead>
    <tbody>
      {#each variables as v (v.name)}
        <tr>
          <td><strong>{v.name}</strong></td>
          <td>{v.type}</td>
          <td>
            <input
              type="text"
              value={edits[v.name]?.label ?? v.label ?? v.name}
              onfocus={() => edit(v.name)}
              oninput={(e) => {
                edit(v.name);
                edits[v.name].label = (e.target as HTMLInputElement).value;
              }}
            />
          </td>
          <td>
            <select
              value={edits[v.name]?.measure ?? v.measure ?? "nominal"}
              onchange={(e) => {
                edit(v.name);
                edits[v.name].measure = (e.target as HTMLSelectElement).value;
              }}
            >
              <option value="nominal">Nominal</option>
              <option value="ordinal">Ordinal</option>
              <option value="scale">Scale</option>
            </select>
          </td>
          <td>
            {#if v.value_labels}
              {Object.entries(v.value_labels).slice(0, 4).map(([k, lab]) => `${k} = ${lab}`).join(", ")}
              {Object.keys(v.value_labels).length > 4 ? ", …" : ""}
            {/if}
          </td>
          <td
            title={v.user_missing?.length
              ? "Declared user-missing codes (excluded from analyses, as in SPSS)"
              : undefined}
          >
            {v.missing ?? ""}
            {#if v.user_missing?.length}
              <span class="user-missing">
                ({v.user_missing.map((r) => (r.lo === r.hi ? `${r.lo}` : `${r.lo}–${r.hi}`)).join(", ")})
              </span>
            {/if}
          </td>
          <td>
            <button
              class="ghost small {confirmRemove === v.name ? 'danger' : ''}"
              title={confirmRemove === v.name ? "Click again to confirm removal" : "Remove variable"}
              onclick={() => requestRemoveVariable(v.name)}
            >
              {confirmRemove === v.name ? "Confirm?" : "Remove"}
            </button>
          </td>
        </tr>
      {/each}
    </tbody>
  </table>
</div>

<style>
  .user-missing {
    color: var(--muted);
    font-size: 0.85em;
  }
  .sr-only {
    position: absolute;
    width: 1px;
    height: 1px;
    padding: 0;
    margin: -1px;
    overflow: hidden;
    clip: rect(0 0 0 0);
    white-space: nowrap;
    border: 0;
  }
  .add-row {
    display: flex;
    gap: 8px;
    align-items: center;
    margin: 14px 0 6px;
  }

  .small {
    padding: 3px 10px;
    font-size: 12px;
  }
</style>
