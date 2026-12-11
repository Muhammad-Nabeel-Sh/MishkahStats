/**
 * Report rendering: one layout, many outputs.
 *
 * `layout()` turns a document into a flat list of printable items (title,
 * headings, paragraphs, numbered tables and figures, page breaks) with the
 * cells already formatted in the chosen number style. Every output renders
 * that same list, so the preview, HTML, print/PDF, Markdown, LaTeX and the
 * Word/PowerPoint payload sent to R cannot disagree about content, order,
 * numbering, captions or notes. `textSequence()` states that content as a
 * list of paragraphs; the tests hold the HTML and the Word file to it.
 */
import katex from "katex";
import { parseInline, parseMarkdown } from "../markdown.js";
import type { MarkdownInlinePart } from "../types";
import { tableText, type NumberStyle, type TableLike } from "../tableUtils";
import {
  collectCitations,
  noteText,
  numbering,
  pageInches,
  type PageSetup,
  type ReportBlock,
  type ReportDoc,
  type TableBlock,
  type TemplateId,
} from "./model";

// ── templates ────────────────────────────────────────────────────────────────

export interface Template {
  id: TemplateId;
  label: string;
  hint: string;
  /** CSS font stack for the preview, HTML and print. */
  cssFont: string;
  /** The font named in the Word file. */
  wordFont: string;
  sizePt: number;
  /** Line spacing of body text (tables and captions are single-spaced). */
  lineSpacing: number;
  /** APA: "Table 1" in bold on its own line, the title in italics below, figures captioned above.
   *  Plain: "Table 1. Title" on one line above tables, below figures. */
  captions: "apa" | "plain";
  headingPt: [number, number, number];
  titlePt: number;
}

export const TEMPLATES: Record<TemplateId, Template> = {
  apa: {
    id: "apa",
    label: "APA 7",
    hint: "Times New Roman 12 pt, double-spaced text, APA table and figure captions",
    cssFont: "'Times New Roman', Times, 'Liberation Serif', serif",
    wordFont: "Times New Roman",
    sizePt: 12,
    lineSpacing: 2,
    captions: "apa",
    headingPt: [12, 12, 12],
    titlePt: 12,
  },
  plain: {
    id: "plain",
    label: "Plain",
    hint: "Calibri 11 pt, 1.15 spacing, captions on one line",
    cssFont: "Calibri, Carlito, 'Segoe UI', Arial, sans-serif",
    wordFont: "Calibri",
    sizePt: 11,
    lineSpacing: 1.15,
    captions: "plain",
    headingPt: [16, 13, 11],
    titlePt: 20,
  },
};

export function template(id: TemplateId): Template {
  return TEMPLATES[id] ?? TEMPLATES.apa;
}

// ── layout ───────────────────────────────────────────────────────────────────

export interface Run {
  text: string;
  b?: boolean;
  i?: boolean;
  code?: boolean;
  tex?: boolean;
  href?: string;
}

export type LayoutItem =
  | { kind: "title"; blockId: string; text: string }
  | { kind: "heading"; blockId: string; level: 1 | 2 | 3; runs: Run[] }
  | { kind: "paragraph"; blockId: string; runs: Run[]; marker?: string; hanging?: boolean }
  | {
      kind: "table";
      blockId: string;
      label: string;
      caption: string;
      /** Header and body cells as displayed (may carry inline markdown). */
      columns: string[];
      rows: string[][];
      note: string;
      landscape: boolean;
    }
  | {
      kind: "figure";
      blockId: string;
      label: string;
      caption: string;
      png: string;
      widthIn: number;
      heightIn: number;
      note: string;
    }
  | { kind: "pagebreak"; blockId: string };

export const TITLE_ID = "__title";

/** Inline markdown → flat runs (bold/italic/code/tex flags; colour is dropped in print). */
export function runs(text: string): Run[] {
  return flatten(parseInline(String(text ?? "")));
}

