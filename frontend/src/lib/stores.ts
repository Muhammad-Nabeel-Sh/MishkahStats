import { writable } from "svelte/store";
import type { Result } from "./types";

export type Page = "data" | "analyze" | "output";

export const currentPage = writable<Page>("data");
export const activeDatasetId = writable<string | null>(null);
export const results = writable<Result[]>([]);
