/**
 * The open report: a single `ReportDoc` in a store, with undo/redo, saved to
 * the engine (and so to `.mishkah`) a moment after each change.
 *
 * Any page may add tables and figures (`addTablesFromResult`, `addFigure`)
 * before the saved report has loaded; those blocks are kept after the saved
 * ones when it arrives, as the Output log does (outputSync.ts).
 */
import { get, writable } from "svelte/store";
import { getReports, putReport } from "../api";
import type { TableLike } from "../tableUtils";
import {
  newDoc,
  newId,
  normalizeDoc,
  stripNumber,
  type FigureBlock,
  type PageSetup,
  type ReportBlock,
  type ReportDoc,
  type SourceRef,
  type TableBlock,
  type TemplateId,
} from "./model";

export const report = writable<ReportDoc>(newDoc());

/** Last error saving the report (null when saved). */
export const reportSyncError = writable<string | null>(null);

// ── undo / redo ──────────────────────────────────────────────────────────────

const LIMIT = 100;
let past: ReportDoc[] = [];
let future: ReportDoc[] = [];
let lastKey: string | null = null;
let lastAt = 0;
export const history = writable({ canUndo: false, canRedo: false });

function publishHistory() {
  history.set({ canUndo: past.length > 0, canRedo: future.length > 0 });
}

/**
 * Apply a change. Changes with the same `coalesce` key in quick succession
 * (typing in one field) undo as one step.
 */
export function mutate(fn: (doc: ReportDoc) => ReportDoc, coalesce?: string): void {
  const before = get(report);
  const after = fn(before);
  if (after === before) return;
  const now = Date.now();
  const merge = coalesce != null && coalesce === lastKey && now - lastAt < 1500;
  if (!merge) {
    past.push(before);
    if (past.length > LIMIT) past.shift();
  }
  future = [];
  lastKey = coalesce ?? null;
  lastAt = now;
  report.set(after);
  publishHistory();
}

export function undo(): void {
  const prev = past.pop();
  if (!prev) return;
  future.push(get(report));
  lastKey = null;
  report.set(prev);
  publishHistory();
}

export function redo(): void {
  const next = future.pop();
  if (!next) return;
  past.push(get(report));
  lastKey = null;
  report.set(next);
  publishHistory();
}

function resetHistory() {
  past = [];
  future = [];
  lastKey = null;
  publishHistory();
}

// ── edits ────────────────────────────────────────────────────────────────────

const withBlocks = (doc: ReportDoc, blocks: ReportBlock[]): ReportDoc => ({ ...doc, blocks });

export function setTitle(title: string): void {
  mutate((d) => ({ ...d, title }), "title");
}

export function setTemplate(templateId: TemplateId): void {
  mutate((d) => ({ ...d, templateId }));
}

export function setPage(patch: Partial<PageSetup>): void {
  mutate((d) => ({ ...d, page: { ...d.page, ...patch } }));
}

/** Insert blocks at `index` (default: the end). */
export function insertBlocks(blocks: ReportBlock[], index?: number): void {
  if (!blocks.length) return;
  mutate((d) => {
    const at = index == null ? d.blocks.length : Math.max(0, Math.min(index, d.blocks.length));
    return withBlocks(d, [...d.blocks.slice(0, at), ...blocks, ...d.blocks.slice(at)]);
  });
}

export function updateBlock<K extends ReportBlock>(id: string, patch: Partial<K>, coalesce = true): void {
  mutate(
    (d) => withBlocks(d, d.blocks.map((b) => (b.id === id ? ({ ...b, ...patch } as ReportBlock) : b))),
    coalesce ? `${id}:${Object.keys(patch).join(",")}` : undefined,
  );
}

export function removeBlock(id: string): void {
  mutate((d) => withBlocks(d, d.blocks.filter((b) => b.id !== id)));
}

export function duplicateBlock(id: string): void {
  mutate((d) => {
    const i = d.blocks.findIndex((b) => b.id === id);
    if (i < 0) return d;
    const copy = { ...d.blocks[i], id: newId() } as ReportBlock;
    return withBlocks(d, [...d.blocks.slice(0, i + 1), copy, ...d.blocks.slice(i + 1)]);
  });
}

/** Move a block to position `to` (an index in the list without it). */
export function moveBlockTo(id: string, to: number): void {
  mutate((d) => {
    const i = d.blocks.findIndex((b) => b.id === id);
    if (i < 0) return d;
    const rest = d.blocks.filter((b) => b.id !== id);
    const at = Math.max(0, Math.min(to, rest.length));
    if (at === i) return d;
    return withBlocks(d, [...rest.slice(0, at), d.blocks[i], ...rest.slice(at)]);
  });
}

