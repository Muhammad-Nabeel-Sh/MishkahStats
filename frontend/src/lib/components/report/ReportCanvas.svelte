<script lang="ts">
  // The report as pages: each block is drawn by the same renderer as the HTML,
  // print/PDF and Word exports (report/render.ts), so what is seen here is what
  // is exported. Selecting a block opens its editor underneath it.
  import { tick } from "svelte";
  import { numberStyle } from "../../stores";
  import {
    collectCitations,
    newId,
    numbering,
    type BlockKind,
    type FigureBlock,
    type HeadingBlock,
    type ReportBlock,
    type TableBlock,
  } from "../../report/model";
  import { blockLayout, itemHtml, reportCss, template } from "../../report/render";
  import {
    duplicateBlock,
    insertBlocks,
    moveBlock,
    moveBlockTo,
    removeBlock,
    report,
    updateBlock,
  } from "../../report/store";

  let { selectedId = $bindable(null) }: { selectedId?: string | null } = $props();

  const doc = $derived($report);
  const tpl = $derived(template(doc.templateId));
  const ctx = $derived({
    numbers: numbering(doc.blocks),
    citations: collectCitations(doc.blocks),
    style: $numberStyle,
  });
  const css = $derived(reportCss(doc.templateId, doc.page, "screen"));

  function blockHtml(b: ReportBlock): string {
    return blockLayout(b, ctx).map((it) => itemHtml(it, tpl)).join("");
  }

  const KIND_LABEL: Record<BlockKind, string> = {
    heading: "Heading",
    text: "Text",
    table: "Table",
    figure: "Figure",
    pagebreak: "Page break",
    references: "References",
  };

  // ── inserting ──────────────────────────────────────────────────────────────
  let insertAt = $state<number | null>(null);
  const hasReferences = $derived(doc.blocks.some((b) => b.kind === "references"));

  async function insert(kind: "heading" | "text" | "pagebreak" | "references", at: number) {
    const id = newId();
    const block: ReportBlock =
      kind === "heading"
        ? { kind, id, level: 1, text: "" }
        : kind === "text"
          ? { kind, id, text: "" }
          : kind === "references"
            ? { kind, id, title: "References" }
            : { kind, id };
    insertBlocks([block], at);
    insertAt = null;
    selectedId = id;
    await tick();
    document.querySelector<HTMLElement>(`[data-edit-first="${id}"]`)?.focus();
  }

  // ── selecting ──────────────────────────────────────────────────────────────
  function select(id: string) {
    if (selectedId !== id) selectedId = id;
  }

  function onBlockKey(e: KeyboardEvent, b: ReportBlock) {
    const t = e.target as HTMLElement;
    if (t.closest("input, textarea, select")) return;
    if (e.altKey && (e.key === "ArrowUp" || e.key === "ArrowDown")) {
      e.preventDefault();
      moveBlock(b.id, e.key === "ArrowUp" ? -1 : 1);
      tick().then(() => document.querySelector<HTMLElement>(`[data-block="${b.id}"] .handle`)?.focus());
    } else if (e.key === "Escape") {
      selectedId = null;
    }
  }

  // ── dragging ───────────────────────────────────────────────────────────────
  let dragId = $state<string | null>(null);
  let dropIndex = $state<number | null>(null);

  function onDragStart(e: DragEvent, id: string) {
    dragId = id;
    e.dataTransfer?.setData("text/plain", id);
    if (e.dataTransfer) e.dataTransfer.effectAllowed = "move";
    const el = (e.currentTarget as HTMLElement).closest<HTMLElement>("[data-block]");
    if (el && e.dataTransfer) e.dataTransfer.setDragImage(el, 20, 20);
  }

  function onDragOver(e: DragEvent, i: number) {
    if (!dragId) return;
    e.preventDefault();
    const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
    dropIndex = e.clientY < r.top + r.height / 2 ? i : i + 1;
  }

  function onDrop(e: DragEvent) {
    if (!dragId || dropIndex == null) return;
    e.preventDefault();
    const from = doc.blocks.findIndex((b) => b.id === dragId);
    const to = dropIndex > from ? dropIndex - 1 : dropIndex;
    moveBlockTo(dragId, to);
    endDrag();
  }

  function endDrag() {
    dragId = null;
    dropIndex = null;
  }

  // ── editing helpers ────────────────────────────────────────────────────────
  function setFigureWidth(b: FigureBlock, w: number) {
    if (!(w > 0.5) || w > 12) return;
    updateBlock<FigureBlock>(b.id, { widthIn: w, heightIn: (b.heightIn * w) / b.widthIn });
  }

  function sourceText(b: TableBlock | FigureBlock): string {
    const s = b.source;
    const bits = [s.label];
    if (s.datasetId) bits.push(`dataset ${s.datasetId}`);
    return bits.filter(Boolean).join(" · ");
  }
