/**
 * Shared markdown parser for the study-design content store.
 *
 * Pure, dependency-free, ESM. Produces a block AST that the Svelte layer
 * renders (KaTeX is applied in the component, not here).
 *
 * Supported block syntax: fenced code (```), GitHub tables, headings (#,
 * ##, ###), bullet lists (- / *), ordered lists (1. / 1)), blockquotes (>),
 * paragraphs.
 * Supported inline syntax: $...$ and $$...$$ (LaTeX, kept as tex tokens),
 * `code`, **bold**, *italic*, [link](url), :color[text].
 */

// The colour alternative is bracket-balanced (two nesting levels), so a span
// whose content contains brackets — very common in LaTeX, e.g.
// `:orange[$E[J] = 1$]` or `:orange[$[\hat{\pi}_L, \hat{\pi}_U]$]` — is kept
// intact instead of being cut at the first `]`.
const INLINE_RE =
  /(\$\$[\s\S]+?\$\$)|(\$[^$\n]+?\$)|(`[^`]+`)|(\*\*(?:.+?)\*\*)|(\*(?!\s)[^*\n]+\*(?!\*))|(\[[^\]]+\]\([^)\s]+\))|(:(?:orange|green|red)\[(?:[^\[\]]|\[(?:[^\[\]]|\[[^\[\]]*\])*\])*\])/g;

/**
 * Parse inline markdown in a single line into parts.
 * Part shapes:
 *   { kind: "text", text }
 *   { kind: "inline", tex } | { kind: "display", tex }
 *   { kind: "code", text }
 *   { kind: "bold", parts } | { kind: "italic", parts }
 *   { kind: "link", href, parts }
 *   { kind: "color", color, parts }
 */
export function parseInline(line) {
  line = String(line ?? "");
  const parts = [];
  let last = 0;
  for (const m of line.matchAll(INLINE_RE)) {
    const idx = m.index ?? 0;
    if (idx > last) parts.push({ kind: "text", text: line.slice(last, idx) });
    const [full, display, inline, code, bold, italic, link, color] = m;
    if (display) {
      parts.push({ kind: "display", tex: display.slice(2, -2).trim() });
    } else if (inline) {
      parts.push({ kind: "inline", tex: inline.slice(1, -1).trim() });
    } else if (code) {
      parts.push({ kind: "code", text: code.slice(1, -1) });
    } else if (bold) {
      parts.push({ kind: "bold", parts: parseInline(bold.slice(2, -2)) });
    } else if (italic) {
      parts.push({ kind: "italic", parts: parseInline(italic.slice(1, -1)) });
    } else if (link) {
      const lm = /^\[([^\]]+)\]\(([^)]+)\)$/.exec(link);
      const label = lm?.[1] ?? link;
      const href = lm?.[2] ?? "#";
      parts.push({ kind: "link", href, parts: parseInline(label) });
    } else if (color) {
      const cm = /^:(\w+)\[/.exec(color);
      parts.push({
        kind: "color",
        color: cm?.[1] ?? "orange",
        parts: parseInline(color.slice(color.indexOf("[") + 1, -1)),
      });
    }
    last = idx + full.length;
  }
  if (last < line.length) parts.push({ kind: "text", text: line.slice(last) });
  return parts;
}

function isTableSep(s) {
  const cells = s
    .split("|")
    .map((c) => c.trim())
    .filter((c) => c !== "");
  return cells.length > 0 && cells.every((c) => /^:?-+:?$/.test(c));
}

function isTableRow(s) {
  return s.split("|").length - 1 >= 2;
}

function tableCells(s) {
  return s
    .replace(/^\s*\|/, "")
    .replace(/\|\s*$/, "")
    .split("|")
    .map((c) => c.trim());
}

// A fenced code block is matched first (and left alone), so `$$` inside it is not a formula.
const DISPLAY_MATH_RE = /^[ \t]*```[^\n]*\n[\s\S]*?^[ \t]*```|\$\$([\s\S]+?)\$\$/gm;

/**
 * Parse a full markdown document into blocks.
 *
 * Display math (`$$ ... $$`) is extracted first, so it may span multiple
 * lines; the remaining text is parsed line-by-line.
 * Block shapes:
 *   { type: "p" | "h1" | "h2" | "h3" | "quote", parts }
 *   { type: "li", ordered, num, parts }
 *   { type: "table", header: string[], rows: string[][] }
 *   { type: "code", lang, code }
 */
export function parseMarkdown(text) {
  const src = String(text ?? "");
  const blocks = [];
  let last = 0;
  let m;
  DISPLAY_MATH_RE.lastIndex = 0;
  while ((m = DISPLAY_MATH_RE.exec(src)) !== null) {
    if (m[1] === undefined) continue;
    if (m.index > last) {
      blocks.push(...parseMarkdownLines(src.slice(last, m.index)));
    }
    blocks.push({ type: "p", parts: [{ kind: "display", tex: m[1].trim() }] });
    last = m.index + m[0].length;
  }
  if (last < src.length) blocks.push(...parseMarkdownLines(src.slice(last)));
  return blocks;
}

function parseMarkdownLines(text) {
  const lines = (text ?? "").split("\n");
  const blocks = [];
  let i = 0;
  const n = lines.length;

  while (i < n) {
    const raw = lines[i];
    const stripped = raw.trim();
    if (stripped === "") {
      i++;
      continue;
    }

    // Fenced code block
    if (stripped.startsWith("```")) {
      const lang = stripped.slice(3).trim();
      const buf = [];
      i++;
      while (i < n && !lines[i].trim().startsWith("```")) {
        buf.push(lines[i]);
        i++;
      }
      if (i < n) i++; // closing fence
      blocks.push({ type: "code", lang, code: buf.join("\n") });
      continue;
    }

    // GitHub table: header row followed by separator row
    const nxt = i + 1 < n ? lines[i + 1].trim() : "";
    if (isTableRow(stripped) && isTableSep(nxt)) {
      const header = tableCells(stripped);
      const rows = [];
      let j = i + 2;
      while (j < n && isTableRow(lines[j].trim())) {
        rows.push(tableCells(lines[j].trim()));
        j++;
      }
      blocks.push({ type: "table", header, rows });
      i = j;
      continue;
    }

    // Heading
    const hm = /^(#{1,3})\s+(.+)$/.exec(stripped);
    if (hm) {
      blocks.push({ type: `h${hm[1].length}`, parts: parseInline(hm[2]) });
      i++;
      continue;
    }

    // Blockquote (consecutive > lines)
    if (stripped.startsWith("> ")) {
      const buf = [];
      while (i < n && lines[i].trim().startsWith("> ")) {
        buf.push(lines[i].trim().slice(2));
        i++;
      }
      blocks.push({ type: "quote", parts: parseInline(buf.join(" ")) });
      continue;
    }

    // Lists (consecutive items of the same kind)
    const liMatch = /^(-|\*)\s+(.*)$/.exec(stripped);
    const olMatch = /^(\d+)[.)]\s+(.*)$/.exec(stripped);
    if (liMatch || olMatch) {
      const ordered = Boolean(olMatch);
      let num = 0;
      while (i < n) {
        const s2 = lines[i].trim();
        const lm = /^(-|\*)\s+(.*)$/.exec(s2);
        const om = /^(\d+)[.)]\s+(.*)$/.exec(s2);
        if (ordered && om) {
          num++;
          blocks.push({ type: "li", ordered: true, num, parts: parseInline(om[2]) });
          i++;
        } else if (!ordered && lm) {
          blocks.push({ type: "li", ordered: false, num: null, parts: parseInline(lm[2]) });
          i++;
        } else {
          break;
        }
      }
      continue;
    }

    // Paragraph
    blocks.push({ type: "p", parts: parseInline(stripped) });
    i++;
  }
  return blocks;
}

/** True when every text-ish part contains no leftover markdown tokens. */
export function assertClean(blocks) {
  const problems = [];
  const walkParts = (parts, where) => {
    for (const p of parts) {
      if (p.kind === "text") {
        if (/[*|#`]/.test(p.text)) problems.push(`${where}: raw token in text: ${JSON.stringify(p.text)}`);
        if (/\[[^\]]+\]\(/.test(p.text)) problems.push(`${where}: raw link in text`);
      } else if (p.kind === "bold" || p.kind === "italic" || p.kind === "link" || p.kind === "color") {
        walkParts(p.parts, `${where}>${p.kind}`);
      } else if (p.kind === "code") {
        // literal is fine
      }
    }
  };
  for (const b of blocks) {
    if (b.type === "table") {
      for (const cell of b.header) {
        if (/[*_`>#]/.test(cell) && !/^\*\*/.test(cell)) problems.push(`table header cell raw: ${JSON.stringify(cell)}`);
      }
    } else if (b.type === "code") {
      // literal code fine
    } else {
      walkParts(b.parts, b.type);
    }
  }
  return problems;
}
