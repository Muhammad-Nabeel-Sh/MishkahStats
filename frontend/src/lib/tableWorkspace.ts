/**
 * Data-table workspace persistence.
 *
 * Definitions live in the engine (and therefore in `.mishkah`); the browser keeps
 * a local copy only as an offline cache. This module also migrates tables that
 * were previously stored in localStorage and offers to adopt the long-format
 * datasets left by the old page.
 */
import {
  getDatasets,
  getMeta,
  getSyntax,
  getTypedTables,
  getWindow,
  importProject,
  type ProjectImportResult,
} from "./api";
import type { DatasetInfo } from "./types";
import {
  joinReplicates,
  loadTableLibrary,
  newTable,
  saveTableLibrary,
  tableFromRecord,
  type StoredTable,
  type TableKind,
} from "./dataTables";
import {
  currentWorkspace,
  endsWithin,
  projectOpened,
  replaceWorkspace,
  saveTableDefinition,
  settleTableSaves,
  withUnsaved,
} from "./tableSaves";

export const LAST_TABLE_KEY = "statsdesk.dataTables.lastTable";
export const LEGACY_DISMISSED_KEY = "statsdesk.dataTables.legacyDismissed";
const SERVER_SEEN_KEY = "statsdesk.dataTables.serverSeen";
const NOT_MOVED_KEY = "statsdesk.dataTables.notMoved";

export interface WorkspaceLoad {
  tables: StoredTable[];
  /** "unavailable": nothing could be read, so there is nothing safe to edit yet. */
  source: "server" | "local" | "empty" | "unavailable";
  warning?: string;
}

export function lastSelectedTable(): string | null {
  try {
    return localStorage.getItem(LAST_TABLE_KEY);
  } catch {
    return null;
  }
}

export function rememberSelectedTable(id: string | null): void {
  try {
    if (id) localStorage.setItem(LAST_TABLE_KEY, id);
    else localStorage.removeItem(LAST_TABLE_KEY);
  } catch {
    /* storage unavailable */
  }
}

function legacyDismissed(): boolean {
  try {
    return localStorage.getItem(LEGACY_DISMISSED_KEY) === "1";
  } catch {
    return false;
  }
}

function serverSeen(): boolean {
  try {
    return localStorage.getItem(SERVER_SEEN_KEY) === "1";
  } catch {
    return false;
  }
}

function markServerSeen(): void {
  try {
    localStorage.setItem(SERVER_SEEN_KEY, "1");
  } catch {
    /* storage unavailable */
  }
}

export function dismissLegacy(): void {
  try {
    localStorage.setItem(LEGACY_DISMISSED_KEY, "1");
  } catch {
    /* storage unavailable */
  }
}

function fromLocal(): StoredTable[] {
  return loadTableLibrary();
}

function notMovedIds(): Set<string> {
  try {
    const ids: unknown = JSON.parse(localStorage.getItem(NOT_MOVED_KEY) ?? "[]");
    return new Set(Array.isArray(ids) ? ids.map(String) : []);
  } catch {
    return new Set();
  }
}

function rememberNotMoved(ids: string[]): void {
  try {
    if (ids.length) localStorage.setItem(NOT_MOVED_KEY, JSON.stringify(ids));
    else localStorage.removeItem(NOT_MOVED_KEY);
  } catch {
    /* storage unavailable */
  }
}

/**
 * Browser tables from before the project store that it does not hold yet. A store with tables of
 * its own only gets the ones that an earlier visit could not move.
 */
function tablesToMove(held: Set<string>): StoredTable[] {
  if (serverSeen()) return [];
  const refused = notMovedIds();
  return fromLocal().filter((t) => !held.has(t.id) && (!held.size || refused.has(t.id)));
}

/**
 * Save the tables to the store as any other save: with its time limit, for this workspace only, and
 * repeated while the app runs. Returns the ones the store took, by id.
 */
async function moveTables(tables: StoredTable[]): Promise<Map<string, StoredTable>> {
  const moved = new Map<string, StoredTable>();
  const all = Promise.all(
    tables.map(async (table) => {
      const saved = await saveTableDefinition(table);
      if (saved) moved.set(table.id, saved);
    }),
  );
  await endsWithin(all, READ_LIMIT_MS);
  return new Map(moved);
}

// What the old page stored for each of its table types.
const GENERATED_LAYOUTS = new Set([
  "X,Y,replicate",
  "group,value",
  "row_factor,column_factor,value",
  "row,column",
  "time,event,group",
]);

/**
 * True when the stored history says the old page made this dataset and nobody changed it since:
 * its first entry is a generated output (an import or a hand-made dataset has another one), the
 * rest only replaced its rows or opened a project, and the columns are those of a table type.
 */
