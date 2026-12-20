<script lang="ts">
  import { onMount } from "svelte";
  import { getMrSets, saveMrSets } from "../api";
  import { trapFocus } from "../focus-trap";
  import {
    MR_TYPES,
    describeSet,
    emptyDraft,
    listMode,
    toDraft,
    toSet,
    validateDraft,
    withSet,
    type MrDraft,
    type MrSet,
  } from "../mrSets";
  import type { VariableInfo } from "../types";

  let {
    datasetId,
    variables,
    onclose,
  }: { datasetId: string; variables: VariableInfo[]; onclose: () => void } = $props();

  let sets = $state<MrSet[]>([]);
  let loaded = $state(false);
  let loadFailed = $state(false);
  let busy = $state(false);
  let error = $state("");
  // null: showing the list; otherwise the set being edited (-1: a new one).
  let editing = $state<number | null>(null);
  let draft = $state<MrDraft>(emptyDraft());
  let nameInput: HTMLInputElement | undefined = $state();
  let closeBtn: HTMLButtonElement | undefined = $state();

  const others = $derived(sets.filter((_, i) => i !== editing));
  const problem = $derived(editing === null ? "" : validateDraft(draft, others));
  let attempted = $state(false);

  const mode = $derived(listMode(loaded, loadFailed, sets.length));

  // Editing stays off until the sets were read: saving after a failed load would replace them all.
  async function load() {
    loaded = false;
    loadFailed = false;
    error = "";
    try {
      sets = await getMrSets(datasetId);
    } catch (e) {
      loadFailed = true;
      error = e instanceof Error ? e.message : String(e);
    } finally {
      loaded = true;
    }
  }

  onMount(() => {
    closeBtn?.focus();
    void load();
  });

  async function startEdit(index: number) {
    editing = index;
    draft = index < 0 ? emptyDraft() : toDraft(sets[index]);
    attempted = false;
    error = "";
    await Promise.resolve();
    nameInput?.focus();
  }

  function toggle(name: string) {
    draft.variables = draft.variables.includes(name)
      ? draft.variables.filter((v) => v !== name)
      : [...draft.variables, name];
  }

  async function persist(next: MrSet[]): Promise<boolean> {
    busy = true;
    error = "";
    try {
      sets = await saveMrSets(datasetId, next);
      return true;
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
      return false;
    } finally {
      busy = false;
    }
  }

  async function applyEdit() {
    attempted = true;
    if (problem || editing === null) return;
    if (await persist(withSet(sets, editing, toSet(draft)))) editing = null;
  }

  async function remove(index: number) {
    await persist(sets.filter((_, i) => i !== index));
  }

  function onKey(e: KeyboardEvent) {
    if (e.key !== "Escape" || busy || e.defaultPrevented) return;
    e.preventDefault();
    if (editing !== null) editing = null;
    else onclose();
  }
</script>

<svelte:window onkeydown={onKey} />

