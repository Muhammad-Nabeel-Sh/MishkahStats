import { get, writable } from "svelte/store";
import {
  archiveOutput,
  deleteOutputArchive,
  deleteOutputEntry,
  getOutputArchiveCount,
  orderOutputEntries,
  putOutputEntry,
  restoreOutputArchive,
} from "./api";
import { runs } from "./stores";
import type { RunEntry } from "./types";

/**
 * Persist the Output log in the engine (`/api/output`).
 *
 * Each launch starts with an empty Output page: on start the engine sets the
 * previous log aside, and `restoreEarlierOutput` brings it back if the user
 * asks. Every page keeps adding to / editing / removing from the `runs` store
 * as before; this module mirrors each change: entries whose object changed are
 * upserted, missing ones deleted, and a new order is sent when the sequence
 * changes. Writes are debounced and run one after another.
 */

/** Last error from a sync write (null when the log is saved). */
export const outputSyncError = writable<string | null>(null);

let started = false;
let synced = new Map<string, RunEntry>();
let syncedOrder: string[] = [];
let timer: ReturnType<typeof setTimeout> | null = null;
let chain: Promise<void> = Promise.resolve();

/** Results from earlier sessions that the user can import (count 0: none). */
export const earlierOutput = writable<{ count: number; autosavePaused: string | null }>({
  count: 0,
  autosavePaused: null,
});

export async function startOutputSync(): Promise<void> {
  if (started) return;
  started = true;
  try {
    const { autosavePaused } = await archiveOutput();
    const { count } = await getOutputArchiveCount();
    earlierOutput.set({ count, autosavePaused });
  } catch {
    started = false; // engine not ready yet; the caller retries when it comes online
    return;
  }
  adopt([], get(runs));
  runs.subscribe(schedule);
}

/** Write any pending change now, so the engine's log matches `runs`. */
async function flush(): Promise<void> {
  if (timer) {
    clearTimeout(timer);
    timer = null;
    const list = get(runs);
    chain = chain.then(() => push(list));
  }
  await chain;
}

/** Bring back the results set aside at start-up, before this session's. */
export async function restoreEarlierOutput(): Promise<number> {
  await flush();
  const { entries } = await restoreOutputArchive();
  const before = get(runs).length;
  adopt(entries, get(runs));
  earlierOutput.set({ count: 0, autosavePaused: null });
  return get(runs).length - before;
}

/** Delete the results set aside at start-up, for good. */
export async function discardEarlierOutput(): Promise<void> {
  await deleteOutputArchive();
  earlierOutput.set({ count: 0, autosavePaused: null });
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
