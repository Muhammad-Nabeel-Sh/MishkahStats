<script lang="ts">
  import { saveText } from "../download";
  import { onMount } from "svelte";
  import { calculate, getCalculatorSpec, importFile } from "../api";
  import { activeDatasetId, currentPage } from "../stores";
  import type { Block, Result } from "../types";
  import RichText from "./RichText.svelte";
  import InlineText from "./InlineText.svelte";
  import AddToReportButton from "./AddToReportButton.svelte";
  import { tablesFromResult } from "../report/blocks";

  let spec = $state<any>(null);
  let error = $state("");
  let running = $state(false);
  let creating = $state(false);

  let method = $state("");
  let values = $state<Record<string, any>>({});
  let result = $state<Result | null>(null);

  onMount(async () => {
    try {
      spec = await getCalculatorSpec("doe");
      const methods = Object.keys(spec?.methods ?? {});
      if (methods.length) selectMethod(methods[0]);
    } catch (e) {
      error = String(e);
    }
  });

  const methodDef = $derived(spec?.methods?.[method] ?? null);

  function defaultsFor(id: string): Record<string, any> {
    const m = spec?.methods?.[id];
    const out: Record<string, any> = {};
    for (const p of m?.params ?? []) out[p.name] = p.default;
    return out;
  }

  function selectMethod(id: string) {
    method = id;
    values = defaultsFor(id);
    result = null;
    error = "";
  }

  async function run() {
    running = true;
    error = "";
    try {
      result = await calculate("doe", { method, ...values });
    } catch (e) {
      error = String(e);
    } finally {
      running = false;
    }
  }

  function runSheet(): { columns: string[]; rows: unknown[][] } | null {
    const t = result?.blocks?.find(
      (b): b is Extract<Block, { type: "table" }> =>
        b.type === "table" && b.title === "Run sheet",
    );
    if (!t) return null;
    return { columns: t.columns.map((c) => c.name), rows: t.data };
  }

  function toCsv(): string | null {
    const rs = runSheet();
    if (!rs) return null;
    const esc = (s: string) =>
      s.includes(",") || s.includes('"') ? `"${s.replace(/"/g, '""')}"` : s;
    const lines = [rs.columns.map(esc).join(",")];
    for (const row of rs.rows) lines.push(row.map((c) => esc(String(c))).join(","));
    return lines.join("\n");
  }

  function downloadCsv() {
    const csv = toCsv();
    if (!csv) return;
    saveText(`doe_${method}.csv`, csv, "text/csv")
      .catch((e) => console.error("CSV export failed", e));
  }

  async function createDataset() {
    const csv = toCsv();
    if (!csv) return;
    creating = true;
    error = "";
    try {
      const meta = await importFile(new File([csv], `doe_${method}.csv`, {
        type: "text/csv",
      }));
      activeDatasetId.set((meta as any).id);
      currentPage.set("analyze");
    } catch (e) {
      error = String(e);
    } finally {
      creating = false;
    }
  }

  function sectionClass(block: Block): string {
    switch (block.type) {
      case "warning":
        return "sec-amber";
      case "error":
        return "sec-error";
      case "success":
        return "sec-teal";
      case "info":
        return "sec-blue";
      default:
        return "sec-slate";
    }
  }
</script>

<h2>Design of Experiments</h2>
<p class="hint">
  Generate factorial, fractional, Plackett-Burman, Box-Behnken and central
  composite run sheets — then download the CSV or create a dataset to analyse.
</p>

