<script lang="ts">
  import { numberStyle } from "../stores";
  import { cellFormat, formatCell, tableText, tableToCsv, tableToTsv } from "../tableUtils";
  import type { Block, ImageBlock } from "../types";
  import FigureBlock from "./FigureBlock.svelte";
  import InlineText from "./InlineText.svelte";
  import RichText from "./RichText.svelte";

  interface Props {
    blocks: Block[];
    /** Prefix for figure render-cache keys (keeps exports unique per run). */
    cacheKey?: string;
    /** Render figures with their standard (white) background, as in a console. */
    plainFigures?: boolean;
  }

  let { blocks, cacheKey = "", plainFigures = false }: Props = $props();

  let copyOpen = $state<Record<number, boolean>>({});

  $effect(() => {
    const anyOpen = Object.values(copyOpen).some(Boolean);
    if (!anyOpen) return;
    const closeAll = () => {
      for (const k of Object.keys(copyOpen)) copyOpen[+k] = false;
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

  function isCallout(
    b: Block,
  ): b is Extract<Block, { type: "text" | "info" | "success" | "warning" | "error" }> {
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

  async function copyTsv(b: Extract<Block, { type: "table" }>) {
    const tsv = tableToTsv(b, $numberStyle);
    // Rich clipboard: Word, PowerPoint and Google Docs paste the HTML as a real
    // table with journal rules; plain-text targets get the tab-separated text.
    const esc = (t: string) => t.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
    const [header, ...rows] = tableText(b, $numberStyle);
    const cell = "padding:2pt 8pt 2pt 0;font-family:'Times New Roman',serif;font-size:10pt";
    const html =
      `<table style="border-collapse:collapse"><caption style="text-align:left;font-weight:bold">${esc(b.title ?? "")}</caption>` +
      `<tr>${header.map((h) => `<th style="${cell};text-align:left;border-top:1.5pt solid #000;border-bottom:0.75pt solid #000">${esc(h)}</th>`).join("")}</tr>` +
      rows.map((r, i) => `<tr>${r.map((c) => `<td style="${cell}${i === rows.length - 1 ? ";border-bottom:1.5pt solid #000" : ""}">${esc(c)}</td>`).join("")}</tr>`).join("") +
      `</table>${b.footnote ? `<p style="font-family:'Times New Roman',serif;font-size:9pt"><i>Note.</i> ${esc(b.footnote)}</p>` : ""}`;
    try {
      await navigator.clipboard.write([new ClipboardItem({
        "text/html": new Blob([html], { type: "text/html" }),
        "text/plain": new Blob([tsv], { type: "text/plain" }),
      })]);
    } catch {
      await navigator.clipboard.writeText(tsv);
    }
  }
  async function copyCsv(b: Extract<Block, { type: "table" }>) {
    await navigator.clipboard.writeText(tableToCsv(b));
  }
</script>

{#each blocks as b, j (j)}
  {#if isCallout(b)}
    <div class="sec {calloutSec(b.type)}"><RichText text={b.content} /></div>
  {:else if isTable(b)}
    <div class="card">
      <div class="block-head">
        <h4><InlineText text={b.title} /></h4>
        <div class="copy-dropdown">
          <button class="ghost small" onclick={() => (copyOpen[j] = !copyOpen[j])}>
            Copy ▾
          </button>
          {#if copyOpen[j]}
            <div class="copy-menu">
              <button
                class="copy-item"
                title="As shown: a formatted table in Word and PowerPoint, cells in Excel"
                onclick={() => {
                  copyTsv(b);
                  copyOpen[j] = false;
                }}>Copy as shown</button
              >
              <button
                class="copy-item"
                title="Comma-separated raw values at full precision"
                onclick={() => {
                  copyCsv(b);
                  copyOpen[j] = false;
                }}>Copy full precision (CSV)</button
              >
            </div>
          {/if}
        </div>
      </div>
      <div class="table-scroll">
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
          {#each b.data as row, ri}
            <tr>
              {#each row as cell, ci (ci)}
                <td>
                  <InlineText text={formatCell(cell, b.columns[ci], cellFormat(b, ri, ci), $numberStyle)} />
                </td>
              {/each}
            </tr>
          {/each}
        </tbody>
      </table>
      </div>
      {#if b.footnote}
        <div class="muted" style="margin-top: 8px"><InlineText text={b.footnote} /></div>
      {/if}
    </div>
  {:else if isFigure(b)}
    <FigureBlock block={b} cacheKey={`${cacheKey}${b.title}`} plain={plainFigures} />
  {:else if isImage(b)}
    <div class="figure">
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
  .result-head {
    display: flex;
    align-items: center;
    gap: 10px;
    margin: 6px 0 10px;
    font-size: 16px;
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
