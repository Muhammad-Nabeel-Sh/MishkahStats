import { writable } from "svelte/store";
import type { RunEntry } from "./types";

export type Page =
  | "data"
  | "analyze"
  | "output"
  | "finder"
  | "test_catalog"
  | "distributions"
  | "calculator"
  | "glossary"
  | "study_designs"
  | "graph_builder"
  | "graph_explorer"
  | "meta_analysis"
  | "tabulation";

export const currentPage = writable<Page>("data");
export const activeDatasetId = writable<string | null>(null);
export const runs = writable<RunEntry[]>([]);
export const pendingTestId = writable<string | null>(null);
export const catalogSearch = writable<string>("");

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