{#if error}
  <div class="sec sec-error">{error}</div>
{/if}

{#if !spec}
  <div class="sec sec-blue">Loading DOE methods…</div>
{:else}
  <div class="doe-grid">
    <div class="card">
      <h3>Design</h3>
      <label for="doe-method">Method</label>
      <select
        id="doe-method"
        value={method}
        onchange={(e) => selectMethod((e.target as HTMLSelectElement).value)}
      >
        {#each Object.entries(spec.methods) as [id, m] (id)}
          <option value={id}>{(m as any).label}</option>
        {/each}
      </select>

      {#each methodDef?.params ?? [] as p (p.name)}
        <label for={"doe-" + p.name}>{p.label}</label>
        {#if p.kind === "select"}
          <select id={"doe-" + p.name} bind:value={values[p.name]}>
            {#each p.options as o (o.value)}
              <option value={o.value}>{o.label}</option>
            {/each}
          </select>
        {:else if p.kind === "checkbox"}
          <label class="check-row">
            <input type="checkbox" bind:checked={values[p.name]} />
            <span>{p.label}</span>
          </label>
        {:else if p.kind === "text"}
          <input id={"doe-" + p.name} type="text" bind:value={values[p.name]} />
        {:else}
          <input
            id={"doe-" + p.name}
            type="number"
            bind:value={values[p.name]}
            min={p.min}
            max={p.max}
            step={p.step ?? 1}
          />
        {/if}
      {/each}

      <button onclick={run} disabled={running} style="margin-top: 14px">
        {running ? "Generating…" : "Generate design"}
      </button>
    </div>

    <div class="card">
      <h3>Design</h3>
      {#if !result}
        <div class="sec sec-blue">
          The run sheet will appear here once a design is generated.
        </div>
      {:else}
        <div class="actions">
          <AddToReportButton
            disabled={!result}
            build={() => (result ? tablesFromResult(result, { kind: "other", label: "Design of experiments" }) : [])}
          />
          <button class="secondary small" onclick={downloadCsv}>Download CSV</button>
          <button class="secondary small" onclick={createDataset} disabled={creating}>
            {creating ? "Creating…" : "Create dataset"}
          </button>
        </div>
        {#each result.blocks as block, i (i)}
          {#if block.type === "table"}
            <div class="table-wrap">
              {#if block.title}<h4 class="sec-title">{block.title}</h4>{/if}
              <table>
                <thead>
                  <tr>
                    {#each block.columns as col}
                      <th><InlineText text={col.name} /></th>
                    {/each}
                  </tr>
                </thead>
                <tbody>
                  {#each block.data as row}
                    <tr>
                      {#each row as cell}
                        <td><InlineText text={String(cell)} /></td>
                      {/each}
                    </tr>
                  {/each}
                </tbody>
              </table>
              {#if block.footnote}
                <p class="table-footnote"><InlineText text={block.footnote} /></p>
              {/if}
            </div>
          {:else if "content" in block}
            <div class="sec {sectionClass(block)}">
              <RichText text={String((block as { content: string }).content)} />
            </div>
          {/if}
        {/each}
      {/if}
    </div>
  </div>
{/if}

<style>
  .hint {
    color: var(--muted);
    font-size: 14px;
    margin-top: 4px;
  }
  .doe-grid {
    display: grid;
    grid-template-columns: minmax(300px, 0.8fr) minmax(360px, 1.2fr);
    gap: 18px;
    align-items: start;
  }
  label {
    display: block;
    font-size: 12px;
    color: var(--muted);
    margin: 10px 0 3px;
    text-transform: uppercase;
    letter-spacing: 0.03em;
  }
  .check-row {
    display: flex;
    align-items: center;
    gap: 8px;
    text-transform: none;
    letter-spacing: 0;
    font-size: 14px;
    color: var(--text);
  }
  select,
  input[type="number"],
  input[type="text"] {
    width: 100%;
  }
  .actions {
    display: flex;
    gap: 8px;
    margin-bottom: 10px;
  }
  .table-wrap {
    overflow-x: auto;
    margin: 8px 0 12px;
  }
  table {
    width: 100%;
    border-collapse: collapse;
    font-size: 13px;
  }
  th,
  td {
    border: 1px solid var(--border-soft);
    padding: 4px 8px;
    text-align: left;
  }
  th {
    background: var(--accent-soft, rgba(34, 211, 238, 0.12));
    font-weight: 600;
  }
  .table-footnote {
    color: var(--muted);
    font-size: 12px;
    margin: 4px 0 0;
  }
</style>
