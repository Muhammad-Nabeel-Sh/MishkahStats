<script lang="ts">
  import katex from "katex";

  let { text }: { text: string } = $props();

  type Part =
    | { kind: "text"; html: string }
    | { kind: "display"; tex: string; html: string }
    | { kind: "inline"; html: string }
    | { kind: "bold"; html: string }
    | { kind: "italic"; html: string }
    | { kind: "color"; color: string; html: string };

  type Block = { type: "p" | "li"; parts: Part[] };

  const TOKEN =
    /(\$\$[\s\S]+?\$\$)|(\$[^$\n]+?\$)|(\*\*(?:.+?)\*\*)|(\*(?!\s)[^*\n]+\*(?!\*))|(:orange\[[^\]]*\]|:green\[[^\]]*\]|:red\[[^\]]*\])/g;
  let modalTex = $state<string | null>(null);
  let copied = $state(false);

  const modalHtml = $derived(modalTex === null ? "" : latex(modalTex, true));

  $effect(() => {
    if (modalTex === null) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") closeModal();
    };
    window.addEventListener("keydown", onKey, true);
    return () => window.removeEventListener("keydown", onKey, true);
  });

  function escapeHtml(s: string): string {
    return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }

  function latex(tex: string, display: boolean): string {
    try {
      return katex.renderToString(tex, {
        displayMode: display,
        throwOnError: false,
        strict: false,
        output: "html",
      });
    } catch {
      return escapeHtml(tex);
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

  const INLINE_TOKEN =
    /(\$[^$\n]+?\$)|(\*(?!\s)[^*\n]+\*(?!\*))|(:orange\[[^\]]*\]|:green\[[^\]]*\]|:red\[[^\]]*\])/g;

  function colorCss(name: string): string {
    if (name === "green") return "var(--green)";
    if (name === "red") return "var(--accent)";
    return "var(--amber)";
  }

  /** Render inline markup within a single line (used for **bold** content too). */
  function richInline(s: string): string {
    const parts: string[] = [];
    let last = 0;
    for (const m of s.matchAll(INLINE_TOKEN)) {
      const idx = m.index ?? 0;
      if (idx > last) parts.push(escapeHtml(s.slice(last, idx)));
      const [full, inline, italic, color] = m;
      if (inline) {
        parts.push(latex(inline.slice(1, -1).trim(), false));
      } else if (italic) {
        parts.push(`<em>${richInline(italic.slice(1, -1))}</em>`);
      } else if (color) {
        const cm = color.match(/^:(\w+)\[([^\]]*)\]$/);
        const inner = cm?.[2] ?? "";
        parts.push(
          `<span class="rt-color" style="color:${colorCss(cm?.[1] ?? "orange")}">${richInline(inner)}</span>`,
        );
      }
      last = idx + full.length;
    }
    if (last < s.length) parts.push(escapeHtml(s.slice(last)));
    return parts.join("");
  }

  function tokenize(line: string): Part[] {
    const parts: Part[] = [];
    let last = 0;
    for (const m of line.matchAll(TOKEN)) {
      const idx = m.index ?? 0;
      if (idx > last) {
        parts.push({ kind: "text", html: escapeHtml(line.slice(last, idx)) });
      }
      const [full, display, inline, bold, italic, color] = m;
      if (display) {
        const tex = display.slice(2, -2).trim();
        parts.push({ kind: "display", tex, html: latex(tex, true) });
      } else if (inline) {
        parts.push({
          kind: "inline",
          html: latex(inline.slice(1, -1).trim(), false),
        });
      } else if (bold) {
        parts.push({ kind: "bold", html: richInline(bold.slice(2, -2)) });
      } else if (italic) {
        parts.push({ kind: "italic", html: richInline(italic.slice(1, -1)) });
      } else if (color) {
        const cm = color.match(/^:(\w+)\[([^\]]*)\]$/);
        const inner = cm?.[2] ?? color;
        parts.push({
          kind: "color",
          color: cm?.[1] ?? "orange",
          html: richInline(inner),
        });
      }
      last = idx + full.length;
    }
    if (last < line.length) {
      parts.push({ kind: "text", html: escapeHtml(line.slice(last)) });
    }
    return parts;
  }

  const blocks = $derived<Block[]>(
    (text ?? "")
      .split("\n")
      .map((raw) => raw.trim())
      .filter((l) => l !== "")
      .map((line) => {
        const isLi = line.startsWith("- ") || line.startsWith("* ");
        return {
          type: isLi ? "li" : "p",
          parts: tokenize(isLi ? line.slice(2) : line),
        } as Block;
      })
      .filter((b) => b.parts.length > 0),
  );
</script>

{#each blocks as b, bi (bi)}
  {#if b.type === "li"}
    <div class="rt-li">
      <span class="rt-bullet">•</span>
      <div class="rt-inner">
        {#each b.parts as p, pi (pi)}
          {#if p.kind === "display"}
            <div
              class="latex-block"
              role="button"
              tabindex="0"
              title="Click to enlarge"
              onclick={() => openModal(p.tex)}
              onkeydown={(e) => e.key === "Enter" && openModal(p.tex)}
            >
              <span class="latex-expand" aria-hidden="true">⤢</span>
              {@html p.html}
            </div>
          {:else if p.kind === "inline"}
            <span class="latex-inline">{@html p.html}</span>
          {:else if p.kind === "bold"}
            <strong>{@html p.html}</strong>
          {:else if p.kind === "italic"}
            <em>{@html p.html}</em>
          {:else if p.kind === "color"}
            <span
              class="rt-color"
              style="color: var(--{p.color === 'green'
                ? 'green'
                : p.color === 'red'
                  ? 'accent'
                  : 'amber'})">{@html p.html}</span
            >
          {:else}
            <span>{@html p.html}</span>
          {/if}
        {/each}
      </div>
    </div>
  {:else}
    <div class="rt-p">
      {#each b.parts as p, pi (pi)}
        {#if p.kind === "display"}
          <div
            class="latex-block"
            role="button"
            tabindex="0"
            title="Click to enlarge"
            onclick={() => openModal(p.tex)}
            onkeydown={(e) => e.key === "Enter" && openModal(p.tex)}
          >
            <span class="latex-expand" aria-hidden="true">⤢</span>
            {@html p.html}
          </div>
        {:else if p.kind === "inline"}
          <span class="latex-inline">{@html p.html}</span>
        {:else if p.kind === "bold"}
          <strong>{@html p.html}</strong>
        {:else if p.kind === "italic"}
          <em>{@html p.html}</em>
        {:else if p.kind === "color"}
          <span
            class="rt-color"
            style="color: var(--{p.color === 'green'
              ? 'green'
              : p.color === 'red'
                ? 'accent'
                : 'amber'})">{@html p.html}</span
          >
        {:else}
          <span>{@html p.html}</span>
        {/if}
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

  .latex-block {
    position: relative;
    margin: 8px 0;
    /* overflow-x: auto; */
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
    /* overflow-x: auto; */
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
    /* overflow-y: auto; */
  }

  .latex-copy {
    flex-shrink: 0;
    font-size: 13px;
    padding: 5px 12px;
  }
</style>
