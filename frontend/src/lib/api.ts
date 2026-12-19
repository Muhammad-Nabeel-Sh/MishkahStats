import type { MrSet } from "./mrSets";
import type {
  DatasetInfo,
  DatasetMeta,
  DatasetSummary,
  FinderCatalog,
  FinderDefinition,
  FinderMatchResponse,
  Result,
  RunEntry,
  SyntaxEntry,
  TestInfo,
  VariableInfo,
} from "./types";
import type { CreateDatasetBody } from "./defineVariables";
import type { AnalysisResult } from "./result-contract";
import { saveBlob } from "./download";

export type { SyntaxEntry } from "./types";

export function engineBase(): string {
  const injected = window.__ENGINE__;
  if (injected?.baseUrl) return injected.baseUrl.replace(/\/$/, "");
  return "http://127.0.0.1:8765";
}

/** Why the desktop shell's engine did not start; null if it did (or in the browser). */
export function engineStartError(): string | null {
  return window.__ENGINE_ERROR__ ?? null;
}

/** `fetch` for engine URLs: attaches the per-launch bearer token the engine
 * requires (engine/security.py). Every engine request must go through this.
 * If the shell's engine failed to start, requests fail with the reason rather
 * than reaching whatever else may be listening on the browser-dev port. */
export function engineFetch(url: string, init: RequestInit = {}): Promise<Response> {
  const startError = engineStartError();
  if (startError) return Promise.reject(new Error(startError));
  const token = window.__ENGINE__?.token;
  if (!token) return fetch(url, init);
  const headers = new Headers(init.headers);
  headers.set("Authorization", `Bearer ${token}`);
  return fetch(url, { ...init, headers });
}

export async function checkEngineHealth(): Promise<boolean> {
  try {
    const res = await engineFetch(`${engineBase()}/health`, { method: "GET" });
    return res.ok;
  } catch {
    return false;
  }
}

async function getJSON<T>(path: string): Promise<T> {
  const res = await engineFetch(`${engineBase()}${path}`);
  if (!res.ok) {
    throw new Error(`GET ${path} failed (${res.status}): ${await errDetail(res)}`);
  }
  return res.json();
}

async function errDetail(res: Response): Promise<string> {
  try {
    const body = await res.json();
    return body.detail ?? JSON.stringify(body);
  } catch {
    return res.statusText;
  }
}

/** Versions for the About screen (GET /api/about). */
export interface About {
  app_version: string;
  git_sha: string | null;
  python_version: string;
  r_version: string | null;
  r_snapshot: string | null;
}

export function getAbout(): Promise<About> {
  return getJSON<About>("/api/about");
}

// ----------------------------------------------------------------------
// datasets
// ----------------------------------------------------------------------

export function getDatasets(): Promise<DatasetInfo[]> {
  return getJSON("/api/datasets");
}

// ----------------------------------------------------------------------
// Prism-style data tables (stored in the engine/project)
// ----------------------------------------------------------------------

export interface TypedTableRecord {
  id: string;
  name: string;
  datasetId: string | null;
  table: Record<string, unknown>;
  updatedAt?: string | null;
}

interface TypedTableWire {
  id: string;
  name: string;
  dataset_id: string | null;
  table: Record<string, unknown>;
  updated_at?: string | null;
}

function typedTableFromWire(raw: TypedTableWire): TypedTableRecord {
  return {
    id: raw.id,
    name: raw.name,
    datasetId: raw.dataset_id,
    table: raw.table ?? {},
    updatedAt: raw.updated_at ?? null,
  };
}

export async function getTypedTables(): Promise<TypedTableRecord[]> {
  const rows = await getJSON<TypedTableWire[]>("/api/tables");
  return rows.map(typedTableFromWire);
}

export async function putTypedTable(record: {
  id: string;
  name: string;
  datasetId?: string | null;
  table: Record<string, unknown>;
}, signal?: AbortSignal): Promise<TypedTableRecord> {
  const body: Record<string, unknown> = {
    name: record.name,
    table: record.table,
  };
  if (record.datasetId) body.dataset_id = record.datasetId;
  const res = await engineFetch(`${engineBase()}/api/tables/${encodeURIComponent(record.id)}`, {
    method: "PUT",
    signal,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(await errDetail(res));
  return typedTableFromWire(await res.json());
}

export async function deleteTypedTable(tableId: string, signal?: AbortSignal): Promise<void> {
  const res = await engineFetch(`${engineBase()}/api/tables/${encodeURIComponent(tableId)}`, {
    method: "DELETE",
    signal,
  });
  if (!res.ok) throw new Error(await errDetail(res));
}

export interface TypedTableSaveBody {
  kind: string;
  name: string;
  columns: string[];
  rows: string[][];
  dataset_id?: string | null;
  table_id?: string | null;
  table?: Record<string, unknown> | null;
}

export interface TypedTableSaveResult {
  dataset: DatasetMeta;
  analyses: { test_id: string; params: Record<string, unknown>; title: string }[];
  table?: TypedTableRecord;
}

export async function saveTypedTable(
  body: TypedTableSaveBody,
  signal?: AbortSignal,
): Promise<TypedTableSaveResult> {
  const res = await engineFetch(`${engineBase()}/api/tables/save`, {
    method: "POST",
    signal,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(await errDetail(res));
  const raw = await res.json();
  return {
    dataset: raw.dataset,
    analyses: raw.analyses ?? [],
    table: raw.table ? typedTableFromWire(raw.table) : undefined,
  };
}

export interface RecommendedDataset {
  dataset_id: string;
  label: string;
}

export function getRecommendedDataset(testId: string): Promise<RecommendedDataset> {
  return getJSON(`/api/datasets/recommended?test_id=${encodeURIComponent(testId)}`);
}

export interface DatasetWindow {
  offset: number;
  limit: number;
  total: number;
  columns: string[];
  rows: (string | number | null)[][];
}

export function getDatasetWindow(datasetId: string, limit = 1000): Promise<DatasetWindow> {
  return getJSON(`/api/datasets/${encodeURIComponent(datasetId)}/window?limit=${limit}`);
}

export function getMeta(datasetId: string): Promise<DatasetMeta> {
  return getJSON(`/api/datasets/${encodeURIComponent(datasetId)}/meta`);
}

export function deleteDataset(datasetId: string): Promise<{ deleted: string }> {
  return engineFetch(`${engineBase()}/api/datasets/${encodeURIComponent(datasetId)}`, {
    method: "DELETE",
  }).then(async (res) => {
    if (!res.ok) throw new Error(await errDetail(res));
    return res.json();
  });
}

/** Import options: an Excel/ODS sheet and cell range, or a text file's locale. */
export interface ImportOptions {
  sheet?: string;
  range?: string;
  delimiter?: string;
  decimal?: string;
  thousands?: string;
  encoding?: string;
  missing?: string;
  header?: boolean;
}

export async function importFile(file: File, options?: ImportOptions): Promise<DatasetMeta> {
  const form = new FormData();
  form.append("file", file);
  if (options && Object.keys(options).length) form.append("options", JSON.stringify(options));
  const res = await engineFetch(`${engineBase()}/api/datasets/import`, {
    method: "POST",
    body: form,
  });
  if (!res.ok) throw new Error(await errDetail(res));
  return res.json();
}

export async function getVariables(datasetId: string): Promise<VariableInfo[]> {
  return getJSON(`/api/datasets/${encodeURIComponent(datasetId)}/variables`);
}

export function getSummary(datasetId: string): Promise<DatasetSummary> {
  return getJSON(`/api/datasets/${encodeURIComponent(datasetId)}/summary`);
}

export function getCount(
  datasetId: string,
  search?: string
): Promise<{ total: number; matched: number }> {
  const qs = search ? `?search=${encodeURIComponent(search)}` : "";
  return getJSON(`/api/datasets/${encodeURIComponent(datasetId)}/count${qs}`);
}

export function getGridState(datasetId: string, key: string): Promise<string> {
  return getJSON(
    `/api/datasets/${encodeURIComponent(datasetId)}/state?key=${encodeURIComponent(key)}`
  ).then((r: { value: string }) => r.value);
}

export async function setGridState(
  datasetId: string,
  key: string,
  value: string
): Promise<void> {
  const res = await engineFetch(
    `${engineBase()}/api/datasets/${encodeURIComponent(datasetId)}/state`,
    {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ key, value }),
    }
  );
  if (!res.ok) throw new Error(await errDetail(res));
}

/** The dataset's multiple-response sets that are valid against its current columns. */
export async function getMrSets(datasetId: string): Promise<MrSet[]> {
  const r = await getJSON(`/api/datasets/${encodeURIComponent(datasetId)}/mr_sets`);
  return (r as { sets: MrSet[] }).sets;
}

/** Replace the dataset's multiple-response sets; the engine's message names a bad one. */
export async function saveMrSets(datasetId: string, sets: MrSet[]): Promise<MrSet[]> {
  const res = await engineFetch(
    `${engineBase()}/api/datasets/${encodeURIComponent(datasetId)}/mr_sets`,
    {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ sets }),
    }
  );
  if (!res.ok) throw new Error(await errDetail(res));
  return ((await res.json()) as { sets: MrSet[] }).sets;
}

