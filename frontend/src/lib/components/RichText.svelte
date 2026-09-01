<script lang="ts">
  import katex from "katex";
  import { parseMarkdown, parseInline } from "../markdown.js";

  let { text }: { text: string } = $props();

  let modalTex = $state<string | null>(null);
  let copied = $state(false);

  const blocks = $derived(parseMarkdown(text ?? ""));
  const modalHtml = $derived(modalTex === null ? "" : latex(modalTex, true));

  $effect(() => {
    if (modalTex === null) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") closeModal();
    };
    window.addEventListener("keydown", onKey, true);
    return () => window.removeEventListener("keydown", onKey, true);
  });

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

  function openModal(tex: string) {
    modalTex = tex;
    copied = false;
  }

  function closeModal() {
    modalTex = null;
  }

  async function copyTex() {
    if (modalTex === null) return;
    try {
      await navigator.clipboard.writeText(modalTex);
      copied = true;
      setTimeout(() => (copied = false), 1600);
    } catch {
      copied = false;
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

{#snippet renderPart(p)}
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
        onclick={() => openModal(p.tex)}
        onkeydown={(e) => e.key === "Enter" && openModal(p.tex)}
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

{#if modalTex !== null}
  <!-- svelte-ignore a11y_click_events_have_key_events a11y_no_static_element_interactions -->
  <div class="latex-backdrop" onclick={closeModal}>
    <div
      class="latex-modal"
      role="dialog"
      aria-modal="true"
      tabindex="-1"
      onclick={(e) => e.stopPropagation()}
    >
      <button class="latex-close" onclick={closeModal} title="Close (Esc)">
        ✕
      </button>
      <div class="latex-modal-body">{@html modalHtml}</div>
      <div class="latex-src-row">
        <pre class="latex-src">{modalTex}</pre>
        <button class="secondary latex-copy" onclick={copyTex}>
          {copied ? "Copied ✓" : "Copy LaTeX"}
        </button>
      </div>
    </div>
  </div>
{/if}

<style>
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

  .latex-backdrop {
    position: fixed;
    inset: 0;
    z-index: 1000;
    background: rgba(0, 0, 0, 0.65);
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 24px;
  }

  .latex-modal {
    position: relative;
    background: rgba(38, 39, 48, 0.22);
    -webkit-backdrop-filter: blur(20px) saturate(140%);
    backdrop-filter: blur(20px) saturate(140%);
    border: 1px solid rgba(255, 255, 255, 0.1);
    border-radius: 14px;
    padding: 28px 32px 18px;
    max-width: min(920px, 92vw);
    max-height: 86vh;
    box-shadow: 0 18px 60px rgba(0, 0, 0, 0.55);
  }

  .latex-close {
    position: absolute;
    top: 10px;
    right: 10px;
    background: transparent;
    border: none;
    color: var(--muted);
    font-size: 16px;
    cursor: pointer;
    padding: 4px 8px;
    border-radius: 6px;
  }

  .latex-close:hover {
    color: var(--text);
    background: rgba(255, 255, 255, 0.08);
  }

  .latex-modal-body {
    font-size: 26px;
    padding: 6px 0 4px;
  }

  .latex-modal-body :global(.katex-display) {
    margin: 0.35em 0;
  }

  .latex-src-row {
    margin-top: 14px;
    border-top: 1px solid var(--border-soft);
    padding-top: 10px;
    display: flex;
    gap: 12px;
    align-items: flex-start;
  }

  .latex-src {
    flex: 1;
    margin: 0;
    font-family: var(--font-mono);
    font-size: 13px;
    white-space: pre-wrap;
    word-break: break-word;
    color: var(--muted);
    max-height: 120px;
  }

  .latex-copy {
    flex-shrink: 0;
    font-size: 13px;
    padding: 5px 12px;
  }
</style>
