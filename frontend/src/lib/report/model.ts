/**
 * The report builder's document model.
 *
 * A report is an ordered list of typed blocks. Everything else is derived from
 * it at render time: table and figure numbers, the references list, the preview,
 * and every export (HTML, print/PDF, Markdown, LaTeX, and Word/PowerPoint via R).
 * The engine stores the document as JSON (`/api/reports`) and in `.mishkah`.
 */
import type { CellFormat } from "../tableUtils";

export type TemplateId = "apa" | "plain";

export interface PageSetup {
  size: "a4" | "letter";
  orientation: "portrait" | "landscape";
  /** All four margins, in inches. */
  marginIn: number;
  pageNumbers: boolean;
}

/** Where a table or figure came from, kept complete so it can be traced (and later re-run). */
export interface SourceRef {
  kind: "output" | "curated" | "analysis" | "tabulation" | "datatable" | "calculator" | "figure" | "other";
  /** Human-readable origin, shown under the block in the editor. */
  label: string;
  testId?: string;
  datasetId?: string | null;
  params?: Record<string, unknown>;
  /** The Output log entry the table was taken from. */
  outputEntryId?: string;
  /** Which table of that result (0-based, counting table blocks only). */
  blockIndex?: number;
}

export interface TableColumnSpec {
  name: string;
  type?: string;
  format?: string;
}

export interface HeadingBlock {
  kind: "heading";
  id: string;
  level: 1 | 2 | 3;
  text: string;
}

export interface TextBlock {
  kind: "text";
  id: string;
  /** A small markdown subset: paragraphs, **bold**, *italic*, `code`, $tex$, - and 1. lists. */
  text: string;
  citations?: string[];
  source?: SourceRef;
}

export interface TableBlock {
  kind: "table";
  id: string;
  /** The title without its number ("Baseline characteristics"); the number is derived. */
  caption: string;
  /** The user's note, printed after the table's own footnote in the "Note." line. */
  note?: string;
  /** The table's own footnote from the analysis (conventions, adjustments). */
  footnote?: string | null;
  columns: TableColumnSpec[];
  /** Raw cell values ([low, high] for intervals), formatted at render time. */
  rows: unknown[][];
  cells?: Record<string, CellFormat>;
  /** Print this table on its own landscape page (wide regression tables). */
  landscape?: boolean;
  source: SourceRef;
  citations?: string[];
}

export interface FigureBlock {
  kind: "figure";
  id: string;
  caption: string;
  note?: string;
  /** A 300-dpi PNG, base64 without the data: prefix. */
  png: string;
  widthIn: number;
  heightIn: number;
  source: SourceRef;
  citations?: string[];
}

export interface PageBreakBlock {
  kind: "pagebreak";
  id: string;
}

/** A references list built from the citations of every analysis in the report. */
export interface ReferencesBlock {
  kind: "references";
  id: string;
  title: string;
}

export type ReportBlock =
  | HeadingBlock
  | TextBlock
  | TableBlock
  | FigureBlock
  | PageBreakBlock
  | ReferencesBlock;

export type BlockKind = ReportBlock["kind"];

export interface ReportDoc {
  id: string;
  version: 1;
  title: string;
  templateId: TemplateId;
  page: PageSetup;
  blocks: ReportBlock[];
}

export const DEFAULT_PAGE: PageSetup = { size: "a4", orientation: "portrait", marginIn: 1, pageNumbers: true };

export const PAGE_SIZES: Record<PageSetup["size"], { label: string; widthIn: number; heightIn: number }> = {
  a4: { label: "A4", widthIn: 210 / 25.4, heightIn: 297 / 25.4 },
  letter: { label: "US Letter", widthIn: 8.5, heightIn: 11 },
};

export function newId(prefix = "b"): string {
  return `${prefix}${Date.now().toString(36)}${Math.random().toString(36).slice(2, 7)}`;
}

export function newDoc(id = "main"): ReportDoc {
  return { id, version: 1, title: "Report", templateId: "apa", page: { ...DEFAULT_PAGE }, blocks: [] };
}

/** Page width and height in inches for the page setup (orientation applied). */
export function pageInches(page: PageSetup, landscape = page.orientation === "landscape"): { w: number; h: number } {
  const s = PAGE_SIZES[page.size] ?? PAGE_SIZES.a4;
  return landscape ? { w: s.heightIn, h: s.widthIn } : { w: s.widthIn, h: s.heightIn };
}

const NUMBER_PREFIX = /^\s*(?:table|figure|fig\.)\s*\d+[a-z]?\s*[.:—–-]?\s*/i;

/** "Table 2. Cox regression" → "Cox regression": numbers are derived, never stored. */
export function stripNumber(title: string): string {
  const out = title.replace(NUMBER_PREFIX, "");
  return out.trim() || title.trim();
}

/** Each table and figure's number, in document order (tables and figures counted apart). */
export function numbering(blocks: ReportBlock[]): Map<string, string> {
  const out = new Map<string, string>();
  let t = 0;
  let f = 0;
  for (const b of blocks) {
    if (b.kind === "table") out.set(b.id, `Table ${++t}`);
    else if (b.kind === "figure") out.set(b.id, `Figure ${++f}`);
  }
  return out;
}

/** Every distinct citation of the report's tables, figures and text blocks, in first-use order. */
export function collectCitations(blocks: ReportBlock[]): string[] {
  const seen = new Set<string>();
  const out: string[] = [];
  for (const b of blocks) {
    if (b.kind !== "table" && b.kind !== "figure" && b.kind !== "text") continue;
    for (const c of b.citations ?? []) {
      const key = c.trim();
      if (key && !seen.has(key)) {
        seen.add(key);
        out.push(key);
      }
    }
  }
  return out;
}

/** The "Note." text under a table or figure: its own footnote, then the user's note. */
export function noteText(b: TableBlock | FigureBlock): string {
  const parts = [b.kind === "table" ? b.footnote : null, b.note]
    .map((s) => (s ?? "").trim())
    .filter(Boolean);
  return parts.join(" ");
}

/** Accept any stored document, filling what an older or partial one lacks. */
export function normalizeDoc(raw: unknown): ReportDoc {
  const d = (raw && typeof raw === "object" ? raw : {}) as Partial<ReportDoc>;
  const base = newDoc(typeof d.id === "string" && d.id ? d.id : "main");
  const blocks = Array.isArray(d.blocks) ? d.blocks.filter(isBlock) : [];
  return {
    ...base,
    title: typeof d.title === "string" ? d.title : base.title,
    templateId: d.templateId === "plain" ? "plain" : "apa",
    page: { ...DEFAULT_PAGE, ...(d.page ?? {}) },
    blocks,
  };
}

function isBlock(b: unknown): b is ReportBlock {
  if (!b || typeof b !== "object") return false;
  const x = b as { kind?: unknown; id?: unknown };
  if (typeof x.id !== "string") return false;
  return ["heading", "text", "table", "figure", "pagebreak", "references"].includes(String(x.kind));
}
