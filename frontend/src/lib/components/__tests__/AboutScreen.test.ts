// @vitest-environment jsdom
import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/svelte";
import { get } from "svelte/store";

vi.mock("../../api", () => ({
  getAbout: vi.fn(),
}));

vi.mock("../../openExternal", () => ({
  externalLink: vi.fn((e: MouseEvent) => e.preventDefault()),
}));

vi.mock("../../updates", async (importActual) => {
  const actual = await importActual<typeof import("../../updates")>();
  return {
    ...actual,
    checkForUpdates: vi.fn(async () => {
      actual.updateState.set({ phase: "none", installKind: "nsis" });
    }),
  };
});

import { getAbout } from "../../api";
import { externalLink } from "../../openExternal";
import { updateState, autoCheckEnabled, checkForUpdates } from "../../updates";
import SplashScreen from "../SplashScreen.svelte";

describe("SplashScreen in About mode", () => {
  beforeEach(() => {
    vi.mocked(checkForUpdates).mockClear();
    updateState.set({ phase: "idle" });
    autoCheckEnabled.set(true);
    vi.mocked(getAbout).mockResolvedValue({
      app_version: "0.9.0-beta.3",
      git_sha: "778afa1c0ffee1234",
      python_version: "3.12.8",
      r_version: "4.5.1",
      r_snapshot: "2026-11-01",
    });
  });

  it("shows the versions, licence, links and the privacy sentence", async () => {
    render(SplashScreen, { props: { mode: "about", onClose: () => {} } });
    expect(screen.getByRole("dialog", { name: "Mishkah Stats" })).toBeTruthy();
    await waitFor(() => expect(screen.getByText("0.9.0-beta.3")).toBeTruthy());
    expect(screen.getByText("778afa1c0ffe")).toBeTruthy();
    expect(screen.getByText("4.5.1 (packages from 2026-11-01)")).toBeTruthy();
    expect(screen.getByText("3.12.8")).toBeTruthy();
    expect(screen.getByRole("link", { name: "AGPL-3.0" }).getAttribute("href")).toBe(
      "https://www.gnu.org/licenses/agpl-3.0.html",
    );
    expect(screen.getByRole("link", { name: "Source code" }).getAttribute("href")).toBe(
      "https://github.com/Muhammad-Nabeel-Sh/MishkahStats",
    );
    expect(screen.getByRole("link", { name: /CITATION\.cff/ }).getAttribute("href")).toBe(
      "https://github.com/Muhammad-Nabeel-Sh/MishkahStats/blob/main/CITATION.cff",
    );
    expect(
      screen.getByText(
        "Mishkah Stats only goes online to check for and download updates. Your data never leaves this computer.",
      ),
    ).toBeTruthy();
    expect(screen.getByText("Developed by Muhammad Nabeel Shaesha")).toBeTruthy();
    expect(screen.queryByText(/Starting/)).toBeNull();
  });

  it("opens links outside the app", async () => {
    render(SplashScreen, { props: { mode: "about", onClose: () => {} } });
    await fireEvent.click(screen.getByRole("link", { name: "Source code" }));
    expect(externalLink).toHaveBeenCalledOnce();
  });

  it("shows unknown when the engine can't say", async () => {
    vi.mocked(getAbout).mockRejectedValue(new Error("offline"));
    render(SplashScreen, { props: { mode: "about", onClose: () => {} } });
    await waitFor(() => expect(screen.getAllByText("unknown").length).toBe(3));
    expect(screen.queryByText("Revision")).toBeNull();
  });

  it("checks for updates and reports the result", async () => {
    render(SplashScreen, { props: { mode: "about", onClose: () => {} } });
    expect(screen.queryByText("You have the latest version.")).toBeNull();
    await fireEvent.click(screen.getByRole("button", { name: "Check for updates" }));
    expect(checkForUpdates).toHaveBeenCalledWith({ userInitiated: true });
    await waitFor(() => expect(screen.getByText("You have the latest version.")).toBeTruthy());
  });

  it("binds the start-up check switch to autoCheckEnabled", async () => {
    render(SplashScreen, { props: { mode: "about", onClose: () => {} } });
    const sw = screen.getByRole("switch", { name: "Check for updates when the app starts" });
    expect((sw as HTMLInputElement).checked).toBe(true);
    await fireEvent.click(sw);
    expect(get(autoCheckEnabled)).toBe(false);
  });

  it("offers the pending update inline, without Later", () => {
    updateState.set({ phase: "available", version: "0.9.0-beta.4", notesUrl: "https://example.invalid/n", installKind: "nsis" });
    render(SplashScreen, { props: { mode: "about", onClose: () => {} } });
    expect(screen.getByText("Mishkah Stats 0.9.0-beta.4 is available")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Update" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Later" })).toBeNull();
  });

  it("closes with Esc and the backdrop, not a click inside", async () => {
    const onClose = vi.fn();
    render(SplashScreen, { props: { mode: "about", onClose } });
    // No close button: Esc and a click outside are the ways out.
    expect(screen.queryByRole("button", { name: "Close About" })).toBeNull();
    await fireEvent.keyDown(window, { key: "Escape" });
    await fireEvent.pointerDown(screen.getByText("Version"));
    await fireEvent.click(screen.getByText("Version"));
    expect(onClose).toHaveBeenCalledTimes(1);
    // A press inside released over the backdrop (a text selection) stays open.
    await fireEvent.pointerDown(screen.getByText("Version"));
    await fireEvent.click(screen.getByRole("dialog"));
    expect(onClose).toHaveBeenCalledTimes(1);
    await fireEvent.pointerDown(screen.getByRole("dialog"));
    await fireEvent.click(screen.getByRole("dialog"));
    expect(onClose).toHaveBeenCalledTimes(2);
  });

  it("puts focus on the dialog and has no window-drag region", async () => {
    const { container } = render(SplashScreen, { props: { mode: "about", onClose: () => {} } });
    await waitFor(() => expect(document.activeElement).toBe(screen.getByRole("dialog")));
    expect(container.querySelectorAll("[data-tauri-drag-region]").length).toBe(0);
  });

  it("keeps the start-up screen as it was", () => {
    render(SplashScreen, { props: { status: "Starting local analysis engine…" } });
    expect(screen.getByText("Starting local analysis engine…")).toBeTruthy();
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(screen.queryByText("Check for updates")).toBeNull();
  });
});
