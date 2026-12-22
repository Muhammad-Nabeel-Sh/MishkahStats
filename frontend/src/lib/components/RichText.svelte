<script lang="ts">
  import katex from "katex";
  import { parseMarkdown, parseInline } from "../markdown.js";
  import { latexModal } from "../latexModal.svelte";
  import type { MarkdownInlinePart } from "../types";

  let { text }: { text: string } = $props();

  const blocks = $derived(parseMarkdown(text ?? ""));

  function latex(tex: string, display: boolean): string {
    try {
      return katex.renderToString(tex, {
        displayMode: display,
        throwOnError: false,
        strict: false,
        output: "html",
      });
    } catch {
      return tex;
    }
  }

  function colorCss(name: string): string {
    if (name === "green") return "var(--green)";
    if (name === "red") return "var(--accent)";
    return "var(--amber)";
  }

  function parseInlineCell(cell: string) {
    return parseInline(cell);
  }
</script>

{#snippet renderPart(p: MarkdownInlinePart)}
    {#if p.kind === "text"}
      {p.text}
    {:else if p.kind === "inline"}
      <span class="latex-inline">{@html latex(p.tex, false)}</span>
    {:else if p.kind === "display"}
      <div
        class="latex-block"
        role="button"
        tabindex="0"
        title="Click to enlarge"
        onclick={() => latexModal.open(p.tex)}
        onkeydown={(e) => e.key === "Enter" && latexModal.open(p.tex)}
      >
        <span class="latex-expand" aria-hidden="true">⤢</span>
        {@html latex(p.tex, true)}
      </div>
    {:else if p.kind === "code"}
      <code>{p.text}</code>
    {:else if p.kind === "bold"}
      <strong>{#each p.parts as sub}{@render renderPart(sub)}{/each}</strong>
    {:else if p.kind === "italic"}
      <em>{#each p.parts as sub}{@render renderPart(sub)}{/each}</em>
    {:else if p.kind === "link"}
      <a href={p.href} target="_blank" rel="noopener">{#each p.parts as sub}{@render renderPart(sub)}{/each}</a>
    {:else if p.kind === "color"}
      <span class="rt-color" style="color:{colorCss(p.color)}">{#each p.parts as sub}{@render renderPart(sub)}{/each}</span>
    {/if}
  {/snippet}

{#each blocks as b, bi (bi)}
  {#if b.type === "table"}
    <div class="table-scroll">
    <table class="block-table">
      <thead>
        <tr>
          {#each b.header as h}
            <th>{#each parseInlineCell(h) as sub}{@render renderPart(sub)}{/each}</th>
          {/each}
        </tr>
      </thead>
      <tbody>
        {#each b.rows as row}
          <tr>
            {#each row as c}
              <td>{#each parseInlineCell(c) as sub}{@render renderPart(sub)}{/each}</td>
            {/each}
          </tr>
        {/each}
      </tbody>
    </table>
    </div>
  {:else if b.type === "code"}
    <pre><code class={b.lang ? `language-${b.lang}` : ""}>{b.code}</code></pre>
  {:else if b.type === "li"}
    <div class="rt-li">
      <span class="rt-bullet">{b.ordered ? `${b.num}.` : "•"}</span>
      <div class="rt-inner">
        {#each b.parts as p, pi (pi)}
          {@render renderPart(p)}
        {/each}
      </div>
    </div>
  {:else if b.type === "h1" || b.type === "h2" || b.type === "h3"}
    <svelte:element this={b.type} class="rt-h">
      {#each b.parts as p, pi (pi)}
        {@render renderPart(p)}
      {/each}
    </svelte:element>
  {:else if b.type === "quote"}
    <blockquote class="rt-quote">
      {#each b.parts as p, pi (pi)}
        {@render renderPart(p)}
      {/each}
    </blockquote>
  {:else}
    <div class="rt-p">
      {#each b.parts as p, pi (pi)}
        {@render renderPart(p)}
      {/each}
    </div>
  {/if}
{/each}

<style>
  /* Printed data keeps its columns: a long line scrolls inside the box instead of wrapping. */
  pre code {
    white-space: pre;
  }

  .rt-p {
    margin: 0 0 8px;
    line-height: 1.6;
  }

  .rt-h {
    margin: 12px 0 6px;
    line-height: 1.3;
  }

  .rt-li {
    display: flex;
    gap: 8px;
    margin: 0 0 6px;
    line-height: 1.6;
  }

  .rt-bullet {
    flex-shrink: 0;
  }

  .rt-inner {
    flex: 1;
  }

  .rt-quote {
    margin: 8px 0;
    padding: 4px 14px;
    border-left: 3px solid var(--border-soft);
    color: var(--muted);
  }

  .latex-block {
    position: relative;
    margin: 8px 0;
    padding: 4px 8px 4px 0;
    border-radius: 6px;
    cursor: zoom-in;
    transition: background 0.12s ease;
    /* Long formulae scroll inside their box instead of spilling over the page
       (clicking still opens them full size). */
    max-width: 100%;
    overflow-x: auto;
    overflow-y: hidden;
  }

  .latex-block :global(.katex-display > .katex) {
    max-width: 100%;
  }

  .latex-block:hover {
    background: rgba(77, 163, 255, 0.07);
  }

  .latex-block:focus-visible {
    outline: 1px solid var(--blue);
  }

  .latex-block :global(.katex-display) {
    margin: 0;
  }

  .latex-expand {
    position: absolute;
    top: 2px;
    right: 4px;
    font-size: 12px;
    color: var(--muted);
    opacity: 0;
    transition: opacity 0.12s ease;
    pointer-events: none;
  }

  .latex-block:hover .latex-expand {
    opacity: 1;
  }

  .latex-inline :global(.katex) {
    font-size: 1.02em;
  }
</style>
