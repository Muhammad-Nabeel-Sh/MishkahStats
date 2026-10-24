import { get, writable } from "svelte/store";
import { deleteOutputEntry, getOutputEntries, orderOutputEntries, putOutputEntry } from "./api";
import { runs } from "./stores";
import type { RunEntry } from "./types";

/**
 * Persist the Output log in the engine (`/api/output`) so it survives restarts.
 *
 * Every page keeps adding to / editing / removing from the `runs` store as
 * before. Once started, this module loads the saved log and then mirrors each
 * change: entries whose object changed are upserted, missing ones deleted, and
 * a new order is sent when the sequence changes. Writes are debounced and run
 * one after another.
 */

/** Last error from a sync write (null when the log is saved). */
export const outputSyncError = writable<string | null>(null);

let started = false;
let synced = new Map<string, RunEntry>();
let syncedOrder: string[] = [];
let timer: ReturnType<typeof setTimeout> | null = null;
let chain: Promise<void> = Promise.resolve();

export async function startOutputSync(): Promise<void> {
  if (started) return;
  started = true;
  let saved: RunEntry[];
  try {
    saved = (await getOutputEntries()).entries;
  } catch {
    started = false; // engine not ready yet; the caller retries when it comes online
    return;
  }
  adopt(saved, get(runs));
  runs.subscribe(schedule);
}

/** Take `entries` (already saved in the engine) as the log, e.g. after opening a project. */
export function adoptOutput(entries: RunEntry[]): void {
  adopt(entries, []);
}

function adopt(saved: RunEntry[], unsaved: RunEntry[]): void {
  synced = new Map(saved.map((e) => [e.id, e]));
  syncedOrder = saved.map((e) => e.id);
  const ids = new Set(syncedOrder);
  // Results produced before the saved log arrived stay, after the saved ones.
  runs.set([...saved, ...unsaved.filter((e) => !ids.has(e.id))]);
}

function schedule(): void {
  if (timer) clearTimeout(timer);
  timer = setTimeout(() => {
    const list = get(runs);
    chain = chain
      .then(() => push(list))
      .then(() => outputSyncError.set(null))
      .catch((e) => outputSyncError.set(e instanceof Error ? e.message : String(e)));
  }, 300);
}

async function push(list: RunEntry[]): Promise<void> {
  const ids = list.map((e) => e.id);
  for (const [i, entry] of list.entries()) {
    if (synced.get(entry.id) !== entry) {
      await putOutputEntry(entry, i);
      synced.set(entry.id, entry);
    }
  }
  const keep = new Set(ids);
  for (const id of [...synced.keys()]) {
    if (!keep.has(id)) {
      await deleteOutputEntry(id);
      synced.delete(id);
    }
  }
  if (ids.length !== syncedOrder.length || ids.some((id, i) => id !== syncedOrder[i])) {
    await orderOutputEntries(ids);
  }
  syncedOrder = ids;
}