async function isGenerated(id: string): Promise<boolean> {
  const [first, ...rest] = (await getSyntax(id)).map((entry) => entry.syntax);
  if (!/^\* Script output: my_table(_\d+)?$/i.test(first ?? "")) return false;
  if (!rest.every((s) => /^(REPLACE DATASET FROM SPREADSHEET\.|\* Opened from project file as )/.test(s))) {
    return false;
  }
  const meta = await getMeta(id);
  return GENERATED_LAYOUTS.has(meta.variables.map((v) => v.name).join(","));
}

/** Ids (lower case: the engine ignores case) of the datasets that saved tables use. Throws when unreadable. */
export async function linkedDatasetIds(): Promise<Set<string>> {
  const records = await getTypedTables();
  const ids = [...records.flatMap((r) => [r.datasetId, r.table?.datasetId]), ...fromLocal().map((t) => t.datasetId)];
  return new Set(ids.filter((id): id is string => typeof id === "string").map((id) => id.toLowerCase()));
}

/**
 * Datasets left by the old Data Tables page that no table uses. `alsoLinked` adds links the page
 * has and the engine may not have yet. Throws when a link or a history cannot be read, so that a
 * dataset in use is never offered for deletion.
 */
export async function findLegacyDatasets(alsoLinked: (string | null)[] = []): Promise<DatasetInfo[]> {
  const found: DatasetInfo[] = [];
  for (const d of await getDatasets()) {
    if (d.source === "builtin" || !/^my_table(_\d+)?$/i.test(d.id)) continue;
    if (await isGenerated(d.id)) found.push(d);
  }
  // Last, so that a table saved in the meantime counts.
  const linked = await linkedDatasetIds();
  for (const id of alsoLinked) if (id) linked.add(id.toLowerCase());
  return found.filter((d) => !linked.has(d.id.toLowerCase()));
}

/** What the page offers to import or delete: none when dismissed, or when it is unsure which are in use. */
export async function offeredLegacyDatasets(): Promise<DatasetInfo[]> {
  if (legacyDismissed()) return [];
  try {
    return await findLegacyDatasets();
  } catch {
    return [];
  }
}

const SETTLE_LIMIT_MS = 3000;
const READ_LIMIT_MS = 10000;

async function readTables() {
  const reading = getTypedTables();
  if (!(await endsWithin(reading, READ_LIMIT_MS))) throw new Error("the engine did not answer");
  return reading;
}

export async function loadTableWorkspace(): Promise<WorkspaceLoad> {
  if (!(await projectOpened(READ_LIMIT_MS))) {
    return { tables: [], source: "unavailable", warning: "A project is still being opened." };
  }
  const started = currentWorkspace();
  try {
    await settleTableSaves(SETTLE_LIMIT_MS); // the page may have been left a moment ago
    const records = await readTables();
    const tables = withUnsaved(
      records.map((record) => tableFromRecord(record)).filter((table): table is StoredTable => table !== null),
    );
    // Move the pre-server browser library. Only when the store holds every one of those tables is it
    // authoritative, also when it is empty; until then the browser has the only copy of the others.
    const toMove = currentWorkspace() === started ? tablesToMove(new Set(records.map((r) => r.id))) : [];
    if (!toMove.length) {
      rememberNotMoved([]);
      markServerSeen();
      return tables.length ? { tables, source: "server" } : { tables: [], source: "empty" };
    }
    rememberNotMoved(toMove.map((t) => t.id));
    const shown = new Set(tables.map((t) => t.id)); // a save of these is already on its way
    const moved = await moveTables(toMove.filter((t) => !shown.has(t.id)));
    if (currentWorkspace() !== started) return loadTableWorkspace(); // a project took over meanwhile
    const left = toMove.filter((t) => !moved.has(t.id));
    rememberNotMoved(left.map((t) => t.id));
    if (!left.length) markServerSeen();
    return {
      tables: [...tables, ...toMove.filter((t) => !shown.has(t.id)).map((t) => moved.get(t.id) ?? t)],
      source: "server",
      warning: left.length
        ? `The project store did not take ${left.map((t) => `“${t.name}”`).join(", ")}. `
          + "The tables are kept in this browser and tried again; a project file saved now does not have them."
        : undefined,
    };
  } catch (e) {
    const local = withUnsaved(fromLocal());
    const message = e instanceof Error ? e.message : String(e);
    return local.length
      ? { tables: local, source: "local", warning: `Saved tables are browser-local for now: ${message}` }
      : { tables: [], source: "unavailable", warning: `The saved tables could not be read: ${message}` };
  }
}

/** Cache for offline use; server persistence stays authoritative. */
export function cacheWorkspace(tables: StoredTable[]): void {
  saveTableLibrary(tables);
}

/**
 * Open a project file. It replaces the workspace tables, so this is the only way to do it: no save
 * of the old tables may reach the new ones, and the old browser copy goes.
 */
export function openProjectFile(file: File): Promise<ProjectImportResult> {
  return replaceWorkspace(async () => {
    const res = await importProject(file);
    saveTableLibrary([]);
    rememberNotMoved([]);
    rememberSelectedTable(null);
    return res;
  });
}

