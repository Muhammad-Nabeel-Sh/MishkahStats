<script lang="ts">
  import katex from "katex";
  import { parseInline } from "../markdown.js";
  import { latexModal } from "../latexModal.svelte";
  import type { MarkdownInlinePart } from "../types";

  let { text = "" }: { text?: string } = $props();

  const parts = $derived(parseInline(String(text ?? "")));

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
</script>

{#snippet part(p: MarkdownInlinePart)}
  {#if p.kind === "text"}
    {p.text}
  {:else if p.kind === "inline"}
    <span class="latex-inline">{@html latex(p.tex, false)}</span>
  {:else if p.kind === "display"}
    <span
      class="latex-inline latex-inline-display"
      role="button"
      tabindex="0"
      title="Click to enlarge"
      onclick={() => latexModal.open(p.tex)}
      onkeydown={(e) => e.key === "Enter" && latexModal.open(p.tex)}
    >{@html latex(p.tex, false)}</span>
  {:else if p.kind === "code"}
    <code>{p.text}</code>
  {:else if p.kind === "bold"}
    <strong>{#each p.parts as sub}{@render part(sub)}{/each}</strong>
  {:else if p.kind === "italic"}
    <em>{#each p.parts as sub}{@render part(sub)}{/each}</em>
  {:else if p.kind === "link"}
    <a href={p.href} target="_blank" rel="noopener">{#each p.parts as sub}{@render part(sub)}{/each}</a>
  {:else if p.kind === "color"}
    <span class="rt-color" style="color:{colorCss(p.color)}">{#each p.parts as sub}{@render part(sub)}{/each}</span>
  {/if}
{/snippet}

{#each parts as p, i (i)}
  {@render part(p)}
{/each}

<style>
  .latex-inline :global(.katex) {
    font-size: 1.02em;
  }

  .latex-inline-display {
    cursor: zoom-in;
    border-bottom: 1px dotted var(--muted);
    padding: 0 2px;
  }

  .latex-inline-display:focus-visible {
    outline: 1px solid var(--blue);
    border-radius: 3px;
  }
</style>