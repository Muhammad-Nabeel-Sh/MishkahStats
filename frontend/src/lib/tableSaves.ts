// Saving data tables to the engine. Every save carries a whole definition, so the saves of one
// table run one after another: an older one can never land on top of a newer one. This lives
// outside the page, so a save goes on (and is tried again) after the user leaves it.
//
// Every save belongs to the workspace it was made in. Opening a project holds back whatever is
// not sent yet; afterwards those saves are dropped, or sent when the project could not be opened.
import { get, writable } from "svelte/store";
import { deleteTypedTable, putTypedTable } from "./api";
import { tableDefinition, tableFromRecord, type StoredTable } from "./dataTables";

const FIRST_RETRY_MS = 2000;
const LAST_RETRY_MS = 60000;
/** A request without an answer for this long counts as failed, so that the next one can go. */
export const SEND_LIMIT_MS = 60000;
/** How long opening a project waits for the requests already sent. */
export const OPEN_WAIT_MS = 10000;

/** What to tell the user about tables the engine does not hold as they are now, by table id. */
export const tableSaveFailures = writable<Record<string, string>>({});

let workspace = 0;
let opening: Promise<void> | null = null;
const queue = new Map<string, Promise<unknown>>();
const sending = new Set<Promise<unknown>>();
const latest = new Map<string, number>();
// The last state of every table that the engine has not confirmed; null: it is being deleted.
const unsaved = new Map<string, StoredTable | null>();
const nothing = () => {};

class WorkspaceReplaced extends Error {}

function report(id: string, text: string): void {
  tableSaveFailures.update((all) => ({ ...all, [id]: text }));
}

function confirmed(id: string): void {
  unsaved.delete(id);
  tableSaveFailures.update(({ [id]: _, ...rest }) => rest);
}

/** True when the promise ended (either way) within the limit. */
export async function endsWithin(promise: Promise<unknown>, ms: number): Promise<boolean> {
  let timer: ReturnType<typeof setTimeout> | undefined;
  const limit = new Promise<boolean>((resolve) => (timer = setTimeout(() => resolve(false), ms)));
  const ended = promise.then(() => true, () => true);
  return Promise.race([ended, limit]).finally(() => clearTimeout(timer));
}

async function send<T>(run: (signal: AbortSignal) => Promise<T>): Promise<T> {
  const stop = new AbortController();
  const request = run(stop.signal);
  const bounded = endsWithin(request, SEND_LIMIT_MS).then((ended) => {
    if (ended) return request;
    stop.abort();
    throw new Error("the engine did not answer");
  });
  sending.add(bounded);
  try {
    return await bounded;
  } finally {
    sending.delete(bounded);
  }
}

/**
 * Run a save of this table after the ones already on their way. `state` is what it saves (null: it
 * deletes the table), kept until the engine has it. A newer save ends retries of older ones.
 */
export function queueTableSave<T>(
  id: string,
  state: StoredTable | null,
  run: (signal: AbortSignal) => Promise<T>,
): Promise<T> {
  const mine = workspace;
  const turn = (latest.get(id) ?? 0) + 1;
  latest.set(id, turn);
  unsaved.set(id, JSON.parse(JSON.stringify(state)));
  const result = (queue.get(id) ?? Promise.resolve()).then(async () => {
    while (opening) await opening;
    if (mine !== workspace) throw new WorkspaceReplaced();
    const value = await send(run);
    if (mine === workspace && latest.get(id) === turn) confirmed(id);
    return value;
  });
  const tail = result.then(nothing, nothing);
  queue.set(id, tail);
  void tail.then(() => {
    if (queue.get(id) === tail) queue.delete(id);
  });
  return result;
}

/** Save the table as it is now. Never throws: a failure is shown and repeated until it, or a newer save, succeeds. */
export function saveTableDefinition(table: StoredTable): Promise<StoredTable | null> {
  return attempt(JSON.parse(JSON.stringify(table)), FIRST_RETRY_MS);
}