</script>

<!-- The report's stylesheet (scoped to .rp), the same one the exports use. -->
{@html `<style>${css}</style>`}

<div class="canvas" role="list" aria-label="Report blocks">
  <div class="rp rp-page">
    {#if doc.title.trim()}
      <p class="rp-title">{doc.title}</p>
    {/if}

    {#if doc.blocks.length === 0}
      <div class="empty-doc">
        <p>This report is empty.</p>
        <p>
          Add tables from the panel on the left, or the <strong>Add to report</strong> buttons on the Output,
          Tabulation and Data Tables pages and in the graph builder's export. Write around them with headings and text:
        </p>
        <div class="empty-actions">
          <button class="ghost small" onclick={() => insert("heading", 0)}>+ Heading</button>
          <button class="ghost small" onclick={() => insert("text", 0)}>+ Text</button>
        </div>
      </div>
    {/if}

    {#each doc.blocks as b, i (b.id)}
      {@render inserter(i)}
      <!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
      <div
        class="blk blk-{b.kind}"
        class:selected={selectedId === b.id}
        class:dragging={dragId === b.id}
        class:drop-before={dropIndex === i && dragId !== b.id}
        class:drop-after={dropIndex === i + 1 && i === doc.blocks.length - 1}
        data-block={b.id}
        role="listitem"
        onclick={() => select(b.id)}
        onkeydown={(e) => onBlockKey(e, b)}
        ondragover={(e) => onDragOver(e, i)}
        ondrop={onDrop}
      >
        <div class="tools" aria-label="{KIND_LABEL[b.kind]} block tools">
          <button
            class="handle"
            draggable="true"
            title="Drag to move (or Alt+↑/↓)"
            aria-label="Move {KIND_LABEL[b.kind]} block (Alt+Up or Alt+Down)"
            ondragstart={(e) => onDragStart(e, b.id)}
            ondragend={endDrag}
            onclick={(e) => { e.stopPropagation(); select(b.id); }}
          >⠿</button>
          <span class="kind">{b.kind === "table" || b.kind === "figure" ? (ctx.numbers.get(b.id) ?? KIND_LABEL[b.kind]) : KIND_LABEL[b.kind]}</span>
          <button class="tool" title="Move up" aria-label="Move up" disabled={i === 0}
            onclick={(e) => { e.stopPropagation(); moveBlock(b.id, -1); }}>↑</button>
          <button class="tool" title="Move down" aria-label="Move down" disabled={i === doc.blocks.length - 1}
            onclick={(e) => { e.stopPropagation(); moveBlock(b.id, 1); }}>↓</button>
          <button class="tool" title="Duplicate" aria-label="Duplicate"
            onclick={(e) => { e.stopPropagation(); duplicateBlock(b.id); }}>⧉</button>
          <button class="tool danger" title="Remove" aria-label="Remove {KIND_LABEL[b.kind]} block"
            onclick={(e) => { e.stopPropagation(); if (selectedId === b.id) selectedId = null; removeBlock(b.id); }}>×</button>
        </div>

        {#if b.kind === "pagebreak"}
          <div class="rp-break" aria-label="Page break"></div>
        {:else}
          {@const html = blockHtml(b)}
          {#if html}
            {@html html}
          {:else if b.kind === "references"}
            <p class="placeholder">References — none of the analyses in this report cite sources yet.</p>
          {:else}
            <p class="placeholder">{b.kind === "heading" ? "Empty heading" : "Empty text"} — select to write.</p>
          {/if}
        {/if}

        {#if selectedId === b.id}
          <div class="edit" onclick={(e) => e.stopPropagation()} role="presentation">
            {#if b.kind === "heading"}
              <div class="row">
                <label class="f narrow"><span>Level</span>
                  <select value={b.level} onchange={(e) => updateBlock<HeadingBlock>(b.id, { level: Number(e.currentTarget.value) as 1 | 2 | 3 }, false)}>
                    <option value={1}>1</option><option value={2}>2</option><option value={3}>3</option>
                  </select>
                </label>
                <label class="f grow"><span>Heading</span>
                  <input data-edit-first={b.id} value={b.text} placeholder="Heading text"
                    oninput={(e) => updateBlock(b.id, { text: e.currentTarget.value })} />
                </label>
              </div>
            {:else if b.kind === "text"}
              <label class="f"><span>Text</span>
                <textarea data-edit-first={b.id} rows={Math.min(14, Math.max(4, b.text.split("\n").length + 1))}
                  value={b.text} placeholder="Write here. One paragraph per line."
                  oninput={(e) => updateBlock(b.id, { text: e.currentTarget.value })}></textarea>
              </label>
              <p class="hint">**bold**, *italic*, `code`, $\chi^2$ for maths; start lines with “- ” or “1. ” for lists.</p>
            {:else if b.kind === "table"}
              <label class="f"><span>Title ({ctx.numbers.get(b.id)} is numbered for you)</span>
                <input data-edit-first={b.id} value={b.caption}
                  oninput={(e) => updateBlock(b.id, { caption: e.currentTarget.value })} />
              </label>
              <label class="f"><span>Table footnote (from the analysis)</span>
                <textarea rows="2" value={b.footnote ?? ""}
                  oninput={(e) => updateBlock(b.id, { footnote: e.currentTarget.value })}></textarea>
              </label>
              <label class="f"><span>Your note (printed after the footnote)</span>
                <textarea rows="2" value={b.note ?? ""}
                  oninput={(e) => updateBlock(b.id, { note: e.currentTarget.value })}></textarea>
              </label>
              <label class="check">
                <input type="checkbox" checked={Boolean(b.landscape)} disabled={doc.page.orientation === "landscape"}
                  onchange={(e) => updateBlock<TableBlock>(b.id, { landscape: e.currentTarget.checked }, false)} />
                <span>Print on its own landscape page (wide tables)</span>
              </label>
              <p class="hint">From: {sourceText(b)}</p>
            {:else if b.kind === "figure"}
              <label class="f"><span>Title ({ctx.numbers.get(b.id)} is numbered for you)</span>
                <input data-edit-first={b.id} value={b.caption}
                  oninput={(e) => updateBlock(b.id, { caption: e.currentTarget.value })} />
              </label>
              <label class="f"><span>Note</span>
                <textarea rows="2" value={b.note ?? ""}
                  oninput={(e) => updateBlock(b.id, { note: e.currentTarget.value })}></textarea>
              </label>
              <label class="f narrow"><span>Width (in)</span>
                <input type="number" min="1" max="12" step="0.1" value={b.widthIn.toFixed(2)}
                  onchange={(e) => setFigureWidth(b, Number(e.currentTarget.value))} />
              </label>
              <p class="hint">From: {sourceText(b)}. The height follows the width.</p>
            {:else if b.kind === "references"}
              <label class="f"><span>Heading</span>
                <input data-edit-first={b.id} value={b.title}
                  oninput={(e) => updateBlock(b.id, { title: e.currentTarget.value })} />
              </label>
              <p class="hint">
                Lists the methods references of every analysis in the report, in order of first use
                ({ctx.citations.length} now). It updates as tables are added or removed.
              </p>
            {:else}
              <p class="hint">Starts a new page in Word and PDF.</p>
            {/if}
          </div>
        {/if}
      </div>
    {/each}
    {#if doc.blocks.length}{@render inserter(doc.blocks.length)}{/if}
  </div>
</div>

{#snippet inserter(at: number)}
  <div class="ins" class:open={insertAt === at}>
    {#if insertAt === at}
      <div class="ins-menu" role="menu" aria-label="Insert a block">
        <button role="menuitem" class="ghost small" onclick={() => insert("heading", at)}>Heading</button>
        <button role="menuitem" class="ghost small" onclick={() => insert("text", at)}>Text</button>
        <button role="menuitem" class="ghost small" onclick={() => insert("pagebreak", at)}>Page break</button>
        {#if !hasReferences}
          <button role="menuitem" class="ghost small" onclick={() => insert("references", at)}>References</button>
        {/if}
        <button class="ghost small" aria-label="Close" onclick={() => (insertAt = null)}>×</button>
      </div>
    {:else}
      <button class="ins-btn" title="Insert a heading, text, page break or references here"
        aria-label="Insert a block here" onclick={() => (insertAt = at)}>+</button>
    {/if}
  </div>
{/snippet}

<style>
  .canvas { padding: 8px 0 40px; overflow-x: auto; }
  .empty-doc { font-family: system-ui, sans-serif; font-size: 13px; line-height: 1.5; color: #555; text-align: center; padding: 24px 0; }
  .empty-actions { display: flex; gap: 8px; justify-content: center; }
  .empty-actions button { color: #234; border-color: #bbb; }

  .blk { position: relative; border-radius: 4px; outline: 1px solid transparent; outline-offset: 6px; transition: outline-color 0.1s; }
  .blk:hover { outline-color: rgba(76, 120, 168, 0.35); }
  .blk.selected { outline: 2px solid rgba(76, 120, 168, 0.8); }
  .blk.dragging { opacity: 0.4; }
  .blk.drop-before { box-shadow: 0 -4px 0 -1px #4c78a8; }
  .blk.drop-after { box-shadow: 0 4px 0 -1px #4c78a8; }

  .tools {
    position: absolute; top: -12px; right: -8px; z-index: 2;
    display: none; align-items: center; gap: 2px;
    background: #20222b; border: 1px solid #3c3f4a; border-radius: 7px; padding: 2px 4px;
    font: 12px system-ui, sans-serif; color: #ddd; line-height: 1;
  }
  .blk:hover .tools, .blk.selected .tools, .blk:focus-within .tools { display: flex; }
  .tools .kind { padding: 0 6px; color: #aab; }
  .tools button { background: none; border: 0; color: #ddd; padding: 3px 6px; border-radius: 4px; font-size: 12px; line-height: 1; }
  .tools button:hover:not(:disabled) { background: rgba(255, 255, 255, 0.1); }
  .tools button:disabled { opacity: 0.35; }
  .tools .handle { cursor: grab; font-size: 14px; }
  .tools .danger:hover { color: #ff8a80; }

  .placeholder { color: #8a8f99; font-style: italic; font-family: system-ui, sans-serif; font-size: 13px; margin: 6pt 0; }

  .edit {
    margin: 10px -12px 4px; padding: 10px 12px; border-radius: 8px;
    background: #1b1d25; color: var(--text); border: 1px solid #3c3f4a;
    font: 13px/1.4 system-ui, sans-serif; display: flex; flex-direction: column; gap: 8px;
  }
  .row { display: flex; gap: 8px; }
  .f { display: flex; flex-direction: column; gap: 3px; }
  .f > span { color: var(--muted); font-size: 11.5px; }
  .f.grow { flex: 1; }
  .f.narrow { width: 110px; }
  .f input, .f select, .f textarea {
    background: rgba(20, 21, 28, 0.85); border: 1px solid var(--border-soft); border-radius: 6px;
    color: var(--text); padding: 6px 8px; font: inherit;
  }
  .f textarea { resize: vertical; font-family: ui-monospace, Consolas, monospace; font-size: 12.5px; }
  .check { display: flex; gap: 8px; align-items: center; font-size: 12.5px; }
  .hint { margin: 0; color: var(--muted); font-size: 11.5px; }

  .ins { height: 14px; position: relative; display: flex; justify-content: center; align-items: center; margin: 2px 0; }
  .ins.open { height: auto; margin: 6px 0; }
  .ins-btn {
    opacity: 0; width: 22px; height: 22px; border-radius: 50%; padding: 0; line-height: 20px; font-size: 15px;
    background: #fff; color: #4c78a8; border: 1px solid #4c78a8; transition: opacity 0.1s;
  }
  .ins:hover .ins-btn, .ins-btn:focus-visible { opacity: 1; }
  .ins-menu {
    display: flex; gap: 4px; flex-wrap: wrap; justify-content: center;
    background: #20222b; border: 1px solid #3c3f4a; border-radius: 8px; padding: 4px;
  }
  .small { font-size: 12px; padding: 4px 9px; }
</style>