// ---------------------------------------------------------------------------
// Adopt a dataset created by the old Data Tables page.
// ---------------------------------------------------------------------------

function uniqueLabels(values: string[]): string[] {
  return Array.from(new Set(values));
}

export function buildFromLong(
  kindGuess: TableKind,
  columns: string[],
  rows: (string | number | boolean | null)[][],
): Pick<StoredTable, "kind" | "columns" | "rows" | "replicates" | "formats" | "widths"> {
  const textRows = rows.map((row) => row.map((v) => (v == null ? "" : String(v))));
  const has = (name: string) => columns.includes(name);

  if (has("row_factor") && has("column_factor") && has("value")) {
    const rowLabels = uniqueLabels(textRows.map((r) => r[0]));
    const colLabels = uniqueLabels(textRows.map((r) => r[1]));
    const cells = new Map<string, string[]>();
    for (const row of textRows) {
      const key = `${row[0]}\u0000${row[1]}`;
      cells.set(key, [...(cells.get(key) ?? []), row[2]]);
    }
    let replicates = 1;
    for (const values of cells.values()) replicates = Math.max(replicates, values.length);
    const resultRows = rowLabels.map((label) => [
      label,
      ...colLabels.map((col) => joinReplicates(cells.get(`${label}\u0000${col}`) ?? [])),
    ]);
    const resultCols = ["", ...colLabels];
    return {
      kind: "grouped",
      columns: resultCols,
      rows: resultRows,
      replicates,
      formats: resultCols.map(() => "auto"),
      widths: resultCols.map(() => 160),
    };
  }

  if (has("row") && has("column")) {
    const rowLabels = uniqueLabels(textRows.map((r) => r[0]));
    const colLabels = uniqueLabels(textRows.map((r) => r[1]));
    const counts = new Map<string, number>();
    for (const row of textRows) {
      const key = `${row[0]}\u0000${row[1]}`;
      counts.set(key, (counts.get(key) ?? 0) + 1);
    }
    const resultCols = ["", ...colLabels];
    return {
      kind: "contingency",
      columns: resultCols,
      rows: rowLabels.map((label) => [
        label,
        ...colLabels.map((col) => String(counts.get(`${label}\u0000${col}`) ?? 0)),
      ]),
      replicates: 1,
      formats: resultCols.map(() => "auto"),
      widths: resultCols.map(() => 160),
    };
  }

  if (has("time") && has("event")) {
    const resultCols = ["Time", "Event", "Group"];
    return {
      kind: "survival",
      columns: resultCols,
      rows: textRows.map((r) => [r[0], r[1], r[2] ?? "All"]),
      replicates: 1,
      formats: resultCols.map(() => "auto"),
      widths: resultCols.map(() => 160),
    };
  }

  if (has("X") && has("Y")) {
    const resultCols = ["X", "Y"];
    return {
      kind: "xy",
      columns: resultCols,
      rows: textRows.map((r) => [r[0], r[1]]),
      replicates: 1,
      formats: resultCols.map(() => "auto"),
      widths: resultCols.map(() => 160),
    };
  }

  if (has("group") && has("value")) {
    const groups = uniqueLabels(textRows.map((r) => r[0]));
    const values = new Map<string, string[]>();
    for (const row of textRows) {
      values.set(row[0], [...(values.get(row[0]) ?? []), row[1]]);
    }
    const longest = Math.max(1, ...groups.map((g) => values.get(g)?.length ?? 0));
    const resultRows = Array.from({ length: longest }, (_, i) =>
      groups.map((g) => values.get(g)?.[i] ?? ""),
    );
    return {
      kind: "column",
      columns: groups.length ? groups : ["Value"],
      rows: resultRows,
      replicates: 1,
      formats: (groups.length ? groups : ["Value"]).map(() => "auto"),
      widths: (groups.length ? groups : ["Value"]).map(() => 160),
    };
  }

  // Last resort: two columns as a column table, otherwise raw text.
  const resultCols = columns.length >= 2 ? [columns[0], columns[1]] : ["Value"];
  return {
    kind: kindGuess === "column" || kindGuess === "parts" ? "column" : kindGuess,
    columns: resultCols,
    rows: textRows.map((r) => resultCols.map((_, i) => r[i] ?? "")),
    replicates: 1,
    formats: resultCols.map(() => "auto"),
    widths: resultCols.map(() => 160),
  };
}

export async function importLegacyTable(
  datasetId: string,
): Promise<StoredTable | null> {
  const meta = await getMeta(datasetId);
  const win = await getWindow(datasetId, 5000, 0);
  const columns = win.columns.map((c) => String(c));
  const built = buildFromLong("column", columns, win.rows);
  const table = newTable(built.kind, meta.label || datasetId);
  // Keep the legacy dataset untouched; the adopted table gets a fresh working
  // dataset on its first save.
  return {
    ...table,
    ...built,
    datasetId: null,
    updatedAt: Date.now(),
  };
}