export function plainRuns(rs: Run[]): string {
  return rs.map((r) => r.text).join("");
}

/** Inline markdown as plain text (what Word and CSV get). */
export function plain(text: string): string {
  return plainRuns(runs(text));
}

function tableLike(b: TableBlock): TableLike {
  return { title: b.caption, columns: b.columns, data: b.rows, cells: b.cells };
}

/** Paragraphs of a text block: one per line; - and 1. lines become list items. */
function textParagraphs(blockId: string, text: string): LayoutItem[] {
  const out: LayoutItem[] = [];
  for (const md of parseMarkdown(text)) {
    if (md.type === "li") {
      out.push({
        kind: "paragraph",
        blockId,
        runs: flatten(md.parts),
        marker: md.ordered ? `${md.num ?? 1}.` : "•",
      });
    } else if (md.type === "table") {
      out.push({ kind: "paragraph", blockId, runs: [{ text: [md.header, ...md.rows].map((r) => r.join("  ")).join(" / ") }] });
    } else if (md.type === "code") {
      out.push({ kind: "paragraph", blockId, runs: [{ text: md.code, code: true }] });
    } else {
      out.push({ kind: "paragraph", blockId, runs: flatten(md.parts) });
    }
  }
  return out;
}

function flatten(parts: MarkdownInlinePart[]): Run[] {
  const out: Run[] = [];
  const walk = (ps: MarkdownInlinePart[], fmt: Omit<Run, "text">) => {
    for (const p of ps) {
      if (p.kind === "text") out.push({ text: p.text, ...fmt });
      else if (p.kind === "code") out.push({ text: p.text, ...fmt, code: true });
      else if (p.kind === "inline" || p.kind === "display") out.push({ text: p.tex, ...fmt, tex: true });
      else if (p.kind === "bold") walk(p.parts, { ...fmt, b: true });
      else if (p.kind === "italic") walk(p.parts, { ...fmt, i: true });
      else if (p.kind === "link") walk(p.parts, { ...fmt, href: p.href });
      else if (p.kind === "color") walk(p.parts, fmt);
    }
  };
  walk(parts, {});
  return out;
}

/** The layout of one block (numbers and references come from the whole document). */
export function blockLayout(
  b: ReportBlock,
  ctx: { numbers: Map<string, string>; citations: string[]; style: NumberStyle },
): LayoutItem[] {
  switch (b.kind) {
    case "heading":
      return b.text.trim() ? [{ kind: "heading", blockId: b.id, level: b.level, runs: runs(b.text) }] : [];
    case "text":
      return textParagraphs(b.id, b.text);
    case "table": {
      const [columns, ...rows] = tableText(tableLike(b), ctx.style);
      return [{
        kind: "table",
        blockId: b.id,
        label: ctx.numbers.get(b.id) ?? "Table",
        caption: b.caption,
        columns,
        rows,
        note: noteText(b),
        landscape: Boolean(b.landscape),
      }];
    }
    case "figure":
      return [{
        kind: "figure",
        blockId: b.id,
        label: ctx.numbers.get(b.id) ?? "Figure",
        caption: b.caption,
        png: b.png,
        widthIn: b.widthIn,
        heightIn: b.heightIn,
        note: noteText(b),
      }];
    case "pagebreak":
      return [{ kind: "pagebreak", blockId: b.id }];
    case "references": {
      if (!ctx.citations.length) return [];
      return [
        { kind: "heading", blockId: b.id, level: 1, runs: [{ text: b.title || "References" }] },
        ...ctx.citations.map((c): LayoutItem => ({ kind: "paragraph", blockId: b.id, runs: runs(c), hanging: true })),
      ];
    }
  }
}

export function layout(doc: ReportDoc, style: NumberStyle): LayoutItem[] {
  const ctx = { numbers: numbering(doc.blocks), citations: collectCitations(doc.blocks), style };
  const out: LayoutItem[] = [];
  if (doc.title.trim()) out.push({ kind: "title", blockId: TITLE_ID, text: doc.title.trim() });
  for (const b of doc.blocks) out.push(...blockLayout(b, ctx));
  return out;
}

