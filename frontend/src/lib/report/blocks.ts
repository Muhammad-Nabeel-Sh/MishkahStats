/**
 * Building report blocks from what other pages hold (results, tables, text),
 * shared by every "Add to report" button. Pure builders, plus `addBlocksToReport`.
 */
import type { TableLike } from "../tableUtils";
import {
  newId,
  stripNumber,
  type FigureBlock,
  type HeadingBlock,
  type ReportBlock,
  type SourceRef,
  type TableBlock,
  type TextBlock,
} from "./model";
import { insertBlocks } from "./store";

export function headingBlock(text: string, level: 1 | 2 | 3 = 2): HeadingBlock {
  return { kind: "heading", id: newId(), level, text };
}

export function textBlock(text: string, citations?: string[], source?: SourceRef): TextBlock {
  const block: TextBlock = { kind: "text", id: newId(), text };
  if (citations?.length) block.citations = [...citations];
  if (source) block.source = source;
  return block;
}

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

/** A figure block from a rendered PNG (base64) at a physical size in inches. */
export function figureBlock(fig: { caption: string; png: string; widthIn: number; heightIn: number; source: SourceRef }): FigureBlock {
  return {
    kind: "figure",
    id: newId(),
    caption: stripNumber(fig.caption || "Figure"),
    png: fig.png,
    widthIn: fig.widthIn,
    heightIn: fig.heightIn,
    source: fig.source,
  };
}

/**
 * Every table of a result as a block. `source` fills in what the result itself
 * does not say (its test and dataset are taken from the result when present).
 */
export function tablesFromResult(
  result: { blocks?: unknown[]; citations?: string[]; test_id?: string; dataset_id?: string | null },
  source: SourceRef,
  note?: string,
): TableBlock[] {
  const out: TableBlock[] = [];
  for (const raw of result.blocks ?? []) {
    const block = raw as TableLike & { type?: string; footnote?: string | null };
    if (block?.type !== "table") continue;
    out.push(
      tableBlock(
        block,
        {
          ...source,
          testId: source.testId ?? result.test_id,
          datasetId: source.datasetId ?? result.dataset_id ?? null,
          blockIndex: out.length,
        },
        { note, citations: result.citations },
      ),
    );
  }
  return out;
}

/** Append blocks to the open report; returns how many were added. */
export function addBlocksToReport(blocks: ReportBlock[]): number {
  insertBlocks(blocks);
  return blocks.length;
}