/** Sheet names of an Excel or OpenDocument file, for the import options. */
export async function fileSheets(file: File): Promise<string[]> {
  const form = new FormData();
  form.append("file", file);
  const res = await engineFetch(`${engineBase()}/api/datasets/sheets`, { method: "POST", body: form });
  if (!res.ok) throw new Error(await errDetail(res));
  return ((await res.json()) as { sheets: string[] }).sheets;
}

export const EXPORT_FORMATS = [
  { value: "csv", label: "CSV", ext: "csv" },
  { value: "sav", label: "SPSS (.sav)", ext: "sav" },
  { value: "dta", label: "Stata (.dta)", ext: "dta" },
  { value: "xlsx", label: "Excel (.xlsx)", ext: "xlsx" },
  { value: "parquet", label: "Parquet", ext: "parquet" },
  { value: "xpt", label: "SAS transport (.xpt)", ext: "xpt" },
] as const;

/** Save the dataset in another program's format, asking where. Returns the
 * export notes (renamed variables), or null if the user cancelled. */
export async function downloadDataset(datasetId: string, format: string): Promise<string | null> {
  const res = await engineFetch(
    `${engineBase()}/api/datasets/${encodeURIComponent(datasetId)}/export?format=${encodeURIComponent(format)}`
  );
  if (!res.ok) throw new Error(await errDetail(res));
  const blob = await res.blob();
  const ext = EXPORT_FORMATS.find((f) => f.value === format)?.ext ?? format;
  if (!(await saveBlob(blob, `${datasetId}.${ext}`))) return null;
  return decodeURIComponent(res.headers.get("X-Export-Notes") ?? "");
}

/** Save the whole dataset (or a column subset) as a CSV file, asking where.
 * Resolves to false if the user cancelled. */
export async function downloadDatasetCsv(
  datasetId: string,
  columns?: string[]
): Promise<boolean> {
  const params = new URLSearchParams();
  if (columns?.length) params.set("columns", columns.join(","));
  const qs = params.toString();
  const res = await engineFetch(
    `${engineBase()}/api/datasets/${encodeURIComponent(datasetId)}/export${qs ? `?${qs}` : ""}`
  );
  if (!res.ok) throw new Error(await errDetail(res));
  return saveBlob(await res.blob(), `${datasetId}.csv`);
}

export async function updateVariables(
  datasetId: string,
  // kind: one of VAR_TYPES; it sets the measure. measure alone still works.
  variables: { name: string; label?: string; measure?: string; kind?: string }[]
): Promise<DatasetMeta> {
  const res = await engineFetch(
    `${engineBase()}/api/datasets/${encodeURIComponent(datasetId)}/variables`,
    {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ variables }),
    }
  );
  if (!res.ok) throw new Error(await errDetail(res));
  return res.json();
}

export function getSyntax(datasetId: string): Promise<SyntaxEntry[]> {
  return getJSON(`/api/datasets/${encodeURIComponent(datasetId)}/syntax`);
}

export interface DatasetWindow {
  offset: number;
  limit: number;
  total: number;
  columns: string[];
  rows: (string | number | boolean | null)[][];
}

export function getWindow(
  datasetId: string,
  limit = 100000,
  offset = 0
): Promise<DatasetWindow> {
  return getJSON(
    `/api/datasets/${encodeURIComponent(datasetId)}/window?limit=${limit}&offset=${offset}`
  );
}

export interface CellEditError {
  row: number;
  column: string;
  message: string;
}

export async function updateCells(
  datasetId: string,
  edits: { row: number; values: Record<number, string | number | boolean | null> }[],
  offset = 0
): Promise<{ updated: number; errors: CellEditError[] }> {
  const res = await engineFetch(
    `${engineBase()}/api/datasets/${encodeURIComponent(datasetId)}/cells`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ edits, offset }),
    }
  );
  if (!res.ok) throw new Error(await errDetail(res));
  return res.json();
}

export async function markDataset(datasetId: string): Promise<void> {
  const res = await engineFetch(
    `${engineBase()}/api/datasets/${encodeURIComponent(datasetId)}/mark`,
    { method: "POST" }
  );
  if (!res.ok) throw new Error(await errDetail(res));
}

export async function undoDataset(datasetId: string): Promise<DatasetMeta> {
  const res = await engineFetch(
    `${engineBase()}/api/datasets/${encodeURIComponent(datasetId)}/undo`,
    { method: "POST" }
  );
  if (!res.ok) throw new Error(await errDetail(res));
  return res.json();
}

export async function redoDataset(datasetId: string): Promise<DatasetMeta> {
  const res = await engineFetch(
    `${engineBase()}/api/datasets/${encodeURIComponent(datasetId)}/redo`,
    { method: "POST" }
  );
  if (!res.ok) throw new Error(await errDetail(res));
  return res.json();
}

export function getHistory(
  datasetId: string
): Promise<{ undo: number; redo: number }> {
  return getJSON(`/api/datasets/${encodeURIComponent(datasetId)}/history`);
}

export async function replaceDataset(
  datasetId: string,
  columns: string[],
  rows: (string | number | boolean | null)[][]
): Promise<DatasetMeta> {
  const res = await engineFetch(
    `${engineBase()}/api/datasets/${encodeURIComponent(datasetId)}/replace`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ columns, rows }),
    }
  );
  if (!res.ok) throw new Error(await errDetail(res));
  return res.json();
}

