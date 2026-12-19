/**
 * A `.mishkah` project the desktop app was asked to open by the OS (double-click or
 * "Open with"). The Tauri shell keeps the file until the frontend takes it: at launch,
 * and again on a "project-opened" event when a second launch hands it over.
 * The Output page opens it with the same flow as its "Open project…" button.
 */
import { writable } from "svelte/store";
import { currentPage } from "./stores";

/** The project file waiting for the Output page to open it. */
export const pendingProject = writable<File | null>(null);

type Invoke = <T>(cmd: string, args?: Record<string, unknown>) => Promise<T>;

/** Take the shell's waiting project, if any, and hand it to the Output page. */
export async function takeOpenedProject(invoke: Invoke): Promise<boolean> {
  const name = await invoke<string | null>("take_opened_project");
  if (!name) return false;
  const bytes = await invoke<ArrayBuffer>("opened_project_bytes");
  pendingProject.set(new File([bytes], name, { type: "application/zip" }));
  currentPage.set("output");
  return true;
}

/** Desktop only: open a project passed at launch, and any passed while running. */
export async function watchOpenedProjects(): Promise<() => void> {
  const { invoke } = await import("@tauri-apps/api/core");
  const { listen } = await import("@tauri-apps/api/event");
  const take = () => {
    takeOpenedProject(invoke).catch((e) => console.error("Opening the project failed:", e));
  };
  const unlisten = await listen("project-opened", take);
  take();
  return unlisten;
}
