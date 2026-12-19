<script lang="ts">
  import { addColumn, removeColumns, updateVariables } from "../api";
  import type { VariableInfo } from "../types";
  import { MEASURE_FOR_TYPE, TYPE_HINTS, VAR_TYPES, kindOf, type VarType } from "../defineVariables";
  import MrSetsModal from "./MrSetsModal.svelte";
  import { datasetEdited, spreadsheetReload, variablesUpdated } from "../stores";

  let {
    datasetId,
    variables,
  }: { datasetId: string; variables: VariableInfo[] } = $props();

  let edits = $state<
    Record<
      string,
      { label: string; kind: VarType; value_labels: string; user_missing: string }
    >
  >({});
  let showSets = $state(false);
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

  function labelsText(value: Record<string, string> | null | undefined): string {
    return value
      ? Object.entries(value)
          .map(([code, label]) => `${code} = ${label}`)
          .join("; ")
      : "";
  }

  function parseLabels(text: string): Record<string, string> | null {
    const out: Record<string, string> = {};
    for (const part of text.split(/[;\n]+/)) {
      const piece = part.trim();
      if (!piece) continue;
      const at = piece.indexOf("=");
      if (at < 0) continue;
      const code = piece.slice(0, at).trim();
      const label = piece.slice(at + 1).trim();
      if (code && label) out[code] = label;
    }
    return Object.keys(out).length ? out : null;
  }

  function missingText(
    ranges: { lo: number | string; hi: number | string }[] | null | undefined,
  ): string {
    return ranges
      ? ranges
          .map((r) => (r.lo === r.hi ? `${r.lo}` : `${r.lo}:${r.hi}`))
          .join(", ")
      : "";
  }

  function parseMissing(
    text: string,
  ): { lo: number | string; hi: number | string }[] | null {
    const out: { lo: number | string; hi: number | string }[] = [];
    for (const part of text.split(/[;,\n]+/)) {
      const piece = part.trim();
      if (!piece) continue;
      const at = piece.indexOf(":");
      if (at > 0) {
        const loText = piece.slice(0, at).trim();
        const hiText = piece.slice(at + 1).trim();
        const lo = /^-?\d+(\.\d+)?$/.test(loText) ? Number(loText) : loText;
        const hi = /^-?\d+(\.\d+)?$/.test(hiText) ? Number(hiText) : hiText;
        if (loText && hiText) out.push({ lo, hi });
      } else {
        const value = /^-?\d+(\.\d+)?$/.test(piece) ? Number(piece) : piece;
        out.push({ lo: value, hi: value });
      }
    }
    return out.length ? out : null;
  }

  function edit(name: string) {
    const v = variables.find((x) => x.name === name);
    if (v && !edits[name]) {
      edits[name] = {
        label: v.label ?? name,
        kind: kindOf(v),
        value_labels: labelsText(v.value_labels),
        user_missing: missingText(v.user_missing),
      };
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
        kind: e.kind,
        // For an engine that predates types; a current one derives it from kind.
        measure: MEASURE_FOR_TYPE[e.kind] ?? undefined,
        value_labels: parseLabels(e.value_labels),
        user_missing: parseMissing(e.user_missing),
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
    <button class="ghost" onclick={() => (showSets = true)}>Multiple-response sets…</button>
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
        <th scope="col" title="How the values are stored">Storage</th>
        <th scope="col">Label</th>
        <th scope="col">Type</th>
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
              value={edits[v.name]?.kind ?? kindOf(v)}
              aria-label={`Type of ${v.name}`}
              title={TYPE_HINTS[edits[v.name]?.kind ?? kindOf(v)]}
              onchange={(e) => {
                edit(v.name);
                edits[v.name].kind = (e.target as HTMLSelectElement).value as VarType;
              }}
            >
              {#each VAR_TYPES as t (t.id)}
                <option value={t.id}>{t.label}</option>
              {/each}
            </select>
          </td>
          <td>
            <input
              type="text"
              value={edits[v.name]?.value_labels ?? labelsText(v.value_labels)}
              placeholder="1 = male; 2 = female"
              aria-label={`Value labels for ${v.name}`}
              onfocus={() => edit(v.name)}
              oninput={(e) => {
                edit(v.name);
                edits[v.name].value_labels = (e.target as HTMLInputElement).value;
              }}
            />
          </td>
          <td title="Blank count, then declared user-missing codes (excluded from analyses, as in SPSS)">
            <div class="missing-cell">
              <span class="user-missing">{v.missing ?? ""}</span>
              <input
                type="text"
                value={edits[v.name]?.user_missing ?? missingText(v.user_missing)}
                placeholder="-99, 999 or 90:99"
                aria-label={`User-missing codes for ${v.name}`}
                onfocus={() => edit(v.name)}
                oninput={(e) => {
                  edit(v.name);
                  edits[v.name].user_missing = (e.target as HTMLInputElement).value;
                }}
              />
            </div>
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

{#if showSets}
  <MrSetsModal {datasetId} {variables} onclose={() => (showSets = false)} />
{/if}

<style>
  .user-missing {
    color: var(--muted);
    font-size: 0.85em;
  }
  .missing-cell {
    display: grid;
    gap: 3px;
    min-width: 150px;
  }
  .missing-cell .user-missing {
    font-variant-numeric: tabular-nums;
  }
  .missing-cell input {
    padding: 3px 6px;
    font-size: 12px;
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