export async function mergeDatasets(body: {
  left: string;
  right: string;
  how: "append" | "join";
  name?: string;
  left_on?: string;
  right_on?: string;
}): Promise<DatasetMeta> {
  const res = await engineFetch(`${engineBase()}/api/datasets/merge`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(await errDetail(res));
  return res.json();
}

export async function resetDataset(datasetId: string): Promise<DatasetMeta> {
  const res = await engineFetch(
    `${engineBase()}/api/datasets/${encodeURIComponent(datasetId)}/reset`,
    { method: "POST" }
  );
  if (!res.ok) throw new Error(await errDetail(res));
  return res.json();
}

export async function addColumn(
  datasetId: string,
  name: string,
  dtype = "VARCHAR"
): Promise<DatasetMeta> {
  const res = await engineFetch(
    `${engineBase()}/api/datasets/${encodeURIComponent(datasetId)}/add_column`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, dtype }),
    }
  );
  if (!res.ok) throw new Error(await errDetail(res));
  return res.json();
}

export async function createDataset(body: CreateDatasetBody): Promise<DatasetMeta> {
  const res = await engineFetch(`${engineBase()}/api/datasets/create`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(await errDetail(res));
  return res.json();
}

export async function removeColumns(datasetId: string, columns: string[]): Promise<DatasetMeta> {
  return transform(datasetId, [{ op: "drop_columns", columns }]);
}

export interface JobInfo {
  /** "queued" while the engine's job workers are all busy; "cancelling" while
   *  a cancelled job is still stopping. */
  status: "queued" | "running" | "cancelling" | "done" | "error" | "cancelled";
  result?: Result | null;
  error?: string | null;
}

/** Cancel a queued or running analysis job (kills its R work if any). */
export function cancelJob(jobId: string): Promise<JobInfo> {
  return postJSON(`/api/jobs/${encodeURIComponent(jobId)}/cancel`, {});
}

export async function submitJob(spec: {
  test_id: string;
  dataset_id: string;
  params: Record<string, unknown>;
}): Promise<{ job_id: string }> {
  const res = await engineFetch(`${engineBase()}/api/jobs`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(spec),
  });
  if (!res.ok) throw new Error(await errDetail(res));
  return res.json();
}

export async function runExplorer(
  name: string,
  params: Record<string, unknown>
): Promise<Result> {
  const res = await engineFetch(`${engineBase()}/api/explorers/compute`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name, params }),
  });
  if (!res.ok) throw new Error(await errDetail(res));
  return res.json();
}

export async function getJob(jobId: string): Promise<JobInfo> {
  return getJSON(`/api/jobs/${encodeURIComponent(jobId)}`);
}

export async function transform(datasetId: string, ops: unknown[]): Promise<DatasetMeta> {
  const res = await engineFetch(
    `${engineBase()}/api/datasets/${encodeURIComponent(datasetId)}/transform`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ops }),
    }
  );
  if (!res.ok) throw new Error(await errDetail(res));
  return res.json();
}

// ----------------------------------------------------------------------
// data preparation: preview / history / rollback
// ----------------------------------------------------------------------

export interface PrepPreview {
  ok: boolean;
  error: string | null;
  rows_before: number | null;
  rows_after: number | null;
  columns_before: number | null;
  columns_after: number | null;
  head: {
    offset: number;
    limit: number;
    total: number;
    columns: string[];
    rows: unknown[][];
  } | null;
}

export async function previewPrep(spec: {
  test_id: string;
  dataset_id: string;
  params: Record<string, unknown>;
}): Promise<PrepPreview> {
  const res = await engineFetch(`${engineBase()}/api/prep/preview`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(spec),
  });
  if (!res.ok) throw new Error(await errDetail(res));
  return res.json();
}

export async function rollbackDataset(datasetId: string): Promise<DatasetMeta> {
  const res = await engineFetch(
    `${engineBase()}/api/datasets/${encodeURIComponent(datasetId)}/rollback`,
    { method: "POST" }
  );
  if (!res.ok) throw new Error(await errDetail(res));
  return res.json();
}

export type SqlResult = DatasetMeta & { head: DatasetWindow | null };

export async function runSql(datasetId: string, sql: string): Promise<SqlResult> {
  const res = await engineFetch(
    `${engineBase()}/api/datasets/${encodeURIComponent(datasetId)}/sql`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ sql }),
    }
  );
  if (!res.ok) throw new Error(await errDetail(res));
  return res.json();
}

export interface SqlFunctionEntry {
  name: string;
  type: "scalar" | "aggregate" | "window";
}

export async function sqlFunctions(
  query = "",
  limit = 1500
): Promise<{ count: number; functions: SqlFunctionEntry[] }> {
  const qs = new URLSearchParams({ limit: String(limit) });
  if (query.trim()) qs.set("query", query.trim());
  const res = await engineFetch(`${engineBase()}/api/datasets/functions?${qs}`);
  if (!res.ok) throw new Error(await errDetail(res));
  return res.json();
}

// ----------------------------------------------------------------------
// data access (Arrow — never JSON for grid data)
// ----------------------------------------------------------------------

export function getLevels(datasetId: string, column: string): Promise<{ column: string; levels: unknown[] }> {
  return getJSON(
    `/api/datasets/${encodeURIComponent(datasetId)}/levels?column=${encodeURIComponent(column)}`
  );
}

export async function getData(datasetId: string, opts?: {
  columns?: string[];
  offset?: number;
  limit?: number;
  labels?: boolean;
  search?: string;
}): Promise<ArrayBuffer> {
  const params = new URLSearchParams();
  if (opts?.columns) params.set("columns", opts.columns.join(","));
  if (opts?.offset != null) params.set("offset", String(opts.offset));
  if (opts?.limit != null) params.set("limit", String(opts.limit));
  if (opts?.labels) params.set("labels", "true");
  if (opts?.search) params.set("search", opts.search);
  const qs = params.toString();
  const res = await engineFetch(
    `${engineBase()}/api/datasets/${encodeURIComponent(datasetId)}/data${qs ? `?${qs}` : ""}`
  );
  if (!res.ok) throw new Error(`GET data failed (${res.status}): ${await errDetail(res)}`);
  return res.arrayBuffer();
}

// ----------------------------------------------------------------------
// analysis
// ----------------------------------------------------------------------

export function getTests(): Promise<TestInfo[]> {
  return getJSON("/api/tests");
}

export interface TestGroup {
  main: string;
  sub: string | null;
  tests: string[];
}

export function getTestsGrouped(): Promise<TestGroup[]> {
  return getJSON("/api/tests/grouped");
}

export type ValidationTier = { tier: string; label: string; meaning: string; evidence?: string[] };
export type ValidationTiers = {
  counts: Record<string, number>;
  labels: Record<string, string>;
  meaning: Record<string, string>;
  analyses: Record<string, ValidationTier>;
};
let tiersPromise: Promise<ValidationTiers> | null = null;

/** Every analysis's validation tier (cached for the session). */
export function getValidationTiers(): Promise<ValidationTiers> {
  if (!tiersPromise) tiersPromise = getJSON<ValidationTiers>("/api/validation/tiers");
  return tiersPromise;
}

const finderCatalogCache = new Map<string, Promise<FinderCatalog>>();