<div class="mr-backdrop" use:trapFocus>
  <div class="mr-modal" role="dialog" aria-modal="true" aria-labelledby="mr-title">
    <h4 id="mr-title">Multiple-response sets</h4>
    <p class="sub">
      A set groups the variables that answer one "choose all that apply" question, so a table or
      chart can count them together.
    </p>

    {#if error}<div class="err" role="alert">{error}</div>{/if}

    {#if editing === null}
      {#if mode === "loading"}
        <p class="sub">Loading…</p>
      {:else if mode === "failed"}
        <div class="empty">
          <strong>The sets could not be loaded.</strong>
          <span>Nothing was changed. Try again before editing them.</span>
          <button type="button" class="b2" style="justify-self:start" onclick={load}>Retry</button>
        </div>
      {:else if mode === "empty"}
        <div class="empty">
          <strong>No sets yet.</strong>
          <span>
            Use a set when several variables are the choices of one question, for example
            "Which media do you use?" with one yes/no variable per medium.
          </span>
        </div>
      {:else}
        <ul class="sets">
          {#each sets as s, i (s.name)}
            <li>
              <div class="nm">
                <strong>{s.name}</strong>
                {#if s.label !== s.name}<span class="muted">{s.label}</span>{/if}
                {#if s.problem}<span class="err" role="alert">{s.problem}</span>{/if}
                <small>{describeSet(s)}: {s.variables.join(", ")}</small>
              </div>
              <button type="button" class="b2" disabled={busy} onclick={() => startEdit(i)}
                aria-label={`Edit set ${s.name}`}>Edit</button>
              <button type="button" class="b2" disabled={busy} onclick={() => remove(i)}
                aria-label={`Remove set ${s.name}`}>Remove</button>
            </li>
          {/each}
        </ul>
      {/if}
      <div class="btns">
        <button type="button" class="b1" disabled={busy || mode === "loading" || mode === "failed"}
          onclick={() => startEdit(-1)}>
          New set
        </button>
        <span class="right">
          <button type="button" class="b2" bind:this={closeBtn} onclick={onclose}>Close</button>
        </span>
      </div>
    {:else}
      <div class="form">
        <label for="mr-name">Set name</label>
        <input id="mr-name" class="in" bind:this={nameInput} bind:value={draft.name} />

        <label for="mr-label">Label (optional)</label>
        <input id="mr-label" class="in w" bind:value={draft.label} />

        <span class="lbl" id="mr-type-lbl">Type</span>
        <div class="types" role="group" aria-labelledby="mr-type-lbl">
          {#each MR_TYPES as t}
            <button type="button" class="type" class:on={draft.type === t.id}
              aria-pressed={draft.type === t.id} onclick={() => (draft.type = t.id)}>{t.label}</button>
          {/each}
        </div>
        <div class="hint">{MR_TYPES.find((t) => t.id === draft.type)?.hint}</div>

        {#if draft.type === "dichotomy"}
          <label for="mr-counted">Counted value</label>
          <input id="mr-counted" class="in" style="width:100px" bind:value={draft.counted} />
        {/if}

        <fieldset class="vars">
          <legend>Variables ({draft.variables.length} chosen)</legend>
          {#each variables as v (v.name)}
            <label class="chk">
              <input type="checkbox" checked={draft.variables.includes(v.name)}
                onchange={() => toggle(v.name)} />
              <span>{v.name}</span>
              {#if v.label && v.label !== v.name}<small>{v.label}</small>{/if}
            </label>
          {/each}
        </fieldset>
        {#if attempted && problem}<div class="err" role="alert">{problem}</div>{/if}
      </div>
      <div class="btns">
        <span class="right">
          <button type="button" class="b2" disabled={busy} onclick={() => (editing = null)}>Cancel</button>
          <button type="button" class="b1" disabled={busy} onclick={applyEdit}>
            {busy ? "Saving…" : "Save set"}
          </button>
        </span>
      </div>
    {/if}
  </div>
</div>

<style>
  .mr-backdrop {
    position: fixed;
    inset: 0;
    z-index: 80;
    background: rgba(0, 0, 0, 0.55);
    display: flex;
    align-items: center;
    justify-content: center;
    padding-top: var(--chrome-top, 0px);
  }
  .mr-modal {
    width: 560px;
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
  .muted, small { color: var(--muted); font-size: 11.5px; }
  .empty {
    display: grid;
    gap: 4px;
    padding: 14px;
    border: 1px dashed var(--border);
    border-radius: 8px;
    font-size: 12.5px;
    color: var(--muted);
  }
  .sets { list-style: none; margin: 0; padding: 0; display: grid; gap: 6px; }
  .sets li {
    display: flex;
    gap: 8px;
    align-items: center;
    padding: 8px 10px;
    background: var(--panel2);
    border-radius: 8px;
    font-size: 12.5px;
  }
  .nm { flex: 1; display: grid; gap: 2px; min-width: 0; overflow-wrap: anywhere; }
  .form { display: grid; gap: 6px; font-size: 12.5px; }
  .form label, .lbl { color: var(--muted); margin-top: 4px; }
  .in {
    background: var(--panel2);
    border: 1px solid var(--border);
    border-radius: 6px;
    padding: 5px 8px;
    color: var(--text);
    font: inherit;
    font-size: 12.5px;
  }
  .in.w { width: 100%; }
  .types { display: flex; gap: 6px; }
  .type {
    padding: 4px 10px;
    border: 1px solid var(--border);
    border-radius: 6px;
    background: var(--panel2);
    color: var(--text);
    font: inherit;
    font-size: 12.5px;
    cursor: pointer;
  }
  .type.on { border-color: var(--accent); box-shadow: inset 0 0 0 1px var(--accent); }
  .hint { color: var(--muted); font-size: 11.5px; }
  .vars {
    margin: 6px 0 0;
    padding: 6px 10px;
    border: 1px solid var(--border);
    border-radius: 8px;
    max-height: 200px;
    overflow: auto;
  }
  .vars legend { color: var(--muted); padding: 0 4px; }
  .chk { display: flex; gap: 8px; align-items: center; margin: 0; padding: 2px 0; color: var(--text); }
  .err { color: var(--danger); font-size: 12.5px; margin: 6px 0; }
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
  button:disabled { opacity: 0.55; cursor: default; }
</style>
