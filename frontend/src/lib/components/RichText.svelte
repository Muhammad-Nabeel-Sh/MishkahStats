<script lang="ts">
  import katex from "katex";

  let { text }: { text: string } = $props();

  type Part =
    | { kind: "text"; html: string }
    | { kind: "display"; html: string }
    | { kind: "inline"; html: string }
    | { kind: "bold"; html: string }
    | { kind: "color"; color: string; html: string };

  type Block = { type: "p" | "li"; parts: Part[] };

  const TOKEN =
    /(\$\$[\s\S]+?\$\$)|(\$[^$\n]+?\$)|(\*\*[^*]+\*\*)|(:orange\[[^\]]*\]|:green\[[^\]]*\]|:red\[[^\]]*\])/g;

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

  function tokenize(line: string): Part[] {
    const parts: Part[] = [];
    let last = 0;
    for (const m of line.matchAll(TOKEN)) {
      const idx = m.index ?? 0;
      if (idx > last) {
        parts.push({ kind: "text", html: escapeHtml(line.slice(last, idx)) });
      }
      const [full, display, inline, bold, color] = m;
      if (display) {
        parts.push({
          kind: "display",
          html: latex(display.slice(2, -2).trim(), true),
        });
      } else if (inline) {
        parts.push({
          kind: "inline",
          html: latex(inline.slice(1, -1).trim(), false),
        });
      } else if (bold) {
        parts.push({ kind: "bold", html: escapeHtml(bold.slice(2, -2)) });
      } else if (color) {
        const cm = color.match(/^:(\w+)\[([^\]]*)\]$/);
        const inner = cm?.[2] ?? color;
        if (inner.includes("$")) {
          parts.push({
            kind: "inline",
            html: latex(
              `\\textcolor{${cm?.[1] ?? "orange"}}{${inner.replaceAll("$", "")}}`,
              false
            ),
          });
        } else {
          parts.push({
            kind: "color",
            color: cm?.[1] ?? "orange",
            html: escapeHtml(inner),
          });
        }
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
      .filter((b) => b.parts.length > 0)
  );
</script>

{#each blocks as b, bi (bi)}
  {#if b.type === "li"}
    <div class="rt-li">
      <span class="rt-bullet">•</span>
      <div class="rt-inner">
        {#each b.parts as p, pi (pi)}
          {#if p.kind === "display"}
            <div class="latex-block">{@html p.html}</div>
          {:else if p.kind === "inline"}
            <span class="latex-inline">{@html p.html}</span>
          {:else if p.kind === "bold"}
            <strong>{@html p.html}</strong>
          {:else if p.kind === "color"}
            <span class="rt-color" style="color: var(--{p.color === 'green' ? 'green' : p.color === 'red' ? 'accent' : 'amber'})"
              >{@html p.html}</span>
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
          <div class="latex-block">{@html p.html}</div>
        {:else if p.kind === "inline"}
          <span class="latex-inline">{@html p.html}</span>
        {:else if p.kind === "bold"}
          <strong>{@html p.html}</strong>
        {:else if p.kind === "color"}
          <span class="rt-color" style="color: var(--{p.color === 'green' ? 'green' : p.color === 'red' ? 'accent' : 'amber'})"
            >{@html p.html}</span>
        {:else}
          <span>{@html p.html}</span>
        {/if}
      {/each}
    </div>
  {/if}
{/each}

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
    margin: 8px 0;
    overflow-x: auto;
    padding: 4px 0;
  }

  .latex-block :global(.katex-display) {
    margin: 0;
  }

  .latex-inline :global(.katex) {
    font-size: 1.02em;
  }
</style>