export function getFinderCatalog(
  force = false,
  includeDetails = false,
): Promise<FinderCatalog> {
  const key = includeDetails ? "full" : "slim";
  if (!force) {
    const cached = finderCatalogCache.get(key);
    if (cached) return cached;
  }
  const query = includeDetails ? "" : "?include_details=false";
  const promise = getJSON<FinderCatalog>(
    `/api/finder/catalog${query}`,
  ).catch((e) => {
    // Allow a retry after a failed start-up request.
    finderCatalogCache.delete(key);
    throw e;
  });
  finderCatalogCache.set(key, promise);
  return promise;
}

const finderDefinitionCache = new Map<string, Promise<FinderDefinition>>();

export function getFinderDefinition(testId: string): Promise<FinderDefinition> {
  const cached = finderDefinitionCache.get(testId);
  if (cached) return cached;
  const promise = getJSON<FinderDefinition>(
    `/api/finder/definition/${encodeURIComponent(testId)}`,
  ).catch((e) => {
    finderDefinitionCache.delete(testId);
    throw e;
  });
  finderDefinitionCache.set(testId, promise);
  return promise;
}

/** Published references for a test's methods paragraph; [] on any error. */
export async function getTestCitations(testId: string): Promise<string[]> {
  try {
    const r = await getJSON<{ citations?: string[] }>(
      `/api/tests/${encodeURIComponent(testId)}/citations`,
    );
    return Array.isArray(r.citations) ? r.citations : [];
  } catch {
    return [];
  }
}

export async function finderMatch(input: {
  objective: string;
  refinement?: string;
  dependent_var?: string;
  independent_var?: string;
  groups?: string;
  relation?: string;
  distribution?: string;
}): Promise<FinderMatchResponse> {
  const res = await engineFetch(`${engineBase()}/api/finder/match`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
  if (!res.ok) throw new Error(await errDetail(res));
  return res.json();
}

export async function analyze(spec: {
  test_id: string;
  dataset_id: string;
  params: Record<string, unknown>;
}): Promise<Result> {
  const res = await engineFetch(`${engineBase()}/api/analyze`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(spec),
  });
  if (!res.ok) throw new Error(`analyze failed (${res.status}): ${await errDetail(res)}`);
  return res.json();
}

/** Code that reproduces an analysis outside the app (R or Python). */
export async function analysisCode(spec: {
  test_id: string;
  dataset_id: string;
  params: Record<string, unknown>;
}): Promise<{ language: string; code: string; filename: string }> {
  const res = await engineFetch(`${engineBase()}/api/analyze/code`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(spec),
  });
  if (!res.ok) throw new Error(`code export failed (${res.status}): ${await errDetail(res)}`);
  return res.json();
}

export function getCalculatorSpec(calculatorId: string): Promise<any> {
  return getJSON(`/api/calculators/${calculatorId}/spec`);
}

export function getCalculators(): Promise<any[]> {
  return getJSON("/api/calculators");
}

export async function calculate(
  calculatorId: string,
  params: Record<string, unknown>,
  signal?: AbortSignal,
): Promise<Result> {
  const res = await engineFetch(`${engineBase()}/api/calculators/${calculatorId}/calculate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(params),
    signal,
  });
  if (!res.ok) throw new Error(`calculate failed (${res.status}): ${await errDetail(res)}`);
  return res.json();
}

export type SummaryResult = AnalysisResult & { error?: string };

export async function summaryCompute(
  testId: string,
  params: Record<string, unknown>,
): Promise<SummaryResult> {
  const res = await engineFetch(`${engineBase()}/api/summary/compute`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ test_id: testId, params }),
  });
  if (!res.ok) throw new Error(`summaryCompute failed (${res.status}): ${await errDetail(res)}`);
  return res.json();
}

// ----------------------------------------------------------------------
// graph builder & explorer
// ----------------------------------------------------------------------

/** A chart-specific option described by the engine (rendered generically). */
export interface BuilderChartOption {
  key: string;
  label: string;
  kind: "number" | "boolean" | "select";
  default: number | boolean | string | null;
  min?: number;
  max?: number;
  step?: number | "any";
  options?: string[];
}

/** Roles and options of a chart whose layout is defined by the engine. */
export interface BuilderChartMeta {
  required: string[];
  optional: string[];
  /** What each role means for this chart (e.g. x = "Time"). */
  labels: Record<string, string>;
  /** Roles that only accept numeric variables. */
  numeric: string[];
  hint: string;
  options: BuilderChartOption[];
}

export interface BuilderCatalog {
  categories: { category: string; charts: string[] }[];
  meta?: Record<string, BuilderChartMeta>;
  /** Charts that accept several (X, Y) column pairs as separate series. */
  series_charts?: string[];
  /** The axes each series supplies, per chart (["x","y"] or ["x","y","z"]). */
  series_axes?: Record<string, ("x" | "y" | "z")[]>;
}

export async function getBuilderCatalog(): Promise<BuilderCatalog> {
  return getJSON("/api/graph/builder/catalog");
}

/** One series of a multi-series chart: an X column, a Y column and a legend name. */
export interface BuilderSeries {
  x: string;
  y: string;
  /** Third axis, for charts whose series are (X, Y, Z) triples. */
  z?: string;
  name?: string;
}

export interface BuilderRenderRequest {
  dataset_id: string;
  chart_type: string;
  mapping: Record<string, string | string[] | BuilderSeries[]>;
  opts: Record<string, unknown>;
  max_rows?: number;
}

export interface BuilderRenderResult {
  plotly: { data: unknown[]; layout: Record<string, unknown> };
  /** Present when a live preview was drawn from a random sample of the rows. */
  sampled?: { shown: number; total: number };
}

/** With `max_rows` the engine draws a fast preview (sampling large datasets);
 *  without it every row is charted. */
export async function renderBuilderChart(
  body: BuilderRenderRequest,
  signal?: AbortSignal,
): Promise<BuilderRenderResult> {
  const path = body.max_rows ? "preview" : "render";
  const res = await engineFetch(`${engineBase()}/api/graph/builder/${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  });
  // A 400 carries a message written for the user (which variable, why).
  if (!res.ok) {
    const detail = await errDetail(res);
    throw new Error(res.status === 400 ? detail : `render failed (${res.status}): ${detail}`);
  }
  return res.json();
}

export interface ExplorerCatalog {
  categories: {
    category: string;
    graphs: {
      id: string;
      name: string;
      controls: {
        name: string;
        kind: string;
        min?: number;
        max?: number;
        step?: number;
        default?: unknown;
        options?: (string | number)[];
        help?: string;
        /** Only show this control while another control has one of these values. */
        show_if?: Record<string, (string | number)[]>;
      }[];
      help: Record<string, string[]>;
    }[];
  }[];
}

export async function getExplorerCatalog(): Promise<ExplorerCatalog> {
  return getJSON("/api/graph/explorer/catalog");
}

export async function renderExplorerGraph(
  graph_id: string,
  controls: Record<string, unknown>,
  dataset_id?: string,
  signal?: AbortSignal,
): Promise<{
  plotly: { data: unknown[]; layout: Record<string, unknown> };
}> {
  const res = await engineFetch(`${engineBase()}/api/graph/explorer/render`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ graph_id, controls, dataset_id }),
    signal,
  });
  if (!res.ok) throw new Error(`render failed (${res.status}): ${await errDetail(res)}`);
  return res.json();
}

