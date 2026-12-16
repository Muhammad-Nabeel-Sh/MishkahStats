// Saving data tables to the engine. Every save carries a whole definition, so the saves of one
// table run one after another: an older one can never land on top of a newer one. This lives
// outside the page, so a save goes on (and is tried again) after the user leaves it.
import { writable } from "svelte/store";
import { deleteTypedTable, putTypedTable } from "./api";
import { tableDefinition, tableFromRecord, type StoredTable } from "./dataTables";

const FIRST_RETRY_MS = 2000;
const LAST_RETRY_MS = 60000;

/** Tables whose last save failed and is being tried again, by table id. */
export const tableSaveFailures = writable<Record<string, { name: string; message: string }>>({});

const queue = new Map<string, Promise<unknown>>();
const latest = new Map<string, number>();
const unsaved = new Map<string, StoredTable>();
const nothing = () => {};

function settled(id: string): void {
  unsaved.delete(id);
  tableSaveFailures.update((all) => {
    const { [id]: _, ...rest } = all;
    return rest;
  });
}

/** Run a save of this table after the ones already on their way. A newer save ends retries of older ones. */
export function queueTableSave<T>(id: string, run: () => Promise<T>): Promise<T> {
  latest.set(id, (latest.get(id) ?? 0) + 1);
  const result = (queue.get(id) ?? Promise.resolve()).then(run).then((value) => {
    settled(id);
    return value;
  });
  const tail = result.then(nothing, nothing);
  queue.set(id, tail);
  void tail.then(() => {
    if (queue.get(id) === tail) queue.delete(id);
  });
  return result;
}

export async function persistTableDefinition(table: StoredTable): Promise<StoredTable | null> {
  const rec = await putTypedTable({
    id: table.id,
    name: table.name,
    datasetId: table.datasetId,
    table: tableDefinition(table),
  });
  return tableFromRecord(rec);
}

/** Save the table as it is now. Never throws: a failure is shown and repeated until it, or a newer save, succeeds. */
export function saveTableDefinition(table: StoredTable): Promise<StoredTable | null> {
  return attempt(JSON.parse(JSON.stringify(table)), FIRST_RETRY_MS);
}

async function attempt(table: StoredTable, retryMs: number): Promise<StoredTable | null> {
  const saving = queueTableSave(table.id, () => persistTableDefinition(table));
  const mine = latest.get(table.id);
  try {
    return await saving;
  } catch (e) {
    if (latest.get(table.id) !== mine) return null; // a newer save has this and more
    unsaved.set(table.id, table);
    const message = e instanceof Error ? e.message : String(e);
    tableSaveFailures.update((all) => ({ ...all, [table.id]: { name: table.name, message } }));
    setTimeout(() => {
      if (latest.get(table.id) === mine) void attempt(table, Math.min(retryMs * 2, LAST_RETRY_MS));
    }, retryMs);
    return null;
  }
}

/** Delete the table, after the saves on their way: one of them would bring it back. */
export async function deleteSavedTable(id: string): Promise<void> {
  settled(id);
  await queueTableSave(id, () => deleteTypedTable(id));
}

export async function tableSavesSettled(): Promise<void> {
  while (queue.size) await Promise.all(queue.values());
}

/** The engine's tables with the states it has not taken yet. */
export function withUnsaved(tables: StoredTable[]): StoredTable[] {
  const known = new Set(tables.map((t) => t.id));
  return [
    ...tables.map((t) => {
      const newer = unsaved.get(t.id);
      return newer ? { ...newer, datasetId: newer.datasetId ?? t.datasetId } : t;
    }),
    ...[...unsaved.values()].filter((t) => !known.has(t.id)),
  ];
}

/** Opening a project replaces every table: stop repeating saves of the old ones. */
export function forgetTableSaves(): void {
  for (const [id, n] of latest) latest.set(id, n + 1); // also for a save that fails from now on
  unsaved.clear();
  tableSaveFailures.set({});
}