// ── the content contract ─────────────────────────────────────────────────────

const squash = (s: string) => s.replace(/\s+/g, " ").trim();

function captionLines(item: { label: string; caption: string }, t: Template): string[] {
  const cap = plain(item.caption);
  if (t.captions === "apa") return [item.label, cap];
  return [cap ? `${item.label}. ${cap}` : `${item.label}.`];
}

/**
 * The report's text, one entry per paragraph or table cell, in reading order.
 * HTML and Word must both produce exactly this (empty entries dropped).
 */
export function textSequence(items: LayoutItem[], templateId: TemplateId): string[] {
  const t = template(templateId);
  const out: string[] = [];
  for (const it of items) {
    if (it.kind === "title") out.push(it.text);
    else if (it.kind === "heading") out.push(plainRuns(it.runs));
    else if (it.kind === "paragraph") out.push((it.marker ? `${it.marker} ` : "") + plainRuns(it.runs));
    else if (it.kind === "table") {
      out.push(...captionLines(it, t));
      out.push(...it.columns.map(plain));
      for (const row of it.rows) out.push(...row.map(plain));
      if (it.note) out.push(`Note. ${plain(it.note)}`);
    } else if (it.kind === "figure") {
      out.push(...captionLines(it, t));
      if (it.note) out.push(`Note. ${plain(it.note)}`);
    }
  }
  return out.map(squash).filter(Boolean);
}

// ── HTML (preview, export, print) ────────────────────────────────────────────