export async function convertEffectSize(
  conversion: string,
  params: Record<string, number>,
): Promise<{ result?: number; label?: string; error?: string }> {
  const res = await engineFetch(`${engineBase()}/api/calculators/effect-size-convert`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ conversion, params }),
  });
  if (!res.ok) throw new Error(`convert failed (${res.status}): ${await errDetail(res)}`);
  return res.json();
}

export interface ObservedEffect {
  scale: string;
  label: string;
  value: number;
  ci_low: number;
  ci_high: number;
  hedges_g: number;
  n1: number;
  n2: number;
  group1: string;
  group2: string;
}

export async function observedEffect(body: {
  dataset_id: string;
  dv: string;
  group: string;
  group1?: string | null;
  group2?: string | null;
  alpha?: number;
}): Promise<ObservedEffect> {
  const res = await engineFetch(`${engineBase()}/api/calculators/observed-effect`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(`observed effect failed (${res.status}): ${await errDetail(res)}`);
  return res.json();
}

// ----------------------------------------------------------------------
// distributions
// ----------------------------------------------------------------------

export interface DistributionParam {
  name: string;
  label: string;
  min?: number;
  max?: number;
  step?: number;
  default?: unknown;
  int?: boolean;
  kind?: string;
  options?: string[];
}

export interface DistributionMeta {
  id: string;
  name: string;
  type: "Discrete" | "Continuous";
  params: DistributionParam[];
  formula: string;
}

export interface DistributionsCatalog {
  distributions: DistributionMeta[];
  clt: {
    sources: { name: string; params: DistributionParam[] }[];
    defaults: { n: number; reps: number; bins: number };
  };
  overlay: { dists: { name: string; params: DistributionParam[] }[] };
  sampling: {
    dists: { name: string; params: DistributionParam[] }[];
    defaults: { n: number; bins: number };
  };
  rdg: {
    dists: { name: string; discrete: boolean; params: DistributionParam[] }[];
    defaults: { rows: number; cols: number; seed: number };
  };
  fit: { dists: { id: string; name: string }[] };
}

export async function getDistributionsCatalog(): Promise<DistributionsCatalog> {
  return getJSON("/api/distributions/catalog");
}

export interface DistributionPlotResult {
  figure: { data: unknown[]; layout: Record<string, unknown> };
  figure_cdf?: { data: unknown[]; layout: Record<string, unknown> };
  table?: { columns: string[]; rows: number[][] };
  metrics: { label: string; value: string; delta?: string | null }[];
  moments_note?: string | null;
  interpretation: string;
  applications: string[];
  associated_tests: string[];
}

async function postJSON<T>(path: string, body: unknown): Promise<T> {
  const res = await engineFetch(`${engineBase()}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(`POST ${path} failed (${res.status}): ${await errDetail(res)}`);
  return res.json();
}

export function plotDistribution(
  distId: string,
  params: Record<string, unknown>,
): Promise<DistributionPlotResult> {
  return postJSON("/api/distributions/plot", { dist_id: distId, params });
}

export function distributionProbability(
  distId: string,
  params: Record<string, unknown>,
  mode: "prob" | "quantile",
  value: number,
): Promise<{ value: number; text: string }> {
  return postJSON("/api/distributions/probability", {
    dist_id: distId,
    params,
    mode,
    value,
  });
}

export interface CltResult {
  figures: { title: string; figure: { data: unknown[]; layout: Record<string, unknown> } }[];
  qq: { data: unknown[]; layout: Record<string, unknown> } | null;
  metrics: { label: string; value: string; delta?: string | null }[];
  normality: string;
  explanation: string;
}

export function runClt(body: {
  source: string;
  params: Record<string, unknown>;
  n: number;
  reps: number;
  bins: number;
  show_normal: boolean;
  show_qq: boolean;
  seed: number | null;
}): Promise<CltResult> {
  return postJSON("/api/distributions/clt", body);
}

export interface OverlayResult {
  figure: { data: unknown[]; layout: Record<string, unknown> };
  interpretation: string;
}

export function runOverlay(
  dist1: string,
  params1: Record<string, unknown>,
  dist2: string,
  params2: Record<string, unknown>,
): Promise<OverlayResult> {
  return postJSON("/api/distributions/overlay", { dist1, params1, dist2, params2 });
}

export interface SamplingResult {
  figure: { data: unknown[]; layout: Record<string, unknown> };
  metrics: { label: string; value: string }[];
  interpretation: string;
}

export function runSampling(
  dist: string,
  n: number,
  bins: number,
  params: Record<string, unknown>,
  seed: number | null,
): Promise<SamplingResult> {
  return postJSON("/api/distributions/sampling", { dist, n, bins, params, seed });
}

export interface GenerateResult {
  preview: { columns: string[]; rows: (number | string)[][] };
  describe: {
    column: string;
    count: number;
    mean: number;
    std: number | null;
    min: number;
    p25: number;
    p50: number;
    p75: number;
    max: number;
  }[];
  figure: { data: unknown[]; layout: Record<string, unknown> };
  summary: { shape: [number, number]; distribution: string; parameters: unknown[] };
  syntax: string;
}

export function generateData(body: {
  dist: string;
  params: Record<string, unknown>;
  rows: number;
  cols: number;
  fixed_seed: boolean;
  seed: number | null;
  clamp_min: number | null;
  clamp_max: number | null;
  round_decimals: number | null;
  force_int: boolean;
}): Promise<GenerateResult> {
  return postJSON("/api/distributions/generate", body);
}

export function generateCsv(body: {
  dist: string;
  params: Record<string, unknown>;
  rows: number;
  cols: number;
  fixed_seed: boolean;
  seed: number | null;
  clamp_min: number | null;
  clamp_max: number | null;
  round_decimals: number | null;
  force_int: boolean;
}): Promise<{ csv: string }> {
  return postJSON("/api/distributions/generate-csv", body);
}

export interface PatternedResult {
  preview: { columns: string[]; rows: string[][] };
  csv: string;
  summary: {
    kind: string;
    length: number;
    numeric: boolean;
    groups: number;
    shuffled: boolean;
    cols: number;
  };
  composition: {
    tokens: string[];
    observed: number[];
    expected: number[];
    draws: number;
  } | null;
  composition_figure: { data: unknown[]; layout: Record<string, unknown> } | null;
  syntax: string;
}

export function generatePatterned(body: {
  kind: string;
  values: string;
  start: number;
  end: number;
  step: number;
  repeat_each: number;
  repeat_sequence: number;
  groups: number;
  shuffle: boolean;
  seed: number | null;
  alphabet: string;
  length_min: number;
  length_max: number;
  count: number;
  cols: number;
  probs: string;
  gc_target: number | null;
  no_repeat: boolean;
  unique: boolean;
  case: string;
  separator: number;
  prefix: string;
  suffix: string;
}): Promise<PatternedResult> {
  return postJSON("/api/distributions/patterned", body);
}

export interface FitResultEntry {
  id: string;
  name: string;
  params: Record<string, number>;
  ad: number;
  ks: number;
  ks_p: number;
  figure?: { data: unknown[]; layout: Record<string, unknown> };
}

export function fitDistributions(body: {
  dataset_id: string;
  column: string;
  candidates: string[];
  max_rows?: number;
}): Promise<{ results: FitResultEntry[]; n: number }> {
  return postJSON("/api/distributions/fit", body);
}

// ─── EPI CALCULATOR ──────────────────────────────────────────────────

export function epiCumulativeIncidence(body: {
  cases: number;
  population_at_risk: number;
  follow_up_time?: number;
  alpha?: number;
}): Promise<EpiResult> {
  return postJSON("/api/epi/cumulative-incidence", body);
}

export function epiIncidenceRate(body: {
  cases: number;
  person_time: number;
  multiplier?: number;
  alpha?: number;
}): Promise<EpiResult> {
  return postJSON("/api/epi/incidence-rate", body);
}

export function epiNNH(body: {
  risk_exposed: number;
  risk_unexposed: number;
}): Promise<EpiResult> {
  return postJSON("/api/epi/nnh", body);
}

export function epiSMR(body: {
  observed: number;
  expected: number;
  alpha?: number;
}): Promise<EpiResult> {
  return postJSON("/api/epi/smr", body);
}

export function epiDSR(body: {
  observed_counts: number[];
  standard_rates: number[];
  standard_pop: number[];
  multiplier?: number;
}): Promise<EpiResult> {
  return postJSON("/api/epi/dsr", body);
}

export function epiISR(body: {
  observed_counts: number[];
  reference_rates: number[];
  study_pop: number[];
  multiplier?: number;
}): Promise<EpiResult> {
  return postJSON("/api/epi/isr", body);
}

export function epiRateRatio(body: {
  cases_e: number;
  pt_e: number;
  cases_u: number;
  pt_u: number;
  alpha?: number;
}): Promise<EpiResult> {
  return postJSON("/api/epi/rate-ratio", body);
}

export function epiRateDifference(body: {
  cases_e: number;
  pt_e: number;
  cases_u: number;
  pt_u: number;
  multiplier?: number;
  alpha?: number;
}): Promise<EpiResult> {
  return postJSON("/api/epi/rate-difference", body);
}

export function epiPrevalence(body: {
  cases: number;
  population: number;
  alpha?: number;
}): Promise<EpiResult> {
  return postJSON("/api/epi/prevalence", body);
}

export function epiPOR(body: {
  cases_exp: number;
  non_cases_exp: number;
  cases_unexp: number;
  non_cases_unexp: number;
  alpha?: number;
}): Promise<EpiResult> {
  return postJSON("/api/epi/prevalence-odds-ratio", body);
}

export function epiPrevalenceRatio(body: {
  cases_exp: number;
  n_exp: number;
  cases_unexp: number;
  n_unexp: number;
  alpha?: number;
}): Promise<EpiResult> {
  return postJSON("/api/epi/prevalence-ratio", body);
}

export function epiAttributableFractions(body: {
  a: number;
  b: number;
  c: number;
  d: number;
}): Promise<EpiResult> {
  return postJSON("/api/epi/attributable-fractions", body);
}

export function epiImpactFraction(body: {
  cases_observed: number;
  risk_exposed: number;
  risk_unexposed: number;
  prevalence_exposure: number;
}): Promise<EpiResult> {
  return postJSON("/api/epi/impact-fraction", body);
}

export function epiMultiWaySensitivity(body: {
  base_or: number;
  params: Array<{ name: string; values: number[]; bias_factor_func?: (v: number) => number }>;
}): Promise<EpiResult> {
  return postJSON("/api/epi/multi-way-sensitivity", body);
}

export function epiReclassification(body: {
  events: Array<{ old: number; new: number }>;
  non_events: Array<{ old: number; new: number }>;
  cutoffs_old: number[];
  cutoffs_new: number[];
}): Promise<EpiResult> {
  return postJSON("/api/epi/reclassification", body);
}

export function epiCIF(body: {
  events: Array<{ cause: string; events_at_time: number[] }>;
  times: number[];
}): Promise<EpiResult> {
  return postJSON("/api/epi/cif", body);
}

export function epiGraysTest(body: {
  cif_group1: number[];
  cif_group2: number[];
  weights?: number[];
}): Promise<EpiResult> {
  return postJSON("/api/epi/grays-test", body);
}

export function epiPoissonRegression(body: {
  events: number[];
  person_time: number[];
  covariates: Record<string, number[]>;
  alpha?: number;
}): Promise<EpiResult> {
  return postJSON("/api/epi/poisson-regression", body);
}

export function epiKMCompeting(body: {
  times: number[];
  events: number[];
  censoring: number[];
  group_label?: string;
}): Promise<EpiResult> {
  return postJSON("/api/epi/km-competing", body);
}

// ----------------------------------------------------------------------
// evidence synthesis (R-backed meta-analysis)
// ----------------------------------------------------------------------

export interface MetaInputMode {
  id: string;
  label: string;
  columns: string[];
  measures: string[];
  default_measure: string;
  help: string;
  default_analysis?: string;
}

export interface MetaMethodsCatalog {
  input_modes: MetaInputMode[];
  models: { id: string; label: string }[];
  estimators: { id: string; label: string }[];
  analyses: { id: string; label: string; mode?: string }[];
}

export interface RHealth {
  r_available: boolean;
  rscript: string | null;
  r_version: string | null;
  bundled: boolean;
  expected_packages: string[];
  installed_packages: Record<string, string>;
  missing_packages: string[];
  error: string | null;
}

export interface MetaComputeRequest {
  analysis: string;
  measure: string;
  data: Record<string, (string | number | null)[]>;
  model?: string;
  method?: string;
  knha?: boolean;
  level?: number;
  add?: number;
  title?: string;
  mods?: Record<string, (string | number | null)[]>;
  alpha?: number;
  power?: number;
  effect?: number | null;
  n?: number[] | null;
  tool?: string;
  small_values?: "good" | "bad";
}

export function getMetaMethods(): Promise<MetaMethodsCatalog> {
  return getJSON("/api/meta/methods");
}

export function getRHealth(): Promise<RHealth> {
  return getJSON("/api/r/health");
}

export function metaCompute(body: MetaComputeRequest): Promise<{
  result: Result;
  r_result: Record<string, unknown>;
}> {
  return postJSON("/api/meta/compute", body);
}

export function metaRScript(body: MetaComputeRequest): Promise<{ script: string }> {
  return postJSON("/api/meta/r-script", body);
}

export function metaRevmanExport(
  body: MetaComputeRequest,
): Promise<{ filename: string; csv: string }> {
  return postJSON("/api/meta/revman/export", body);
}

export function metaRevmanParse(
  csv: string,
): Promise<{ mode: string; data: Record<string, string[]>; n: number }> {
  return postJSON("/api/meta/revman/parse", { csv });
}

// ----------------------------------------------------------------------
// generic R bridge (Phase R1)
// ----------------------------------------------------------------------

export function getRActions(): Promise<{ actions: string[] }> {
  return getJSON("/api/r/actions");
}

export function rCompute(
  action: string,
  params: Record<string, unknown> = {},
): Promise<{ result: unknown }> {
  return postJSON("/api/r/compute", { action, params });
}

export interface RFileResponse {
  filename: string;
  mime: string;
  base64: string;
}

export function rFile(
  action: string,
  params: Record<string, unknown> = {},
): Promise<RFileResponse> {
  return postJSON("/api/r/file", { action, params });
}

// ----------------------------------------------------------------------
// reporting (Phase R3)
// ----------------------------------------------------------------------

export function reportCompute(
  action: string,
  params: Record<string, unknown> = {},
): Promise<{ result: Result; r_result: Record<string, unknown> }> {
  return postJSON("/api/report/compute", { action, params });
}

// ----------------------------------------------------------------------
// user scripting (Python console)
// ----------------------------------------------------------------------

export interface ScriptRunBody {
  language?: string;
  source: string;
  dataset_id?: string | null;
  datasets?: string[];
  params?: Record<string, unknown>;
  timeout?: number | null;
  seed?: number | null;
  title?: string | null;
  record?: boolean;
}

export interface SavedDatasetRef {
  name: string;
  dataset_id: string;
  rows: number;
  cols: number;
}

export interface ScriptEnvelope {
  ok: boolean;
  blocks: AnalysisResult["blocks"];
  steps: AnalysisResult["steps"];
  saved_datasets: SavedDatasetRef[];
  stdout: string;
  stderr: string;
  error: string | null;
  traceback: string | null;
  session: Record<string, unknown>;
  duration_ms: number;
  run_id?: string;
  title?: string;
}

export interface ScriptExample {
  id: string;
  title: string;
  description: string;
  category: string;
  language: "python" | "r";
  dataset: string | null;
  source: string;
}

export interface SdkSymbol {
  name: string;
  kind: "function" | "value";
  doc: string;
}

export function runScript(body: ScriptRunBody): Promise<ScriptEnvelope> {
  return postJSON("/api/script/run", body);
}

export function submitScriptJob(body: ScriptRunBody): Promise<{ run_id: string }> {
  return postJSON("/api/script/jobs", body);
}

export function getScriptJob(runId: string): Promise<{
  status: "running" | "done" | "error";
  result: ScriptEnvelope | null;
  error: string | null;
}> {
  return getJSON(`/api/script/jobs/${encodeURIComponent(runId)}`);
}

export async function cancelScriptJob(runId: string): Promise<{ cancelled: boolean }> {
  return postJSON(`/api/script/jobs/${encodeURIComponent(runId)}/cancel`, {});
}

export function getScriptExamples(): Promise<{ examples: ScriptExample[] }> {
  return getJSON("/api/script/examples");
}

export function getScriptSdk(): Promise<{
  symbols: SdkSymbol[];
  r_symbols?: SdkSymbol[];
  languages: string[];
}> {
  return getJSON("/api/script/sdk");
}

export function getScriptSession(): Promise<Record<string, unknown>> {
  return getJSON("/api/script/session");
}

export function exportScript(
  source: string,
  language = "python",
): Promise<{ filename: string; code: string; language: string }> {
  return postJSON("/api/script/export", { source, language });
}

// ----------------------------------------------------------------------
// run history (reproducibility: replay + code export)
// ----------------------------------------------------------------------

export interface RunRecord {
  id: string;
  ts: string;
  kind: string;
  ref: string;
  title: string;
  dataset_id: string | null;
  language: string | null;
  params: Record<string, unknown>;
  source: string | null;
  status: string;
  duration_ms: number | null;
  seed: number | null;
  engine: string | null;
}

export function getRuns(kind?: string): Promise<{ runs: RunRecord[] }> {
  const qs = kind ? `?kind=${encodeURIComponent(kind)}` : "";
  return getJSON(`/api/runs${qs}`);
}

export function getRunCode(runId: string): Promise<{ language: string; code: string }> {
  return getJSON(`/api/runs/${encodeURIComponent(runId)}/code`);
}

export function replayRun(runId: string): Promise<ScriptEnvelope> {
  return postJSON(`/api/runs/${encodeURIComponent(runId)}/replay`, {});
}

export function getRunRecipe(runId: string): Promise<Record<string, unknown>> {
  return getJSON(`/api/runs/${encodeURIComponent(runId)}/recipe`);
}

export interface BatchSummary {
  total: number;
  ran: number;
  ok: number;
  failed: number;
  skipped: number;
}

export interface BatchResult extends ScriptEnvelope {
  recipe?: {
    kind: string | null;
    title: string | null;
    test_id?: string | null;
    dataset_id?: string | null;
  };
}

export interface BatchPayload {
  results: BatchResult[];
  summary: BatchSummary;
}

export function runsBatch(
  runIds: string[],
  stopOnError = false,
): Promise<BatchPayload> {
  return postJSON("/api/runs/batch", { run_ids: runIds, stop_on_error: stopOnError });
}

export function scriptBatch(
  recipes: Record<string, unknown>[],
  stopOnError = false,
): Promise<BatchPayload> {
  return postJSON("/api/script/batch", { recipes, stop_on_error: stopOnError });
}

// ----------------------------------------------------------------------
// automation: pipelines + schedules
// ----------------------------------------------------------------------

export interface PipelineStep {
  kind: "prep" | "analysis" | "script";
  title?: string;
  test_id?: string;
  params?: Record<string, unknown>;
  language?: string;
  source?: string;
  seed?: number | null;
}

export interface Pipeline {
  id: string;
  name: string;
  dataset_id: string | null;
  steps: PipelineStep[];
  n_steps?: number;
  updated_ts?: string;
}

export interface PipelineRun {
  results: BatchResult[];
  summary: BatchSummary;
  source_dataset_id: string | null;
  output_dataset_id: string | null;
  working_dataset_id: string | null;
}

export function getPipelines(): Promise<{ pipelines: Pipeline[] }> {
  return getJSON("/api/pipelines");
}

export function savePipeline(body: {
  id?: string | null;
  name: string;
  dataset_id: string | null;
  steps: PipelineStep[];
}): Promise<Pipeline> {
  return postJSON("/api/pipelines", body);
}

export function getPipeline(id: string): Promise<Pipeline> {
  return getJSON(`/api/pipelines/${encodeURIComponent(id)}`);
}

export async function deletePipeline(id: string): Promise<{ deleted: boolean }> {
  const res = await engineFetch(`${engineBase()}/api/pipelines/${encodeURIComponent(id)}`, {
    method: "DELETE",
  });
  if (!res.ok) throw new Error(await errDetail(res));
  return res.json();
}

export function runPipeline(id: string): Promise<PipelineRun> {
  return postJSON(`/api/pipelines/${encodeURIComponent(id)}/run`, {});
}

export function runPipelineAdhoc(body: {
  name?: string;
  dataset_id: string | null;
  steps: PipelineStep[];
}): Promise<PipelineRun> {
  return postJSON("/api/pipelines/run", body);
}

export interface PipelineExample {
  id: string;
  title: string;
  description: string;
  category: string;
  dataset: string | null;
  steps: PipelineStep[];
}

export function getPipelineExamples(): Promise<{ examples: PipelineExample[] }> {
  return getJSON("/api/pipelines/examples");
}

export interface Schedule {
  id: string;
  name: string;
  kind: "pipeline" | "recipe";
  ref_id: string | null;
  payload: Record<string, unknown>;
  interval_minutes: number;
  enabled: boolean;
  last_run_ts: string | null;
  last_status: string | null;
  created_ts: string | null;
}

export function getSchedules(): Promise<{ schedules: Schedule[] }> {
  return getJSON("/api/schedules");
}

export function createSchedule(body: Partial<Schedule>): Promise<Schedule> {
  return postJSON("/api/schedules", body);
}

export function updateSchedule(
  id: string,
  body: Partial<Schedule>,
): Promise<Schedule> {
  return engineFetch(`${engineBase()}/api/schedules/${encodeURIComponent(id)}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  }).then(async (res) => {
    if (!res.ok) throw new Error(await errDetail(res));
    return res.json();
  });
}

