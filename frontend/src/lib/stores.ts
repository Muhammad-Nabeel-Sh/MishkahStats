import { writable } from "svelte/store";
import type { RunEntry } from "./types";

export type Page = "data" | "analyze" | "output";

export const currentPage = writable<Page>("data");
export const activeDatasetId = writable<string | null>(null);
export const runs = writable<RunEntry[]>([]);
