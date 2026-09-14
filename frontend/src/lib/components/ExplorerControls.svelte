<script lang="ts">
  import type { ExplorerCatalog } from "../api";
  import RichText from "./RichText.svelte";

  type Control =
    ExplorerCatalog["categories"][number]["graphs"][number]["controls"][number];

  let {
    controls,
    values,
    onchange,
  }: {
    controls: Control[];
    values: Record<string, unknown>;
    onchange: (c: Control, value: unknown) => void;
  } = $props();

  function labelize(name: string): string {
    return name.replace(/_/g, " ").replace(/\b\w/g, (m) => m.toUpperCase());
  }
</script>

<div class="controls">
  <div class="opt-title">Controls</div>
  {#each controls as c (c.name)}
    {#if c.kind === "number"}
      <label class="ctl">
        <span class="ctl-label">{labelize(c.name)}</span>
        <input
          type="number"
          min={c.min}
          max={c.max}
          step={c.step ?? 1}
          value={String(values[c.name] ?? "")}
          oninput={(e) =>
            onchange(c, Number((e.target as HTMLInputElement).value))}
        />
        {#if c.help}<small><RichText text={c.help} /></small>{/if}
      </label>
    {:else if c.kind === "boolean"}
      <label class="ctl row">
        <span class="ctl-label">{labelize(c.name)}</span>
        <input
          type="checkbox"
          checked={!!values[c.name]}
          onchange={(e) => onchange(c, (e.target as HTMLInputElement).checked)}
        />
      </label>
    {:else if c.kind === "select" || c.kind === "select_slider"}
      <label class="ctl">
        <span class="ctl-label">{labelize(c.name)}</span>
        <select
          value={String(values[c.name] ?? "")}
          onchange={(e) => {
            const raw = (e.target as HTMLSelectElement).value;
            onchange(c, typeof c.options?.[0] === "number" ? Number(raw) : raw);
          }}
        >
          {#each c.options ?? [] as o (String(o))}
            <option value={String(o)}>{String(o)}</option>
          {/each}
        </select>
        {#if c.help}<small><RichText text={c.help} /></small>{/if}
      </label>
    {/if}
  {/each}
</div>

<style>
  .controls {
    width: 100%;
    flex-shrink: 0;
    padding: 16px;
    border-radius: 14px;
    background: rgba(30, 32, 42, 0.4);
    border: 1px solid var(--border-soft);
    overflow-y: auto;
    display: flex;
    flex-direction: column;
    gap: 12px;
  }
  .opt-title {
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.1em;
    color: var(--muted);
  }
  .ctl {
    display: flex;
    flex-direction: column;
    gap: 4px;
    font-size: 13px;
  }
  .ctl.row {
    flex-direction: row;
    align-items: center;
    justify-content: space-between;
  }
  .ctl-label {
    font-size: 12px;
    color: var(--text);
  }
  .ctl small {
    font-size: 11px;
    color: var(--muted);
    line-height: 1.35;
  }
  .ctl input[type="number"],
  .ctl select {
    width: 100%;
    padding: 6px 8px;
    border-radius: 7px;
    background: rgba(255, 255, 255, 0.05);
    border: 1px solid var(--border-soft);
    color: var(--text);
    font-size: 13px;
  }
  .ctl input[type="checkbox"] {
    accent-color: #4da3ff;
  }
</style>