export function deleteSchedule(id: string): Promise<{ deleted: boolean }> {
  return engineFetch(`${engineBase()}/api/schedules/${encodeURIComponent(id)}`, {
    method: "DELETE",
  }).then(async (res) => {
    if (!res.ok) throw new Error(await errDetail(res));
    return res.json();
  });
}

export function runSchedule(id: string): Promise<{ status: string; schedule: Schedule }> {
  return postJSON(`/api/schedules/${encodeURIComponent(id)}/run`, {});
}

export interface ScheduleResult {
  result: { results: BatchResult[]; summary: BatchSummary } | null;
  last_run_ts: string | null;
  last_status: string | null;
}

export function getScheduleResult(id: string): Promise<ScheduleResult> {
  return getJSON(`/api/schedules/${encodeURIComponent(id)}/result`);
}

export function deleteRun(runId: string): Promise<{ deleted: boolean }> {
  return engineFetch(`${engineBase()}/api/runs/${encodeURIComponent(runId)}`, {
    method: "DELETE",
  }).then(async (res) => {
    if (!res.ok) throw new Error(await errDetail(res));
    return res.json();
  });
}

export function clearRuns(): Promise<{ cleared: number }> {
  return postJSON("/api/runs/clear", {});
}

// ----------------------------------------------------------------------
// analysis readiness
// ----------------------------------------------------------------------

