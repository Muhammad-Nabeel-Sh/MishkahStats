<script lang="ts">
  import type { Block, Column, ImageBlock } from "../types";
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

  function tableTsv(b: Extract<Block, { type: "table" }>): string {
    const lines = [b.columns.map((c) => c.name).join("\t")];
    for (const row of b.data) {
      lines.push(row.map((cell, i) => formatCell(cell, b.columns[i])).join("\t"));
    }
    return lines.join("\n");
  }

  function tableCsv(b: Extract<Block, { type: "table" }>): string {
    const escape = (s: string) =>
      s.includes(",") || s.includes('"') || s.includes("\n")
        ? `"${s.replace(/"/g, '""')}"`
        : s;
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
                onclick={() => {
                  copyTsv(b);
                  copyOpen[j] = false;
                }}>Copy TSV</button
              >
              <button
                class="copy-item"
                onclick={() => {
                  copyCsv(b);
                  copyOpen[j] = false;
                }}>Copy CSV</button
              >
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
