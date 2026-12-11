import type { FigureBlock, RunEntry } from "./types";

/** A Graph Builder chart as its own Output entry (testId "graph"; not re-runnable). */
export function graphRunEntry(
  figure: FigureBlock,
  opts: { datasetId: string; chartType: string; title?: string; params: Record<string, unknown>; syntax?: string },
): RunEntry {
  const title = opts.title?.trim() || opts.chartType;
  return {
    id: `graph-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
    ts: Date.now(),
    title,
    datasetId: opts.datasetId,
    testId: "graph",
    params: opts.params,
    result: {
      test_id: "graph",
      title,
      dataset_id: opts.datasetId,
      blocks: [figure],
      citations: [],
      steps: [],
      ...(opts.syntax ? { syntax: { language: "python", code: opts.syntax } } : {}),
    },
  };
}