export interface ReadinessIssue {
  level: "warning" | "info";
  code: string;
  message: string;
  column?: string;
  columns?: string[];
  hint?: string;
}

export interface Readiness {
  dataset_id: string;
  rows: number;
  cols: number;
  issues: ReadinessIssue[];
  n_issues: number;
}

export function getReadiness(datasetId: string): Promise<Readiness> {
  return getJSON(`/api/datasets/${encodeURIComponent(datasetId)}/readiness`);
}

// ----------------------------------------------------------------------
// output log (persisted) and project files (.mishkah)
// ----------------------------------------------------------------------

export function getOutputEntries(): Promise<{ entries: RunEntry[] }> {
  return getJSON("/api/output");
}

export async function putOutputEntry(entry: RunEntry, position?: number): Promise<void> {
  const res = await engineFetch(`${engineBase()}/api/output/${encodeURIComponent(entry.id)}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ entry, position }),
  });
  if (!res.ok) throw new Error(`PUT output failed (${res.status}): ${await errDetail(res)}`);
}

export async function deleteOutputEntry(id: string): Promise<void> {
  const res = await engineFetch(`${engineBase()}/api/output/${encodeURIComponent(id)}`, {
    method: "DELETE",
  });
  if (!res.ok) throw new Error(`DELETE output failed (${res.status}): ${await errDetail(res)}`);
}

export function orderOutputEntries(ids: string[]): Promise<{ ordered: number }> {
  return postJSON("/api/output/order", { ids });
}

/** Start a fresh Output log: the engine sets the current one aside. */
export function archiveOutput(): Promise<{ archived: number; autosavePaused: string | null }> {
  return postJSON("/api/output/archive", {});
}

/** How many results from earlier sessions are set aside. */
export function getOutputArchiveCount(): Promise<{ count: number }> {
  return getJSON("/api/output/archive");
}

/** Bring the earlier results back; returns the whole log. */
export function restoreOutputArchive(): Promise<{ entries: RunEntry[] }> {
  return postJSON("/api/output/archive/restore", {});
}

export async function deleteOutputArchive(): Promise<void> {
  const res = await engineFetch(`${engineBase()}/api/output/archive`, { method: "DELETE" });
  if (!res.ok) throw new Error(`Could not delete the earlier output (${res.status}): ${await errDetail(res)}`);
}

export interface ProjectImportResult {
  datasets: Record<string, string>;
  missing_builtin: string[];
  /** What the user should know about the opened datasets (a setting put back, or one that is lost). */
  warnings?: string[];
  entries: RunEntry[];
  manifest: { created?: string; app_version?: string; git_sha?: string | null };
  notes?: string;
  /** The project's report builder documents (replacing the current ones). */
  reports?: unknown[];
}

export interface VerifyReport {
  entries: { id: string; title: string; status: "identical" | "same" | "differs" | "error" | "skipped";
             max_rel_diff?: number; detail?: string | null }[];
  counts: Record<string, number>;
}

/** Re-run every saved result and compare its numbers with the saved ones. */
export async function verifyProject(): Promise<VerifyReport> {
  const res = await engineFetch(`${engineBase()}/api/project/verify`, { method: "POST" });
  if (!res.ok) throw new Error(await errDetail(res));
  return res.json();
}

export function getProjectNotes(): Promise<string> {
  return getJSON("/api/project/notes").then((r: unknown) => (r as { notes: string }).notes);
}

export async function setProjectNotes(notes: string): Promise<void> {
  const res = await engineFetch(`${engineBase()}/api/project/notes`, {
    method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ notes }),
  });
  if (!res.ok) throw new Error(await errDetail(res));
}

export function getAutosave(): Promise<string | null> {
  return getJSON("/api/project/autosave").then((r: unknown) => (r as { path: string | null }).path);
}

/** Keep a .mishkah file at `path` up to date (null turns it off). */
export async function setAutosave(path: string | null): Promise<string | null> {
  const res = await engineFetch(`${engineBase()}/api/project/autosave`, {
    method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ path }),
  });
  if (!res.ok) throw new Error(await errDetail(res));
  return ((await res.json()) as { path: string | null }).path;
}

export interface UnusedDataset {
  id: string;
  label: string;
  n: number;
}

/** What saving the project would write; `unused`: the user's datasets that it would leave out. */
export function getProjectContents(): Promise<{ empty: boolean; used: string[]; unused: UnusedDataset[] }> {
  return getJSON("/api/project/contents");
}

/** Download the current project: Output, tables, reports and the datasets they use, plus those in `include`. */
export async function exportProject(include: string[] = []): Promise<{ blob: Blob; filename: string }> {
  const query = include.length ? `?${new URLSearchParams(include.map((id) => ["include", id]))}` : "";
  const res = await engineFetch(`${engineBase()}/api/project/export${query}`);
  if (!res.ok) throw new Error(`Saving the project failed (${res.status}): ${await errDetail(res)}`);
  const disposition = res.headers.get("Content-Disposition") ?? "";
  const filename = /filename="([^"]+)"/.exec(disposition)?.[1] ?? "analysis.mishkah";
  return { blob: await res.blob(), filename };
}

/** Open a project file: registers its datasets and replaces the Output log. */
export async function importProject(file: File): Promise<ProjectImportResult> {
  const form = new FormData();
  form.append("file", file);
  const res = await engineFetch(`${engineBase()}/api/project/import`, { method: "POST", body: form });
  if (!res.ok) throw new Error(await errDetail(res));
  return res.json();
}

// ── report builder documents (engine/routers/report.py) ─────────────────────

export async function getReports(): Promise<unknown[]> {
  return (await getJSON<{ reports: unknown[] }>("/api/reports")).reports;
}

export async function putReport(doc: { id: string }): Promise<void> {
  const res = await engineFetch(`${engineBase()}/api/reports/${encodeURIComponent(doc.id)}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ doc }),
  });
  if (!res.ok) throw new Error(await errDetail(res));
}
