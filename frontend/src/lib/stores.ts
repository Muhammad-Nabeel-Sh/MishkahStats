import { writable } from "svelte/store";
import type { CellFormat, NumberStyle } from "./tableUtils";
import type { FinderDecision, RunEntry } from "./types";

export type Page =
  | "data"
  | "analyze"
  | "output"
  | "finder"
  | "test_catalog"
  | "distributions"
  | "calculator"
  | "trial_design"
  | "doe"
  | "glossary"
  | "study_designs"
  | "graph_builder"
  | "graph_explorer"
  | "meta_analysis"
  | "reporting"
  | "tabulation"
  | "script"
  | "run_history"
  | "pipelines"
  | "scheduler"
  | "tables"
  | "modules";

export const currentPage = writable<Page>("data");

/**
 * The dataset shared by the Data, Analyze and Output pages. Remembering it in
 * this browser profile keeps a restart from silently opening a different
 * dataset; pages still validate the id against the engine's dataset list.
 */
const ACTIVE_DATASET_KEY = "statsdesk.activeDatasetId";

function loadActiveDatasetId(): string | null {
  try {
    return localStorage.getItem(ACTIVE_DATASET_KEY);
  } catch {
    return null;
  }
}

export const activeDatasetId = writable<string | null>(loadActiveDatasetId());
activeDatasetId.subscribe((id) => {
  try {
    if (id) localStorage.setItem(ACTIVE_DATASET_KEY, id);
    else localStorage.removeItem(ACTIVE_DATASET_KEY);
  } catch {
    /* storage unavailable: selection still lasts for this session */
  }
});
export const runs = writable<RunEntry[]>([]);
export const pendingTestId = writable<string | null>(null);
/** Rows picked in a graph (box or lasso), shared by every linked graph and the Data page. */
export const selectedRows = writable<{ datasetId: string; rows: number[] } | null>(null);
/** Values to fill into the next dialog opened for this test ("Open in model builder"). */
export const pendingParams = writable<{ testId: string; params: Record<string, unknown> } | null>(null);
/** Provenance for an analysis launched from the Finder wizard. */
export const finderContext = writable<FinderDecision | null>(null);
export const catalogSearch = writable<string>("");

/** Floating, page-persistent dataset viewer (opened from the Data View). */
export const dataFloatOpen = writable(false);

/** Dataset picker modal: open flag + an optional test id to highlight. */
export const datasetPickerOpen = writable(false);
export const datasetPickerFocus = writable<string | null>(null);

export function openDatasetPicker(testId?: string): void {
  datasetPickerFocus.set(testId ?? null);
  datasetPickerOpen.set(true);
}

/** Bumped each time a dataset is chosen in the picker. */
export const datasetPicked = writable(0);

export function closeDatasetPicker(): void {
  datasetPickerOpen.set(false);
}

/**
 * Dataset-change signals. These replace the old window-CustomEvent bus
 * (`spreadsheet-reload`, `variables-updated`, `dataset-edited`): components
 * increment the matching counter to notify subscribers, and subscribers
 * react via `$store` inside `$effect` (only responding when it is > 0, so
 * the initial subscription sync does nothing).
 */
export const spreadsheetReload = writable(0);
export const variablesUpdated = writable(0);
export const datasetEdited = writable(0);

/**
 * How numbers in tables are written, p-values above all (APA 7, AMA, NEJM or
 * exact; see tableUtils.NUMBER_STYLES). Tables store raw values and re-render
 * when this changes. Remembered in this browser profile.
 */
const NUMBER_STYLE_KEY = "statsdesk.numberStyle";

function loadNumberStyle(): NumberStyle {
  try {
    const v = localStorage.getItem(NUMBER_STYLE_KEY);
    if (v === "apa" || v === "ama" || v === "nejm" || v === "exact") return v;
  } catch {
    /* storage unavailable: use the default */
  }
  return "apa";
}

export const numberStyle = writable<NumberStyle>(loadNumberStyle());
numberStyle.subscribe((v) => {
  try {
    localStorage.setItem(NUMBER_STYLE_KEY, v);
  } catch {
    /* not persisted; still applies for this session */
  }
});

/**
 * Publication-table report workspace. An ordered list of table sections
 * composed on the Reporting page from R tables, any analysis, Tabulation, or
 * the Output log. In-memory only (cleared on reload).
 */
export interface ReportSection {
  id: string;
  title: string;
  note?: string;
  columns: { name: string; type?: string; format?: string }[];
  /** Raw cell values ([low, high] for intervals), formatted at render time. */
  rows: unknown[][];
  cells?: Record<string, CellFormat>;
  source: string;
  /** The table's own footnote (conventions, adjustments), kept in exports. */
  footnote?: string | null;
  /** A figure section: a 300-dpi PNG (base64, no data: prefix) at its print size. */
  image?: { png: string; widthIn: number; heightIn: number };
}

export const reportSections = writable<ReportSection[]>([]);

export function addReportSection(section: Omit<ReportSection, "id">): string {
  const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
  reportSections.update((s) => [...s, { ...section, id }]);
  return id;
}

export function removeReportSection(id: string): void {
  reportSections.update((s) => s.filter((x) => x.id !== id));
}

export function updateReportSection(
  id: string,
  patch: Partial<Pick<ReportSection, "title" | "note">>,
): void {
  reportSections.update((s) =>
    s.map((x) => (x.id === id ? { ...x, ...patch } : x)),
  );
}

export function moveReportSection(id: string, dir: -1 | 1): void {
  reportSections.update((s) => {
    const i = s.findIndex((x) => x.id === id);
    const j = i + dir;
    if (i < 0 || j < 0 || j >= s.length) return s;
    const copy = [...s];
    [copy[i], copy[j]] = [copy[j], copy[i]];
    return copy;
  });
}

export function clearReport(): void {
  reportSections.set([]);
}
