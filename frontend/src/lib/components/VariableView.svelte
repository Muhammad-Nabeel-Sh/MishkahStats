<script lang="ts">
  import { updateVariables } from "../api";
  import type { VariableInfo } from "../../types";

  let {
    datasetId,
    variables,
  }: { datasetId: string; variables: VariableInfo[] } = $props();

  let edits = $state<Record<string, { label: string; measure: string }>>({});
  let busy = $state(false);
  let error = $state("");
  let saved = $state(false);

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
      window.dispatchEvent(new CustomEvent("variables-updated"));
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
  {#if saved}
    <div class="callout success">Variables saved.</div>
  {/if}
  {#if error}
    <div class="callout error">{error}</div>
  {/if}

  <table class="block-table">
    <thead>
      <tr>
        <th>Name</th>
        <th>Type</th>
        <th>Label</th>
        <th>Measure</th>
        <th>Value Labels</th>
        <th>Missing</th>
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
          <td>{v.missing ?? ""}</td>
        </tr>
      {/each}
    </tbody>
  </table>
</div>
