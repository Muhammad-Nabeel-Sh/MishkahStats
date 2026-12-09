/** Start-up "launch prompt" flow: which step is showing, and what it hands on. */
import { get, writable } from "svelte/store";
import { defaultDatasetId } from "./datasetSelect";
import { emptyDraft, type DatasetDraft } from "./defineVariables";
import {
  activeDatasetId,
  datasetPicked,
  datasetPickerOpen,
  openDatasetPicker,
} from "./stores";
import type { DatasetInfo } from "./types";

export type LaunchStage = "closed" | "prompt" | "picker" | "import" | "define";

export const launchStage = writable<LaunchStage>("closed");
/** Kept for the session; Back from the dialog does not clear it. */
export const defineDraft = writable<DatasetDraft>(emptyDraft());
export const pendingImportFile = writable<File | null>(null);
/** Bumped to ask the app to show the spreadsheet view. */
export const openSpreadsheet = writable(0);

export const IMPORT_ACCEPT =
  ".csv,.tsv,.txt,.xlsx,.xlsm,.ods,.sav,.zsav,.por,.dta,.sas7bdat,.xpt,.rds,.parquet";

let pickedAtOpen = 0;

export function choosePicker(): void {
  pickedAtOpen = get(datasetPicked);
  launchStage.set("picker");
  openDatasetPicker();
}

// The initial call arrives with stage "closed", so it is a no-op.
datasetPickerOpen.subscribe((open) => {
  if (open || get(launchStage) !== "picker") return;
  launchStage.set(get(datasetPicked) !== pickedAtOpen ? "closed" : "prompt");
});

export function chooseImport(file: File): void {
  pendingImportFile.set(file);
  launchStage.set("import");
}

export function endImport(cancelled: boolean): void {
  if (get(launchStage) !== "import") return;
  pendingImportFile.set(null);
  launchStage.set(cancelled ? "prompt" : "closed");
}

export function chooseDefine(): void {
  launchStage.set("define");
}

export function backToPrompt(): void {
  launchStage.set("prompt");
}

export function finishCreate(id: string): void {
  activeDatasetId.set(id);
  openSpreadsheet.update((n) => n + 1);
  defineDraft.set(emptyDraft());
  launchStage.set("closed");
}

export function closeLaunch(): void {
  launchStage.set("closed");
}

export function lastTimeLabel(datasets: DatasetInfo[], activeId: string | null): string | null {
  const hit = activeId ? datasets.find((d) => d.id === activeId) : undefined;
  if (hit) return hit.label;
  const fallback = defaultDatasetId(datasets);
  return datasets.find((d) => d.id === fallback)?.label ?? null;
}