export function moveBlock(id: string, dir: -1 | 1): void {
  const i = get(report).blocks.findIndex((b) => b.id === id);
  if (i >= 0) moveBlockTo(id, i + dir);
}

export function clearBlocks(): void {
  mutate((d) => withBlocks(d, []));
}

// ── adding content from other pages ──────────────────────────────────────────

/** A table block from a result's table (raw values are kept; formatting happens at render time). */
export function tableBlock(
  b: TableLike & { footnote?: string | null },
  source: SourceRef,
  extra: { note?: string; citations?: string[] } = {},
): TableBlock {
  return {
    kind: "table",
    id: newId(),
    caption: stripNumber(b.title ?? "Table"),
    note: extra.note,
    footnote: b.footnote ?? null,
    columns: b.columns.map((c) => ({ name: c.name, type: c.type, format: c.format })),
    rows: b.data,
    cells: b.cells ?? undefined,
    source,
    citations: extra.citations?.length ? [...extra.citations] : undefined,
  };
}

export function addTable(b: TableLike & { footnote?: string | null }, source: SourceRef, extra: { note?: string; citations?: string[] } = {}): string {
  const block = tableBlock(b, source, extra);
  insertBlocks([block]);
  return block.id;
}

/**
 * Add every table of a result. `source` fills in what the result itself does
 * not say (its test and dataset are taken from the result when present).
 */
export function addTablesFromResult(
  result: { blocks?: unknown[]; citations?: string[]; test_id?: string; dataset_id?: string | null },
  source: SourceRef,
  note?: string,
): number {
  const blocks: ReportBlock[] = [];
  let index = 0;
  for (const raw of result.blocks ?? []) {
    const block = raw as TableLike & { type?: string; footnote?: string | null };
    if (block?.type !== "table") continue;
    blocks.push(
      tableBlock(
        block,
        {
          ...source,
          testId: source.testId ?? result.test_id,
          datasetId: source.datasetId ?? result.dataset_id ?? null,
          blockIndex: index,
        },
        { note, citations: result.citations },
      ),
    );
    index += 1;
  }
  insertBlocks(blocks);
  return blocks.length;
}

export function addFigure(fig: { caption: string; png: string; widthIn: number; heightIn: number; source: SourceRef }): string {
  const block: FigureBlock = {
    kind: "figure",
    id: newId(),
    caption: stripNumber(fig.caption || "Figure"),
    png: fig.png,
    widthIn: fig.widthIn,
    heightIn: fig.heightIn,
    source: fig.source,
  };
  insertBlocks([block]);
  return block.id;
}

// ── saving in the engine ─────────────────────────────────────────────────────

let started = false;
let loaded = false;
let timer: ReturnType<typeof setTimeout> | null = null;
let chain: Promise<void> = Promise.resolve();
let lastSaved: ReportDoc | null = null;

/** Load the saved report and start saving changes. Safe to call repeatedly. */
export async function startReportSync(): Promise<void> {
  if (started) return;
  started = true;
  let saved: unknown[];
  try {
    saved = await getReports();
  } catch {
    started = false; // engine not ready; the caller retries when it comes online
    return;
  }
  const local = get(report);
  const doc = saved.length ? normalizeDoc(saved[0]) : { ...local };
  if (saved.length) {
    // Blocks added on other pages before the saved report arrived stay, after it.
    const ids = new Set(doc.blocks.map((b) => b.id));
    doc.blocks = [...doc.blocks, ...local.blocks.filter((b) => !ids.has(b.id))];
  }
  lastSaved = saved.length ? normalizeDoc(saved[0]) : null;
  loaded = true;
  report.set(doc);
  resetHistory();
  report.subscribe(schedule);
}

/** Take the report saved in an opened project (already in the engine). */
export function adoptReports(saved: unknown[] | undefined): void {
  const doc = saved?.length ? normalizeDoc(saved[0]) : newDoc();
  lastSaved = doc;
  report.set(doc);
  resetHistory();
}

function schedule(doc: ReportDoc): void {
  if (!loaded || doc === lastSaved) return;
  if (timer) clearTimeout(timer);
  timer = setTimeout(() => {
    const current = get(report);
    chain = chain
      .then(() => putReport(current))
      .then(() => {
        lastSaved = current;
        reportSyncError.set(null);
      })
      .catch((e) => reportSyncError.set(e instanceof Error ? e.message : String(e)));
  }, 500);
}
