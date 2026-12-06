// @vitest-environment jsdom
import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent } from "@testing-library/svelte";
import { tick } from "svelte";

// Drive the real stores; replace only the actions that would reach Tauri.
vi.mock("../../updates", async (importActual) => {
  const actual = await importActual<typeof import("../../updates")>();
  return {
    ...actual,
    downloadUpdate: vi.fn(() => Promise.resolve()),
    restartToUpdate: vi.fn(() => Promise.resolve()),
  };
});

import { updateState, downloadUpdate, restartToUpdate } from "../../updates";
import UpdateNotice from "../UpdateNotice.svelte";

const NOTES = "https://github.com/Muhammad-Nabeel-Sh/MishkahStats/releases/tag/v0.9.0-beta.4";

describe("UpdateNotice", () => {
  beforeEach(() => {
    vi.mocked(downloadUpdate).mockClear();
    vi.mocked(restartToUpdate).mockClear();
    updateState.set({ phase: "idle" });
  });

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

  it("hides after Later", async () => {
    updateState.set({ phase: "available", version: "0.9.0-beta.4", notesUrl: NOTES, installKind: "nsis" });
    render(UpdateNotice);
    await fireEvent.click(screen.getByRole("button", { name: "Later" }));
    await tick();
    expect(screen.queryByText(/is available/)).toBeNull();
  });
});
