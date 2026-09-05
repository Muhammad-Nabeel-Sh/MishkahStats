import { writable } from "svelte/store";
import type { RunEntry } from "./types";

export type Page =
  | "data"
  | "analyze"
  | "output"
  | "finder"
  | "calculator"
  | "solved"
  | "glossary"
  | "study_designs"
  | "graph_builder"
  | "graph_explorer"
  | "tabulation";

export const currentPage = writable<Page>("data");
export const activeDatasetId = writable<string | null>(null);
export const runs = writable<RunEntry[]>([]);
export const pendingTestId = writable<string | null>(null);
