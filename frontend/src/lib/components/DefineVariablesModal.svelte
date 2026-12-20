<script lang="ts">
  import { onMount, tick } from "svelte";
  import { get } from "svelte/store";
  import { createDataset } from "../api";
  import { backToPrompt, defineDraft, finishCreate } from "../launch";
  import {
    TYPE_HINTS,
    VAR_TYPES,
    hasErrors,
    newVariable,
    toCreateBody,
    validateDraft,
    withType,
    type DatasetDraft,
    type VarType,
  } from "../defineVariables";
  import { trapFocus } from "../focus-trap";

  let draft = $state<DatasetDraft>(structuredClone(get(defineDraft)));
  let selected = $state(0);
  let attempted = $state(false);
  let busy = $state(false);
  let engineError = $state("");
  let datasetInput: HTMLInputElement | undefined = $state();
  let nameInput: HTMLInputElement | undefined = $state();

  // Every edit lands in the store, so Back keeps the draft.
  $effect(() => {
    defineDraft.set($state.snapshot(draft));
  });

  const errors = $derived(attempted ? validateDraft(draft) : null);
  const current = $derived(draft.variables[selected]);
  const currentErrors = $derived(errors?.vars[selected]);
  const hasCategories = $derived(
    current.type === "nominal" || current.type === "ordinal" || current.type === "binary",
  );
  const isBinary = $derived(current.type === "binary");
  const count = $derived(draft.variables.length);

  onMount(() => datasetInput?.focus());

  async function addVariable() {
    draft.variables.push(newVariable());
    selected = draft.variables.length - 1;
    await tick();
    nameInput?.focus();
  }

  function removeVariable() {
    if (draft.variables.length <= 1) return;
    draft.variables.splice(selected, 1);
    selected = Math.min(selected, draft.variables.length - 1);
  }

  function setType(t: VarType) {
    draft.variables[selected] = withType(draft.variables[selected], t);
  }

  function addCategory() {
    const nums = current.categories
      .map((c) => c.code.trim())
      .filter((c) => /^-?\d+$/.test(c))
      .map(Number);
    const code = nums.length ? Math.max(...nums) + 1 : 1;
    current.categories.push({ code: String(code), label: "" });
  }

  async function create() {
    attempted = true;
    engineError = "";
    const found = validateDraft(draft);
    if (hasErrors(found)) {
      const first = found.vars.findIndex((v) => v.name || v.categories);
      if (first >= 0) selected = first;
      return;
    }
    busy = true;
    try {
      const meta = await createDataset(toCreateBody(draft));
      finishCreate(meta.id);
    } catch (e) {
      engineError = e instanceof Error ? e.message : String(e);
    } finally {
      busy = false;
    }
  }

  function onKey(e: KeyboardEvent) {
    if (e.key === "Escape") {
      if (busy || e.defaultPrevented) return;
      e.preventDefault();
      backToPrompt();
    }
  }
</script>

<svelte:window onkeydown={onKey} />

