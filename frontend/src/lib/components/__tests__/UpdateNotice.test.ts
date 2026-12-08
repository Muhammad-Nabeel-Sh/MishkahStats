// @vitest-environment jsdom
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import type * as TL from "@testing-library/svelte";

import type * as Updates from "../../updates";
import type UpdateNoticeType from "../UpdateNotice.svelte";

// Fresh modules per test, so "Later" in one test can't hide the notice in another.
let updateState: typeof Updates.updateState;
let downloadUpdate: typeof Updates.downloadUpdate;
let restartToUpdate: typeof Updates.restartToUpdate;
let UpdateNotice: typeof UpdateNoticeType;
// Imported with the component so both use the same fresh Svelte runtime.
let render: typeof TL.render;
let screen: typeof TL.screen;
let fireEvent: typeof TL.fireEvent;
let cleanup: typeof TL.cleanup;
let tick: () => Promise<void>;

const NOTES = "https://github.com/Muhammad-Nabeel-Sh/MishkahStats/releases/tag/v0.9.0-beta.4";

describe("UpdateNotice", () => {
  beforeEach(async () => {
    // resetModules keeps mocked modules, so the mock is registered afresh each
    // time. It drives the real stores and replaces only the Tauri actions.
    vi.resetModules();
    vi.doMock("../../updates", async (importActual) => {
      const actual = await importActual<typeof import("../../updates")>();
      return {
        ...actual,
        downloadUpdate: vi.fn(() => Promise.resolve()),
        restartToUpdate: vi.fn(() => Promise.resolve()),
      };
    });
    ({ render, screen, fireEvent, cleanup } = await import("@testing-library/svelte"));
    ({ tick } = await import("svelte"));
    ({ updateState, downloadUpdate, restartToUpdate } = await import("../../updates"));
    UpdateNotice = (await import("../UpdateNotice.svelte")).default;
  });

  // The automatic cleanup belongs to the first copy of the library, not these.
  afterEach(() => cleanup());

  it("offers Update and Later when an update is available", async () => {
    updateState.set({ phase: "available", version: "0.9.0-beta.4", notesUrl: NOTES, installKind: "nsis" });
    render(UpdateNotice);
    expect(screen.getByText("Mishkah Stats 0.9.0-beta.4 is available")).toBeTruthy();
    const update = screen.getByRole("button", { name: "Update" });
    expect(screen.getByRole("button", { name: "Later" })).toBeTruthy();
    await fireEvent.click(update);
    expect(downloadUpdate).toHaveBeenCalledOnce();
  });

  it("links an msi install to the download page instead of updating", () => {
    updateState.set({ phase: "available", version: "0.9.0-beta.4", notesUrl: NOTES, installKind: "msi" });
    render(UpdateNotice);
    const link = screen.getByRole("link", { name: "Download page" });
    expect(link.getAttribute("href")).toBe(NOTES);
    expect(screen.queryByRole("button", { name: "Update" })).toBeNull();
  });

  it("treats a dev build like msi", () => {
    updateState.set({ phase: "available", version: "0.9.0-beta.4", notesUrl: NOTES, installKind: "dev" });
    render(UpdateNotice);
    expect(screen.getByRole("link", { name: "Download page" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Update" })).toBeNull();
  });

  it("shows download progress in percent", () => {
    updateState.set({
      phase: "downloading", version: "0.9.0-beta.4", notesUrl: NOTES, installKind: "nsis",
      received: 25, total: 200,
    });
    render(UpdateNotice);
    const bar = screen.getByRole("progressbar");
    expect(bar.getAttribute("aria-valuenow")).toBe("13");
    expect(screen.queryByRole("button", { name: "Update" })).toBeNull();
  });

  it("offers Restart to update once downloaded", async () => {
    updateState.set({ phase: "ready", version: "0.9.0-beta.4", notesUrl: NOTES, installKind: "nsis" });
    render(UpdateNotice);
    await fireEvent.click(screen.getByRole("button", { name: "Restart to update" }));
    expect(restartToUpdate).toHaveBeenCalledOnce();
  });

  it("shows a failed download with a retry", () => {
    updateState.set({
      phase: "error", version: "0.9.0-beta.4", notesUrl: NOTES, installKind: "nsis",
      error: "The download was interrupted. Check your connection and try again.",
    });
    render(UpdateNotice);
    expect(screen.getByText(/download was interrupted/)).toBeTruthy();
    expect(screen.getByRole("button", { name: "Update again" })).toBeTruthy();
  });

  it("offers no retry after an install failure or an unverified update", () => {
    for (const error of [
      "The update couldn't be installed. Download it from the release page instead.",
      "The update could not be verified and was discarded.",
    ]) {
      updateState.set({ phase: "error", version: "0.9.0-beta.4", notesUrl: NOTES, installKind: "deb", error });
      const { unmount } = render(UpdateNotice);
      expect(screen.getByText(error)).toBeTruthy();
      expect(screen.queryByRole("button", { name: "Update again" })).toBeNull();
      expect(screen.getByRole("link", { name: "What's new" })).toBeTruthy();
      unmount();
    }
  });

  it("hides after Later (and the next test starts fresh)", async () => {
    updateState.set({ phase: "available", version: "0.9.0-beta.4", notesUrl: NOTES, installKind: "nsis" });
    render(UpdateNotice);
    await fireEvent.click(screen.getByRole("button", { name: "Later" }));
    await tick();
    expect(screen.queryByText(/is available/)).toBeNull();
  });

  it("shows again in a fresh session after an earlier Later", () => {
    updateState.set({ phase: "available", version: "0.9.0-beta.4", notesUrl: NOTES, installKind: "nsis" });
    render(UpdateNotice);
    expect(screen.getByText("Mishkah Stats 0.9.0-beta.4 is available")).toBeTruthy();
  });
});
