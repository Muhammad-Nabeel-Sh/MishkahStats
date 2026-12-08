import { derived, writable } from "svelte/store";
import { invoke } from "@tauri-apps/api/core";
import { check, type Update } from "@tauri-apps/plugin-updater";
import { relaunch } from "@tauri-apps/plugin-process";

export type UpdateState = {
  phase: "idle" | "checking" | "none" | "available" | "downloading" | "ready" | "error";
  version?: string;
  notesUrl?: string;
  received?: number;
  total?: number;
  error?: string;
  installKind?: string;
};

const AUTO_CHECK_KEY = "mishkah.updates.autoCheck";
const RELEASES_URL = "https://github.com/Muhammad-Nabeel-Sh/MishkahStats/releases/tag/v";
// Install kinds that can replace themselves; msi and dev get a link instead.
// The plugin applies no timeout unless one is passed; without it a dead
// network leaves "Checking for updates…" showing forever.
const CHECK_TIMEOUT_MS = 30000;
const SELF_UPDATING = ["nsis", "app", "deb"];

function inDesktopApp(): boolean {
  return typeof window !== "undefined" && "__TAURI_INTERNALS__" in window;
}

function loadAutoCheck(): boolean {
  try {
    return localStorage.getItem(AUTO_CHECK_KEY) !== "false";
  } catch {
    return true;
  }
}

export const updateState = writable<UpdateState>({ phase: "idle" });

export const autoCheckEnabled = writable<boolean>(loadAutoCheck());
autoCheckEnabled.subscribe((on) => {
  try {
    localStorage.setItem(AUTO_CHECK_KEY, String(on));
  } catch {
    /* storage unavailable: the setting just won't persist */
  }
});

const dismissed = writable(false);

/** The start-up notice shows while an update is pending (or its download or
 * install failed), until "Later". A failed check has no version: no notice. */
export const noticeVisible = derived([updateState, dismissed], ([$s, $d]) => {
  if ($d) return false;
  if ($s.phase === "error") return $s.version !== undefined;
  return $s.phase === "available" || $s.phase === "downloading" || $s.phase === "ready";
});

/** An update is pending: available, downloading, ready, or its download or
 * install failed (an error that still names a version). */
export const updatePending = derived(updateState, ($s) =>
  $s.phase === "available" || $s.phase === "downloading" || $s.phase === "ready" ||
  ($s.phase === "error" && $s.version !== undefined),
);

export function dismissNotice(): void {
  dismissed.set(true);
}

let pending: Update | null = null;
let downloaded = false;
let installing = false;
let installKind: string | undefined;
let checkPromise: Promise<void> | null = null;
let downloadPromise: Promise<void> | null = null;

function currentPhase(): UpdateState["phase"] {
  let phase: UpdateState["phase"] = "idle";
  updateState.subscribe((s) => (phase = s.phase))();
  return phase;
}

async function readInstallKind(): Promise<string> {
  if (installKind === undefined) installKind = await invoke<string>("install_kind");
  return installKind;
}

export function checkForUpdates(opts: { userInitiated: boolean }): Promise<void> {
  if (!inDesktopApp()) return Promise.resolve();
  if (checkPromise) return checkPromise;
  const phase = currentPhase();
  // Never replace an update that is downloading, downloaded or installing.
  if (installing || phase === "downloading" || phase === "ready") return Promise.resolve();
  checkPromise = doCheck(opts).finally(() => {
    checkPromise = null;
  });
  return checkPromise;
}

async function doCheck(opts: { userInitiated: boolean }): Promise<void> {
  let previous: UpdateState | undefined;
  updateState.update((s) => {
    previous = s;
    return { phase: "checking" };
  });
  try {
    const kind = await readInstallKind();
    const update = await check({ timeout: CHECK_TIMEOUT_MS });
    downloaded = false;
    if (!update) {
      pending = null;
      updateState.set({ phase: "none", installKind: kind });
      return;
    }
    pending = update;
    updateState.set({
      phase: "available",
      version: update.version,
      notesUrl: RELEASES_URL + update.version,
      installKind: kind,
    });
  } catch {
    if (previous?.phase === "available" && pending) {
      updateState.set(previous); // keep the update we already know about
    } else if (opts.userInitiated) {
      updateState.set({
        phase: "error",
        error: "Couldn't check for updates. Check your internet connection and try again.",
      });
    } else {
      updateState.set({ phase: "idle" });
    }
  }
}

export function downloadUpdate(): Promise<void> {
  if (downloadPromise) return downloadPromise;
  if (downloaded) return Promise.resolve();
  downloadPromise = doDownload().finally(() => {
    downloadPromise = null;
  });
  return downloadPromise;
}

async function doDownload(): Promise<void> {
  const update = pending;
  if (!update) throw new Error("No update is available to download.");
  const kind = await readInstallKind();
  if (!SELF_UPDATING.includes(kind)) {
    throw new Error(`This install (${kind}) can't update itself; use the release page.`);
  }
  let received = 0;
  let total: number | undefined;
  const base = { version: update.version, notesUrl: RELEASES_URL + update.version, installKind: kind };
  updateState.set({ phase: "downloading", ...base, received: 0 });
  try {
    await update.download((e) => {
      if (e.event === "Started") total = e.data.contentLength;
      else if (e.event === "Progress") received += e.data.chunkLength;
      updateState.set({ phase: "downloading", ...base, received, total });
    });
    downloaded = true;
    updateState.set({ phase: "ready", ...base, received, total });
  } catch (e) {
    const unverified = /signature/i.test(e instanceof Error ? e.message : String(e));
    updateState.set({
      phase: "error",
      ...base,
      received,
      total,
      error: unverified
        ? "The update could not be verified and was discarded."
        : "The download was interrupted. Check your connection and try again.",
    });
  }
}

export async function restartToUpdate(): Promise<void> {
  const update = pending;
  if (!update || !downloaded || installing || currentPhase() !== "ready") return;
  installing = true;
  const fail = (error: string) => updateState.update((s) => ({ ...s, phase: "error", error }));
  try {
    // Windows only: with the download finished, stop the engine so the
    // installer can replace its files. Elsewhere open files can be replaced.
    const stopsEngine = installKind === "nsis";
    if (stopsEngine) {
      try {
        await invoke("stop_engine");
      } catch {
        fail("Couldn't stop the analysis engine, so the update was not installed. Restart Mishkah Stats and try again.");
        return;
      }
    }
    try {
      await update.install();
    } catch {
      downloaded = false;
      fail(
        stopsEngine
          ? "The update couldn't be installed. Restart Mishkah Stats to try again."
          : "The update couldn't be installed. Download it from the release page instead.",
      );
      return;
    }
    try {
      await relaunch();
    } catch {
      fail("The update is installed. Please restart Mishkah Stats manually.");
    }
  } finally {
    installing = false;
  }
}

/** Checks once shortly after start-up, if the user hasn't turned that off. */
export function startAutoCheck(delayMs = 5000): () => void {
  const timer = setTimeout(() => {
    let on = true;
    autoCheckEnabled.subscribe((v) => (on = v))();
    if (on) void checkForUpdates({ userInitiated: false });
  }, delayMs);
  return () => clearTimeout(timer);
}