<div class="dv-backdrop" use:trapFocus>
  <div class="dv-modal" role="dialog" aria-modal="true" aria-labelledby="dv-title">
    <h4 id="dv-title">Define your variables</h4>
    <p class="sub">Add each thing you measured. You can change any of this later in Variable View.</p>

    <div class="f">
      <label for="dv-dataset">Dataset name</label>
      <input
        id="dv-dataset"
        class="in"
        style="width:220px"
        placeholder="My study"
        bind:this={datasetInput}
        bind:value={draft.name}
      />
      {#if errors?.datasetName}<span class="err">{errors.datasetName}</span>{/if}
    </div>

    <div class="body">
      <div class="list">
        {#each draft.variables as v, i}
          <button type="button" class="item" class:on={i === selected} onclick={() => (selected = i)}>
            <span class="nm">{v.name.trim() || "Untitled"}</span>
            <small>{VAR_TYPES.find((t) => t.id === v.type)?.label}</small>
            {#if errors?.vars[i]?.name || errors?.vars[i]?.categories}
              <span class="dot" aria-label="Has an error"></span>
            {/if}
          </button>
        {/each}
        <button type="button" class="add" onclick={addVariable}>+ Add variable</button>
      </div>

      <div class="form">
        <label for="dv-name">Name</label>
        <input id="dv-name" class="in w" bind:this={nameInput} bind:value={current.name} />
        {#if currentErrors?.name}<div class="err">{currentErrors.name}</div>{/if}

        <label for="dv-label">Label (optional)</label>
        <input id="dv-label" class="in w" bind:value={current.label} />

        <span class="lbl">Type</span>
        <div class="types">
          {#each VAR_TYPES as t}
            <button
              type="button"
              class="type"
              class:on={current.type === t.id}
              aria-pressed={current.type === t.id}
              onclick={() => setType(t.id)}>{t.label}</button
            >
          {/each}
        </div>
        <div class="hint">{TYPE_HINTS[current.type]}</div>

        {#if hasCategories}
          <span class="lbl">Categories</span>
          <div class="chips">
            {#each current.categories as c, ci}
              <span class="chip">
                <input class="ci code" aria-label="Category code" bind:value={c.code} />
                <span>=</span>
                <input class="ci" aria-label="Category label" bind:value={c.label} />
                {#if !isBinary}
                  <button
                    type="button"
                    class="x"
                    aria-label="Remove category"
                    onclick={() => current.categories.splice(ci, 1)}>✕</button
                  >
                {/if}
              </span>
            {/each}
            {#if !isBinary}
              <button type="button" class="link" onclick={addCategory}>+ Add</button>
            {/if}
          </div>
          {#if currentErrors?.categories}<div class="err">{currentErrors.categories}</div>{/if}
        {/if}

        <button type="button" class="link rm" disabled={count <= 1} onclick={removeVariable}>
          Remove variable
        </button>
      </div>
    </div>

    <div class="btns">
      <span>{count} {count === 1 ? "variable" : "variables"}</span>
      {#if engineError}<span class="err">{engineError}</span>{/if}
      <span class="right">
        <button type="button" class="b2" disabled={busy} onclick={() => !busy && backToPrompt()}>Back</button>
        <button type="button" class="b1" disabled={busy} onclick={create}>
          Create and open spreadsheet
        </button>
      </span>
    </div>
  </div>
</div>

<style>
  .dv-backdrop {
    position: fixed;
    inset: 0;
    z-index: 80;
    background: rgba(0, 0, 0, 0.55);
    display: flex;
    align-items: center;
    justify-content: center;
    padding-top: var(--chrome-top, 0px);
  }
  .dv-modal {
    width: 680px;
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
  .f { display: flex; gap: 10px; align-items: center; font-size: 12.5px; color: var(--muted); margin-bottom: 10px; }
  .in {
    background: var(--panel2);
    border: 1px solid var(--border);
    border-radius: 6px;
    padding: 5px 8px;
    color: var(--text);
    font: inherit;
    font-size: 12.5px;
  }
  .in.w { display: block; width: 240px; }
  .body { display: flex; gap: 16px; }
  .list { width: 170px; flex: none; border-right: 1px solid var(--border); padding-right: 10px; }
  .item {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 6px;
    width: 100%;
    padding: 6px 8px;
    margin-bottom: 3px;
    border: 0;
    border-radius: 6px;
    background: transparent;
    color: var(--text);
    font: inherit;
    font-size: 12.5px;
    text-align: left;
    cursor: pointer;
  }
  .item .nm { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .item small { color: var(--muted); font-size: 11px; margin-left: auto; }
  .item.on { background: var(--panel2); box-shadow: inset 3px 0 0 var(--accent); }
  .dot { width: 7px; height: 7px; border-radius: 50%; background: var(--danger); flex: none; }
  .add, .link {
    background: none;
    border: 0;
    padding: 6px 8px;
    color: var(--accent);
    font: inherit;
    font-size: 12.5px;
    cursor: pointer;
    text-align: left;
  }
  .form { flex: 1; min-width: 0; }
  .form label, .lbl { display: block; font-size: 12px; color: var(--muted); margin: 9px 0 4px; }
  .types { display: grid; grid-template-columns: repeat(4, auto); gap: 5px; justify-content: start; }
  .type {
    border: 1px solid var(--border);
    border-radius: 7px;
    padding: 4px 10px;
    font: inherit;
    font-size: 12px;
    background: transparent;
    color: var(--text);
    cursor: pointer;
  }
  .type.on { background: var(--accent-strong); border-color: var(--accent-strong); color: var(--text); }
  .hint { font-size: 11.5px; color: var(--muted); margin-top: 5px; }
  .chips { display: flex; flex-wrap: wrap; align-items: center; gap: 4px; }
  .chip {
    display: inline-flex;
    align-items: center;
    gap: 3px;
    background: var(--panel2);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 1px 6px;
    font-size: 11.5px;
  }
  .ci {
    background: transparent;
    border: 0;
    border-bottom: 1px solid var(--border);
    color: var(--text);
    font: inherit;
    font-size: 11.5px;
    width: 80px;
  }
  .ci.code { width: 30px; text-align: right; }
  .x { background: none; border: 0; color: var(--muted); cursor: pointer; font-size: 11px; padding: 0 2px; }
  .rm { margin-top: 12px; padding-left: 0; color: var(--muted); }
  .rm:disabled { opacity: 0.4; cursor: default; }
  .err { color: var(--danger); font-size: 11.5px; margin-top: 3px; }
  .btns { display: flex; justify-content: space-between; align-items: center; gap: 8px; margin-top: 14px; font-size: 12px; color: var(--muted); }
  .right { display: flex; gap: 8px; }
  .b1, .b2 { border-radius: 7px; padding: 6px 12px; font: inherit; font-size: 12.5px; cursor: pointer; }
  .b1 { background: var(--accent-strong); color: var(--text); border: 1px solid var(--accent-strong); }
  .b1:disabled { opacity: 0.6; cursor: default; }
  .b2 { background: var(--panel2); border: 1px solid var(--border); color: var(--text); }
</style>
