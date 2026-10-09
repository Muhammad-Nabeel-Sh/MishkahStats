<script lang="ts">
  import { currentPage, runs, addReportSection } from "../stores";
  import { analyze } from "../api";
  import { plotlyPngCache } from "../plotlyCache";
  import type { Block, Column, ImageBlock, RunEntry } from "../types";
  import { tableToSection } from "../tableUtils";
  import FigureBlock from "./FigureBlock.svelte";
  import InlineText from "./InlineText.svelte";
  import RichText from "./RichText.svelte";
  import StepByStepPanel from "./StepByStepPanel.svelte";

  let collapsed = $state<Record<string, boolean>>({});
  let copyOpen = $state<Record<string, boolean>>({});

  // Two-step remove confirmation (second click within 5 s performs it).
  let confirmRemoveId = $state<string | null>(null);
  let confirmRemoveTimer: ReturnType<typeof setTimeout> | null = null;

  function requestRemove(entryId: string) {
    if (confirmRemoveId === entryId) {
      if (confirmRemoveTimer) clearTimeout(confirmRemoveTimer);
      confirmRemoveTimer = null;
      confirmRemoveId = null;
      runs.update((r) => r.filter((x) => x.id !== entryId));
      return;
    }
    confirmRemoveId = entryId;
    if (confirmRemoveTimer) clearTimeout(confirmRemoveTimer);
    confirmRemoveTimer = setTimeout(() => (confirmRemoveId = null), 5000);
  }

  function cancelConfirmRemove() {
    if (confirmRemoveTimer) clearTimeout(confirmRemoveTimer);
    confirmRemoveTimer = null;
    confirmRemoveId = null;
  }

  $effect(() => {
    const anyOpen = Object.values(copyOpen).some(Boolean);
    if (!anyOpen) return;
    const closeAll = () => {
      for (const k of Object.keys(copyOpen)) copyOpen[k] = false;
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") closeAll();
    };
    const onDown = (e: PointerEvent) => {
      const t = e.target as Element | null;
      if (t && t.closest?.(".copy-dropdown")) return;
      closeAll();
    };
    document.addEventListener("keydown", onKey);
    document.addEventListener("pointerdown", onDown);
    return () => {
      document.removeEventListener("keydown", onKey);
      document.removeEventListener("pointerdown", onDown);
    };
  });

  $effect(() => {
    if (confirmRemoveId) {
      const onKey = (e: KeyboardEvent) => {
        if (e.key === "Escape") cancelConfirmRemove();
      };
      window.addEventListener("keydown", onKey, true);
      return () => window.removeEventListener("keydown", onKey, true);
    }
  });

  function formatCell(value: unknown, col: Column | undefined): string {
    if (value == null) return "";
    if (typeof value === "string") return value;
    if (typeof value === "boolean") return value ? "true" : "false";
    if (typeof value === "number" && Number.isFinite(value)) {
      if (col?.type === "int") return String(Math.round(value));
      const fmt = col?.format ?? ".3f";
      const match = fmt.match(/\.(\d+)f/);
      if (match) {
        const digits = parseInt(match[1], 10);
        const isP = /^(p|p-?value|p_?value|sig\.?|asymp\. sig\.?|significance)$/i.test(
          (col?.name ?? "").trim(),
        );
        if (isP && value > 0 && value < 10 ** -digits) {
          return `< ${(10 ** -digits).toFixed(digits)}`;
        }
        return value.toFixed(digits);
      }
      return String(value);
    }
    return String(value);
  }

  function isCallout(b: Block): b is Extract<Block, { type: "text" | "info" | "success" | "warning" | "error" }> {
    return ["text", "info", "success", "warning", "error"].includes(b.type);
  }

  function isTable(b: Block): b is Extract<Block, { type: "table" }> {
    return b.type === "table";
  }

  function isFigure(b: Block): b is Extract<Block, { type: "figure" }> {
    return b.type === "figure";
  }

  function isImage(b: Block): b is ImageBlock {
    return b.type === "image";
  }

  function calloutSec(type: string): string {
    switch (type) {
      case "success":
        return "sec-teal";
      case "warning":
        return "sec-amber";
      case "error":
        return "sec-error";
      default:
        return "sec-blue";
    }
  }

  function tableTsv(b: Extract<Block, { type: "table" }>): string {
    const lines = [b.columns.map((c) => c.name).join("\t")];
    for (const row of b.data) {
      lines.push(row.map((cell, i) => formatCell(cell, b.columns[i])).join("\t"));
    }
    return lines.join("\n");
  }

  function tableCsv(b: Extract<Block, { type: "table" }>): string {
    const escape = (s: string) => s.includes(",") || s.includes('"') || s.includes("\n")
      ? `"${s.replace(/"/g, '""')}"` : s;
    const lines = [b.columns.map((c) => escape(c.name)).join(",")];
    for (const row of b.data) {
      lines.push(row.map((cell, i) => escape(formatCell(cell, b.columns[i]))).join(","));
    }
    return lines.join("\n");
  }

  async function copyTsv(b: Extract<Block, { type: "table" }>) {
    await navigator.clipboard.writeText(tableTsv(b));
  }

  async function copyCsv(b: Extract<Block, { type: "table" }>) {
    await navigator.clipboard.writeText(tableCsv(b));
  }

  function scrollToRun(id: string) {
    document.getElementById(`run-${id}`)?.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function addToReport(b: Extract<Block, { type: "table" }>, entry: RunEntry) {
    addReportSection(tableToSection(b, `output:${entry.testId}`));
    currentPage.set("reporting");
  }

  function addRunTablesToReport(entry: RunEntry) {
    let n = 0;
    for (const b of entry.result.blocks) {
      if (isTable(b)) {
        addReportSection(tableToSection(b, `output:${entry.testId}`));
        n += 1;
      }
    }
    if (n > 0) currentPage.set("reporting");
  }

  async function rerun(entry: RunEntry) {
    try {
      const result = await analyze({
        test_id: entry.testId,
        dataset_id: entry.datasetId,
        params: entry.params,
      });
      runs.update((r) =>
        r.map((e) => (e.id === entry.id ? { ...e, ts: Date.now(), result } : e))
      );
    } catch (e) {
      console.error("rerun failed", e);
    }
  }

  function exportHtml() {
    const parts: string[] = [
      "<!doctype html><html lang='en'><head><meta charset='utf-8'><style>",
      "body{font-family:sans-serif;background:#0e1117;color:#fafafa;padding:24px;font-size:14px}",
      "table{border-collapse:collapse;margin:10px 0 18px}",
      "th{text-align:left;border-bottom:2px solid #fafafa;padding:6px 14px 6px 0}",
      "td{border-bottom:1px solid #3c3f4a;padding:6px 14px 6px 0}",
      ".sec{border-left:4px solid #4da3ff;background:rgba(77,163,255,0.09);padding:14px 16px;border-radius:10px;margin:10px 0;font-size:15px;line-height:1.55}",
      ".sec-blue{border-left-color:#4da3ff}",
      ".sec-teal{border-left-color:#21c354;background:rgba(33,195,84,0.09)}",
      ".sec-amber{border-left-color:#ffa421;background:rgba(255,164,33,0.09)}",
      ".sec-error{border-left-color:#ff4b4b;background:rgba(255,75,75,0.09)}",
      ".head{font-size:17px;font-weight:600;margin:22px 0 4px}",
      ".muted{color:#a3a8b8;font-size:12px}",
      "</style></head><body>",
    ];
    for (const entry of $runs) {
      parts.push(
        `<div class="head">${escapeHtml(entry.result.title)}</div>`,
        `<div class="muted">${escapeHtml(entry.datasetId)} · ${new Date(entry.ts).toLocaleString()}${entry.result.cached ? " · cached" : ""}</div>`
      );
      for (const b of entry.result.blocks) {
        if (isCallout(b)) {
          parts.push(`<div class="sec ${calloutSec(b.type)}">${escapeHtml(b.content).replace(/\n/g, "<br>")}</div>`);
        } else if (isTable(b)) {
          parts.push(`<div class="head">${escapeHtml(b.title)}</div><table>`);
          parts.push("<tr>" + b.columns.map((c) => `<th>${escapeHtml(c.name)}</th>`).join("") + "</tr>");
          for (const row of b.data) {
            parts.push(
              "<tr>" +
                row.map((cell, i) => `<td>${escapeHtml(formatCell(cell, b.columns[i]))}</td>`).join("") +
                "</tr>"
            );
          }
          parts.push("</table>");
        } else if (isFigure(b)) {
          const img = plotlyPngCache.get(entry.id + b.title);
          if (img) {
            parts.push(`<div class="head">${escapeHtml(b.title)}</div><img src="${escapeHtml(img)}" style="max-width:700px" alt="">`);
          } else {
            parts.push(`<div class="head">${escapeHtml(b.title)}</div><div class="muted">(figure not rendered)</div>`);
          }
        }
      }
    }
    parts.push("</body></html>");
    downloadBlob(parts.join(""), "statistics-output.html", "text/html");
  }

  function escapeHtml(s: string): string {
    return s
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function downloadBlob(content: string, filename: string, type: string) {
    const blob = new Blob([content], { type });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
  }
</script>

<h2>Output</h2>

{#if $runs.length === 0}
  <div class="sec sec-blue">No results yet. Run an analysis from the Analyze tab.</div>
{:else}
  <div class="output-layout">
    <div class="tree">
      <div class="tree-head">
        Runs ({$runs.length})
        <button class="ghost small" onclick={exportHtml}>Export HTML</button>
      </div>
      {#each $runs as entry (entry.id)}
        <button
          class="tree-item"
          onclick={() => scrollToRun(entry.id)}
          onfocus={() => scrollToRun(entry.id)}
        >
          <span class="tree-title"><InlineText text={entry.result.title} /></span>
          <span class="muted">
            {entry.datasetId} · {new Date(entry.ts).toLocaleTimeString()}
            {entry.result.cached ? " · cached" : ""}
          </span>
        </button>
      {/each}
    </div>

    <div class="stream">
      {#each $runs as entry (entry.id)}
        <svelte:boundary>
          <div id={`run-${entry.id}`} class="run">
          <div class="result-head">
            <strong><InlineText text={entry.result.title} /></strong>
            {#if entry.result.cached}
              <span class="badge">cached</span>
            {/if}
            <span class="muted">
              {entry.datasetId} · {new Date(entry.ts).toLocaleString()}
            </span>
            <span class="spacer"></span>
            <button class="ghost small" onclick={() => addRunTablesToReport(entry)}>Add to report</button>
            <button class="ghost small" onclick={() => rerun(entry)}>Re-run</button>
            <button
              class="ghost small"
              onclick={() => (collapsed[entry.id] = !collapsed[entry.id])}
            >
              {collapsed[entry.id] ? "Expand" : "Collapse"}
            </button>
            <button
              class="ghost small {confirmRemoveId === entry.id ? 'danger' : ''}"
              onclick={() => requestRemove(entry.id)}
            >
              {confirmRemoveId === entry.id ? "Confirm remove?" : "Remove"}
            </button>
          </div>

          {#if !collapsed[entry.id]}
            {#each entry.result.blocks as b, j (`${entry.id}-${j}`)}
              {#if isCallout(b)}
                <div class="sec {calloutSec(b.type)}"><RichText text={b.content} /></div>
              {:else if isTable(b)}
                <div class="card">
                  <div class="block-head">
                    <h4><InlineText text={b.title} /></h4>
                    <div class="copy-dropdown">
                      <button class="ghost small" onclick={() => {
                        const key = `${entry.id}-${j}`;
                        copyOpen[key] = !copyOpen[key];
                      }}>
                        Copy ▾
                      </button>
                      {#if copyOpen[`${entry.id}-${j}`]}
                        <div class="copy-menu">
                          <button class="copy-item" onclick={() => { copyTsv(b); copyOpen[`${entry.id}-${j}`] = false; }}>Copy TSV</button>
                          <button class="copy-item" onclick={() => { copyCsv(b); copyOpen[`${entry.id}-${j}`] = false; }}>Copy CSV</button>
                        </div>
                      {/if}
                    </div>
                  </div>
                  <table class="block-table">
                    <caption class="sr-only">{b.title}</caption>
                    <thead>
                      <tr>
                        {#each b.columns as c, ci (ci)}
                          <th scope="col"><InlineText text={c.name} /></th>
                        {/each}
                      </tr>
                    </thead>
                    <tbody>
                      {#each b.data as row}
                        <tr>
                          {#each row as cell, ci (ci)}
                            <td><InlineText text={formatCell(cell, b.columns[ci])} /></td>
                          {/each}
                        </tr>
                      {/each}
                    </tbody>
                  </table>
                  {#if b.footnote}
                    <div class="muted" style="margin-top: 8px"><InlineText text={b.footnote} /></div>
                  {/if}
                </div>
              {:else if isFigure(b)}
                <FigureBlock block={b} cacheKey={`${entry.id}${b.title}`} />
              {:else if isImage(b)}
                <div class="run">
                  <div class="result-head"><strong>{b.title}</strong></div>
                  <img
                    class="out-image"
                    src={`data:${b.mime ?? "image/png"};base64,${b.base64}`}
                    alt={b.title}
                  />
                  {#if b.caption}<div class="muted" style="margin-top: 8px">{b.caption}</div>{/if}
                </div>
              {/if}
            {/each}

            {#if entry.result.steps?.length}
              <StepByStepPanel steps={entry.result.steps ?? null} />
            {/if}
          {/if}
          </div>

          {#snippet failed(error: unknown, reset: () => void)}
            <div class="run">
              <div class="result-head">
                <strong>Render error</strong>
                <span class="spacer"></span>
                <button class="ghost small" onclick={reset}>Retry render</button>
              </div>
              <div class="sec sec-error">This result contains a value that failed to render ({error instanceof Error ? error.message : String(error)}). Removing or re-running it clears the error.</div>
            </div>
          {/snippet}
        </svelte:boundary>
      {/each}
    </div>
  </div>
{/if}

<style>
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
  .output-layout {
    display: flex;
    gap: 18px;
    align-items: flex-start;
  }

  .tree {
    width: 250px;
    flex-shrink: 0;
    position: sticky;
    top: 0;
    display: flex;
    flex-direction: column;
    gap: 6px;
  }

  .tree-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    font-weight: 600;
    margin-bottom: 4px;
  }

  .tree-item {
    background: rgba(38, 39, 48, 0.5);
    -webkit-backdrop-filter: blur(8px);
    backdrop-filter: blur(8px);
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: var(--radius);
    padding: 8px 12px;
    text-align: left;
    display: flex;
    flex-direction: column;
    gap: 2px;
  }

  .tree-item:hover {
    border-color: var(--accent);
  }

  .tree-title {
    font-weight: 600;
    font-size: 13px;
  }

  .stream {
    flex: 1;
    min-width: 0;
  }

  .run {
    margin-bottom: 26px;
  }

  .result-head {
    display: flex;
    align-items: center;
    gap: 10px;
    margin: 6px 0 10px;
    font-size: 16px;
  }

  .badge {
    background: rgba(76, 120, 168, 0.25);
    color: #8fb8e8;
    border-radius: 20px;
    padding: 2px 10px;
    font-size: 11px;
  }

  .spacer {
    flex: 1;
  }

  .block-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
  }

  .muted {
    color: var(--muted);
    font-size: 12px;
  }

  .small {
    padding: 4px 10px;
    font-size: 12px;
  }

  pre {
    font-family: var(--font-mono);
    font-size: 13px;
    white-space: pre-wrap;
  }

  .copy-dropdown {
    position: relative;
  }

  .copy-menu {
    position: absolute;
    right: 0;
    top: 100%;
    background: var(--bg-elevated, #1e1e2e);
    border: 1px solid var(--border, #333);
    border-radius: 6px;
    padding: 4px 0;
    z-index: 100;
    min-width: 110px;
    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.4);
  }

  .copy-item {
    display: block;
    width: 100%;
    padding: 6px 12px;
    border: none;
    background: none;
    color: inherit;
    font-size: 12px;
    text-align: left;
    cursor: pointer;
  }

  .copy-item:hover {
    background: var(--bg-hover, rgba(255, 255, 255, 0.08));
  }

  .out-image {
    max-width: 100%;
    height: auto;
    display: block;
    margin: 8px auto 0;
    border-radius: 6px;
    background: #fff;
  }
</style>