export function esc(s: string): string {
  return String(s ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function texHtml(tex: string): string {
  try {
    // MathML renders natively (no KaTeX stylesheet needed in exported files).
    return katex.renderToString(tex, { throwOnError: false, strict: false, output: "mathml" });
  } catch {
    return esc(tex);
  }
}

export function runsHtml(rs: Run[]): string {
  return rs
    .map((r) => {
      let h = r.tex ? texHtml(r.text) : esc(r.text);
      if (r.code) h = `<code>${h}</code>`;
      if (r.i) h = `<em>${h}</em>`;
      if (r.b) h = `<strong>${h}</strong>`;
      return h;
    })
    .join("");
}

const inlineHtml = (text: string) => runsHtml(runs(text));

function captionHtml(it: { label: string; caption: string }, t: Template, kind: "table" | "figure"): string {
  if (t.captions === "apa") {
    return `<p class="rp-cap-num">${esc(it.label)}</p>` + (it.caption.trim() ? `<p class="rp-cap-title">${inlineHtml(it.caption)}</p>` : "");
  }
  return `<p class="rp-cap rp-cap-${kind}"><strong>${esc(it.label)}.</strong>${it.caption.trim() ? " " + inlineHtml(it.caption) : ""}</p>`;
}

function noteHtml(note: string): string {
  return note ? `<p class="rp-note"><em>Note.</em> ${inlineHtml(note)}</p>` : "";
}

/** One layout item as HTML (the preview and every HTML export use this). */
export function itemHtml(it: LayoutItem, t: Template): string {
  switch (it.kind) {
    case "title":
      return `<p class="rp-title">${esc(it.text)}</p>`;
    case "heading":
      return `<h${it.level} class="rp-h${it.level}">${runsHtml(it.runs)}</h${it.level}>`;
    case "paragraph": {
      const cls = it.hanging ? "rp-p rp-ref" : it.marker ? "rp-p rp-li" : "rp-p";
      const marker = it.marker ? `<span class="rp-marker">${esc(it.marker)} </span>` : "";
      return `<p class="${cls}">${marker}${runsHtml(it.runs)}</p>`;
    }
    case "table": {
      const head = `<thead><tr>${it.columns.map((c) => `<th>${inlineHtml(c)}</th>`).join("")}</tr></thead>`;
      const body = `<tbody>${it.rows
        .map((r) => `<tr>${r.map((c, i) => `<td${i ? ' class="rp-num"' : ""}>${inlineHtml(c)}</td>`).join("")}</tr>`)
        .join("")}</tbody>`;
      const inner = `${captionHtml(it, t, "table")}<table class="rp-table">${head}${body}</table>${noteHtml(it.note)}`;
      return `<div class="rp-block rp-table-block${it.landscape ? " rp-landscape" : ""}">${inner}</div>`;
    }
    case "figure": {
      const img = `<img class="rp-img" alt="${esc(plain(it.caption) || it.label)}" src="data:image/png;base64,${it.png}" style="width:${it.widthIn}in;max-width:100%">`;
      const cap = captionHtml(it, t, "figure");
      const body = t.captions === "apa" ? `${cap}${img}${noteHtml(it.note)}` : `${img}${cap}${noteHtml(it.note)}`;
      return `<div class="rp-block rp-figure-block">${body}</div>`;
    }
    case "pagebreak":
      return `<div class="rp-break" aria-label="Page break"></div>`;
  }
}

/** The report's stylesheet, scoped to `.rp`. `screen` draws pages; `print` sets up @page. */
export function reportCss(templateId: TemplateId, page: PageSetup, mode: "screen" | "print"): string {
  const t = template(templateId);
  const portrait = pageInches(page);
  const wide = pageInches(page, page.orientation !== "landscape");
  const size = `${page.size === "letter" ? "letter" : "A4"} ${page.orientation}`;
  const wideSize = `${page.size === "letter" ? "letter" : "A4"} ${page.orientation === "landscape" ? "portrait" : "landscape"}`;
  const m = page.marginIn;
  const headingAlign = t.captions === "apa" ? ["center", "left", "left"] : ["left", "left", "left"];
  const common =
    `.rp{font-family:${t.cssFont};font-size:${t.sizePt}pt;line-height:${t.lineSpacing};color:#000;}` +
    // Pin colours and backgrounds: the app's own heading, table and code styles must not leak in.
    `.rp h1,.rp h2,.rp h3,.rp p,.rp th,.rp td,.rp strong,.rp em,.rp code{color:#000;background:none;letter-spacing:normal;text-transform:none}` +
    `.rp code{padding:0;border:0}` +
    `.rp p{margin:0 0 ${t.captions === "apa" ? 0 : 6}pt}` +
    `.rp-title{font-size:${t.titlePt}pt;font-weight:bold;text-align:${t.captions === "apa" ? "center" : "left"};margin:0 0 12pt!important}` +
    [1, 2, 3]
      .map(
        (l) =>
          `.rp .rp-h${l}{font-size:${t.headingPt[l - 1]}pt;font-weight:bold;${l === 3 && t.captions === "apa" ? "font-style:italic;" : ""}` +
          `text-align:${headingAlign[l - 1]};margin:12pt 0 6pt;line-height:${t.lineSpacing};break-after:avoid}`,
      )
      .join("") +
    `.rp-li{padding-left:0.25in;text-indent:-0.25in}.rp-ref{padding-left:0.5in;text-indent:-0.5in}` +
    `.rp code{font-family:Consolas,'Courier New',monospace;font-size:0.92em}` +
    `.rp-block{margin:12pt 0;line-height:1.15;break-inside:avoid}` +
    `.rp-cap-num{font-weight:bold;margin:0!important}.rp-cap-title{font-style:italic;margin:0 0 4pt!important}` +
    `.rp-cap{margin:0 0 4pt!important}.rp-cap-figure{margin:4pt 0 0!important}` +
    `.rp-table{border-collapse:collapse;font-size:${Math.max(9, t.sizePt - 1)}pt;line-height:1.15}` +
    `.rp-table th{text-align:left;font-weight:bold;border-top:1.5px solid #000;border-bottom:1px solid #000;padding:3pt 10pt 3pt 0;vertical-align:bottom}` +
    `.rp-table td{padding:2pt 10pt 2pt 0;vertical-align:top}.rp-table td.rp-num{text-align:left}` +
    `.rp-table tbody tr:last-child td{border-bottom:1.5px solid #000}` +
    `.rp-note{font-size:${Math.max(9, t.sizePt - 2)}pt;margin:4pt 0 0!important;line-height:1.15}` +
    `.rp-img{display:block;margin:4pt 0}`;
  if (mode === "print") {
    const num = page.pageNumbers ? `@bottom-center{content:counter(page);font-family:${t.cssFont};font-size:10pt}` : "";
    return (
      `@page{size:${size};margin:${m}in;${num}}@page wide{size:${wideSize};margin:${m}in;${num}}` +
      `html,body{margin:0;background:#fff}` +
      common +
      (page.orientation === "portrait" ? `.rp-landscape{page:wide;break-before:page;break-after:page}` : "") +
      `.rp-break{break-after:page}`
    );
  }
  return (
    common +
    `.rp-page{background:#fff;width:${portrait.w}in;max-width:100%;box-sizing:border-box;padding:${m}in;` +
    `min-height:${Math.min(portrait.h, 4)}in;box-shadow:0 1px 4px rgba(0,0,0,.35);margin:0 auto}` +
    (page.orientation === "portrait" ? `.rp-landscape{width:${wide.w - 2 * m}in;max-width:none}` : "") +
    `.rp-break{border-top:1px dashed #9aa;margin:18pt -${m}in;position:relative}` +
    `.rp-break::after{content:'Page break';position:absolute;left:50%;top:-8pt;transform:translateX(-50%);` +
    `background:#fff;color:#788;font:10px sans-serif;padding:0 6px}`
  );
}

/** A complete standalone HTML file: `print` sets up pages and page numbers for Save as PDF. */
export function reportHtml(doc: ReportDoc, style: NumberStyle, mode: "file" | "print" = "file"): string {
  const t = template(doc.templateId);
  const body = layout(doc, style).map((it) => itemHtml(it, t)).join("\n");
  const css = reportCss(doc.templateId, doc.page, "print") + (mode === "file" ? screenFileCss(doc) : "");
  return (
    `<!doctype html><html lang="en"><head><meta charset="utf-8"><title>${esc(doc.title || "Report")}</title>` +
    `<style>${css}</style></head><body><main class="rp">${body}</main></body></html>`
  );
}

/** On screen, an exported file reads as a page; in print the @page rules apply. */
function screenFileCss(doc: ReportDoc): string {
  const p = pageInches(doc.page);
  return `@media screen{body{background:#e8e8e8;padding:24px}.rp{background:#fff;max-width:${p.w}in;margin:0 auto;` +
    `padding:${doc.page.marginIn}in;box-sizing:border-box;box-shadow:0 1px 4px rgba(0,0,0,.3)}.rp-landscape{overflow-x:auto}` +
    `.rp-break{border-top:1px dashed #aaa;margin:18pt 0}}`;
}

// ── Markdown ─────────────────────────────────────────────────────────────────

function runsMd(rs: Run[]): string {
  return rs
    .map((r) => {
      let s = r.tex ? `$${r.text}$` : r.code ? `\`${r.text}\`` : r.text;
      if (r.i) s = `*${s}*`;
      if (r.b) s = `**${s}**`;
      return s;
    })
    .join("");
}

export function reportMarkdown(doc: ReportDoc, style: NumberStyle): string {
  const t = template(doc.templateId);
  const cell = (c: string) => c.replace(/\|/g, "\\|").replace(/\n/g, " ");
  const cap = (it: { label: string; caption: string }) =>
    `**${it.label}.**${it.caption.trim() ? " " + it.caption.trim() : ""}`;
  const out: string[] = [];
  for (const it of layout(doc, style)) {
    if (it.kind === "title") out.push(`# ${it.text}`, "");
    else if (it.kind === "heading") out.push(`${"#".repeat(it.level + 1)} ${runsMd(it.runs)}`, "");
    else if (it.kind === "paragraph") {
      const marker = it.marker === "•" ? "- " : it.marker ? `${it.marker} ` : "";
      out.push(marker + runsMd(it.runs), marker ? "" : "");
    } else if (it.kind === "table") {
      out.push(cap(it), "");
      out.push(`| ${it.columns.map(cell).join(" | ")} |`, `|${it.columns.map(() => " --- ").join("|")}|`);
      for (const row of it.rows) out.push(`| ${row.map(cell).join(" | ")} |`);
      out.push("");
      if (it.note) out.push(`*Note.* ${it.note}`, "");
    } else if (it.kind === "figure") {
      const img = `![${plain(it.caption) || it.label}](data:image/png;base64,${it.png})`;
      if (t.captions === "apa") out.push(cap(it), "", img, "");
      else out.push(img, "", cap(it), "");
      if (it.note) out.push(`*Note.* ${it.note}`, "");
    } else if (it.kind === "pagebreak") out.push("---", "");
  }
  return out.join("\n").replace(/\n{3,}/g, "\n\n");
}

// ── LaTeX ────────────────────────────────────────────────────────────────────

export function texEscape(c: string): string {
  return c
    .replace(/\\/g, "\\textbackslash{}")
    .replace(/([&%$#_{}])/g, "\\$1")
    .replace(/~/g, "\\textasciitilde{}")
    .replace(/\^/g, "\\textasciicircum{}");
}

function runsTex(rs: Run[]): string {
  return rs
    .map((r) => {
      let s = r.tex ? `$${r.text}$` : texEscape(r.text);
      if (r.code) s = `\\texttt{${s}}`;
      if (r.i) s = `\\textit{${s}}`;
      if (r.b) s = `\\textbf{${s}}`;
      return s;
    })
    .join("");
}

const inlineTex = (text: string) => runsTex(runs(text));

/** The .tex source and the figure files it refers to (figure-1.png, …). */
export function reportLatex(doc: ReportDoc, style: NumberStyle): { tex: string; figures: { name: string; png: string }[] } {
  const items = layout(doc, style);
  const figures: { name: string; png: string }[] = [];
  const out = [
    "% Needs \\usepackage{booktabs}, \\usepackage{graphicx} and \\usepackage{pdflscape}.",
    "% Tables and figures carry \\label{tbl:<id>} / \\label{fig:<id>} for \\ref.",
    "",
  ];
  let list: "itemize" | "enumerate" | null = null;
  const closeList = () => {
    if (list) out.push(`\\end{${list}}`, "");
    list = null;
  };
  for (const it of items) {
    if (it.kind === "paragraph" && it.marker) {
      const want = it.marker === "•" ? "itemize" : "enumerate";
      if (list !== want) {
        closeList();
        out.push(`\\begin{${want}}`);
        list = want;
      }
      out.push(`  \\item ${runsTex(it.runs)}`);
      continue;
    }
    closeList();
    if (it.kind === "title") out.push(`\\begin{center}\\textbf{\\Large ${texEscape(it.text)}}\\end{center}`, "");
    else if (it.kind === "heading") {
      const cmd = ["section", "subsection", "subsubsection"][it.level - 1];
      out.push(`\\${cmd}*{${runsTex(it.runs)}}`, "");
    } else if (it.kind === "paragraph") {
      out.push(it.hanging ? `\\noindent\\hangindent=0.5in ${runsTex(it.runs)}` : runsTex(it.runs), "");
    } else if (it.kind === "table") {
      if (it.landscape) out.push("\\begin{landscape}");
      out.push("\\begin{table}[htbp]", "  \\centering", `  \\caption{${inlineTex(it.caption)}}`, `  \\label{tbl:${it.blockId}}`,
        `  \\begin{tabular}{l${"r".repeat(Math.max(0, it.columns.length - 1))}}`, "    \\toprule",
        `    ${it.columns.map(inlineTex).join(" & ")} \\\\`, "    \\midrule");
      for (const row of it.rows) out.push(`    ${row.map(inlineTex).join(" & ")} \\\\`);
      out.push("    \\bottomrule", "  \\end{tabular}");
      if (it.note) out.push(`  \\par\\smallskip\\footnotesize\\textit{Note.} ${inlineTex(it.note)}`);
      out.push("\\end{table}");
      if (it.landscape) out.push("\\end{landscape}");
      out.push("");
    } else if (it.kind === "figure") {
      const name = `figure-${figures.length + 1}.png`;
      figures.push({ name, png: it.png });
      out.push("\\begin{figure}[htbp]", "  \\centering",
        `  \\includegraphics[width=${it.widthIn.toFixed(2)}in]{${name}}`,
        `  \\caption{${inlineTex(it.caption)}}`, `  \\label{fig:${it.blockId}}`);
      if (it.note) out.push(`  \\par\\smallskip\\footnotesize\\textit{Note.} ${inlineTex(it.note)}`);
      out.push("\\end{figure}", "");
    } else if (it.kind === "pagebreak") out.push("\\clearpage", "");
  }
  closeList();
  return { tex: out.join("\n"), figures };
}

// ── Word / PowerPoint (rendered by R from this payload) ──────────────────────

export interface WordRun {
  text: string;
  b?: boolean;
  i?: boolean;
  code?: boolean;
}

/** What `export_report` (engine/r_scripts/reporting.R) receives: the layout in plain text and runs. */
export function reportPayload(doc: ReportDoc, style: NumberStyle) {
  const t = template(doc.templateId);
  const wordRuns = (rs: Run[]): WordRun[] =>
    rs.filter((r) => r.text).map((r) => ({ text: r.text, ...(r.b ? { b: true } : {}), ...(r.i ? { i: true } : {}), ...(r.code || r.tex ? { code: true } : {}) }));
  const blocks = layout(doc, style).map((it) => {
    switch (it.kind) {
      case "title":
        return { kind: "title", text: it.text };
      case "heading":
        return { kind: "heading", level: it.level, runs: wordRuns(it.runs) };
      case "paragraph":
        return { kind: "paragraph", marker: it.marker ?? "", hanging: Boolean(it.hanging), runs: wordRuns(it.runs) };
      case "table":
        return {
          kind: "table", label: it.label, caption: plain(it.caption),
          columns: it.columns.map(plain), rows: it.rows.map((r) => r.map(plain)),
          note: plain(it.note), landscape: it.landscape,
        };
      case "figure":
        return {
          kind: "figure", label: it.label, caption: plain(it.caption), image: it.png,
          width: it.widthIn, height: it.heightIn, note: plain(it.note),
        };
      case "pagebreak":
        return { kind: "pagebreak" };
    }
  });
  // Portrait dimensions; R applies the orientation (officer swaps them for landscape).
  const dims = pageInches(doc.page, false);
  return {
    title: doc.title,
    template: { font: t.wordFont, size: t.sizePt, line_spacing: t.lineSpacing, captions: t.captions, heading_pt: t.headingPt, title_pt: t.titlePt },
    page: { width: dims.w, height: dims.h, orientation: doc.page.orientation, margin: doc.page.marginIn, page_numbers: doc.page.pageNumbers },
    blocks,
  };
}

/** Every table of the report as CSV-ready tables, in order, with its number. */
export function reportTables(doc: ReportDoc): { label: string; block: TableBlock }[] {
  const nums = numbering(doc.blocks);
  return doc.blocks
    .filter((b): b is TableBlock => b.kind === "table")
    .map((b) => ({ label: nums.get(b.id) ?? "Table", block: b }));
}