async function attempt(table: StoredTable, retryMs: number): Promise<StoredTable | null> {
  const mine = workspace;
  const saving = queueTableSave(table.id, table, async (signal) =>
    tableFromRecord(
      await putTypedTable(
        { id: table.id, name: table.name, datasetId: table.datasetId, table: tableDefinition(table) },
        signal,
      ),
    ),
  );
  const turn = latest.get(table.id);
  const newest = () => mine === workspace && latest.get(table.id) === turn;
  try {
    return await saving;
  } catch (e) {
    if (!newest()) return null; // a newer save has this and more, or another project is open
    const message = e instanceof Error ? e.message : String(e);
    report(table.id, `“${table.name}” is not saved to the project store yet: ${message}. Trying again.`);
    setTimeout(() => {
      if (newest()) void attempt(table, Math.min(retryMs * 2, LAST_RETRY_MS));
    }, retryMs);
    return null;
  }
}

/** Delete the table after the saves on their way. "kept": that failed, and its last state is saved again. */
export async function deleteSavedTable(table: StoredTable): Promise<"deleted" | "kept" | "replaced"> {
  const mine = workspace;
  const copy: StoredTable = JSON.parse(JSON.stringify(table));
  try {
    await queueTableSave(table.id, null, (signal) => deleteTypedTable(table.id, signal));
    return "deleted";
  } catch (e) {
    if (e instanceof WorkspaceReplaced) return "replaced";
    await saveTableDefinition(copy);
    if (mine !== workspace) return "replaced";
    report(table.id, `“${table.name}” could not be deleted, so it was kept: ${e instanceof Error ? e.message : String(e)}.`);
    return "kept";
  }
}

/**
 * Send what still waits, failed saves at once, and wait for it up to the limit. Returns the names
 * of tables whose last changes the engine does not have; they are kept and still being saved.
 */
export async function settleTableSaves(limitMs: number): Promise<string[]> {
  for (const [id, table] of unsaved) {
    if (table && !queue.has(id)) void attempt(table, FIRST_RETRY_MS);
  }
  const all = async () => {
    while (queue.size) await Promise.all(queue.values());
  };
  await endsWithin(all(), limitMs);
  const names: string[] = [];
  for (const [id, table] of unsaved) {
    if (!table) continue;
    names.push(table.name);
    if (!get(tableSaveFailures)[id]) {
      report(id, `The last changes to “${table.name}” are not in the project store yet. They are kept and still being saved.`);
    }
  }
  return names;
}

/** The engine's tables with the states it has not taken yet, and without those being deleted. */
export function withUnsaved(tables: StoredTable[]): StoredTable[] {
  const known = new Map(tables.map((t) => [t.id, t]));
  for (const [id, newer] of unsaved) {
    if (newer) known.set(id, { ...newer, datasetId: newer.datasetId ?? known.get(id)?.datasetId ?? null });
    else known.delete(id);
  }
  return [...known.values()];
}

/** Changes when a project is being opened or was opened: what was read before belongs to the old one. */
export function currentWorkspace(): number {
  return opening ? -1 : workspace;
}

/** Wait for a project that is being opened; false when it still is after the limit. */
export async function projectOpened(limitMs: number): Promise<boolean> {
  return !opening || endsWithin(opening, limitMs);
}

/** Another workspace takes over: nothing of the old one may be sent any more. */
export function forgetTableSaves(): void {
  workspace += 1;
  queue.clear();
  latest.clear();
  unsaved.clear();
  tableSaveFailures.set({});
}

/** Replace every table by what `open` brings in. If it fails, the old workspace goes on as before. */
export async function replaceWorkspace<T>(open: () => Promise<T>): Promise<T> {
  if (opening) throw new Error("A project is already being opened.");
  let done = nothing;
  opening = new Promise((resolve) => (done = resolve));
  try {
    // A request that was sent cannot be called back and could land in the new project.
    if (!(await endsWithin(Promise.allSettled(sending), OPEN_WAIT_MS))) {
      throw new Error("A data table is still being saved, so the project was not opened. Try again in a minute.");
    }
    const result = await open();
    forgetTableSaves();
    return result;
  } finally {
    opening = null;
    done();
  }
}
