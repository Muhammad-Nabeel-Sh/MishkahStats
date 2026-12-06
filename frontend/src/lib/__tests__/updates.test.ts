import { beforeEach, describe, expect, it, vi } from "vitest";
import { get } from "svelte/store";

const calls: string[] = [];
const checkMock = vi.fn();
const relaunchMock = vi.fn(async () => {
  calls.push("relaunch");
});
let kind = "nsis";
const invokeMock = vi.fn(async (cmd: string) => {
  calls.push(`invoke:${cmd}`);
  if (cmd === "install_kind") return kind;
  return undefined;
});

vi.mock("@tauri-apps/plugin-updater", () => ({ check: (...a: unknown[]) => checkMock(...a) }));
vi.mock("@tauri-apps/plugin-process", () => ({ relaunch: () => relaunchMock() }));
vi.mock("@tauri-apps/api/core", () => ({ invoke: (cmd: string) => invokeMock(cmd) }));

type Ev = { event: string; data?: { contentLength?: number; chunkLength?: number } };
function fakeUpdate(over: Record<string, unknown> = {}) {
  return {
    version: "0.9.0-beta.4",
    download: vi.fn(async (cb: (e: Ev) => void) => {
      cb({ event: "Started", data: { contentLength: 100 } });
      cb({ event: "Progress", data: { chunkLength: 40 } });
      cb({ event: "Finished" });
    }),
    install: vi.fn(async () => {
      calls.push("install");
    }),
    ...over,
  };
}

async function load() {
  vi.resetModules();
  return await import("../updates");
}

beforeEach(() => {
  calls.length = 0;
  kind = "nsis";
  checkMock.mockReset();
  relaunchMock.mockClear();
  invokeMock.mockClear();
  (globalThis as unknown as { window: unknown }).window = { __TAURI_INTERNALS__: {} };
  (globalThis as unknown as { localStorage: unknown }).localStorage = (() => {
    const m = new Map<string, string>();
    return {
      getItem: (k: string) => m.get(k) ?? null,
      setItem: (k: string, v: string) => void m.set(k, v),
      removeItem: (k: string) => void m.delete(k),
    };
  })();
});

describe("updates", () => {
  it("auto check off -> check() never called", async () => {
    const u = await load();
    u.autoCheckEnabled.set(false);
    const stop = u.startAutoCheck(0);
    await new Promise((r) => setTimeout(r, 10));
    stop();
    expect(checkMock).not.toHaveBeenCalled();
  });

  it("start-up failure is silent", async () => {
    checkMock.mockRejectedValue(new Error("offline"));
    const u = await load();
    await u.checkForUpdates({ userInitiated: false });
    const s = get(u.updateState);
    expect(s.phase).toBe("idle");
    expect(s.error).toBeUndefined();
  });

  it("user-initiated failure is shown", async () => {
    checkMock.mockRejectedValue(new Error("offline"));
    const u = await load();
    await u.checkForUpdates({ userInitiated: true });
    const s = get(u.updateState);
    expect(s.phase).toBe("error");
    expect(s.error).toContain("Couldn't check for updates");
  });

  it("no update -> none", async () => {
    checkMock.mockResolvedValue(null);
    const u = await load();
    await u.checkForUpdates({ userInitiated: true });
    expect(get(u.updateState).phase).toBe("none");
  });

  it("available", async () => {
    checkMock.mockResolvedValue(fakeUpdate());
    const u = await load();
    await u.checkForUpdates({ userInitiated: true });
    const s = get(u.updateState);
    expect(s.phase).toBe("available");
    expect(s.version).toBe("0.9.0-beta.4");
    expect(s.notesUrl).toBe(
      "https://github.com/Muhammad-Nabeel-Sh/MishkahStats/releases/tag/v0.9.0-beta.4",
    );
    expect(s.installKind).toBe("nsis");
  });

  for (const k of ["msi", "dev"]) {
    it(`${k} installs never download`, async () => {
      kind = k;
      const update = fakeUpdate();
      checkMock.mockResolvedValue(update);
      const u = await load();
      await u.checkForUpdates({ userInitiated: true });
      await expect(u.downloadUpdate()).rejects.toThrow();
      expect(update.download).not.toHaveBeenCalled();
    });
  }

  it("download cut off -> error, retry possible, engine untouched", async () => {
    const update = fakeUpdate({
      download: vi.fn(async (cb: (e: Ev) => void) => {
        cb({ event: "Started", data: { contentLength: 100 } });
        cb({ event: "Progress", data: { chunkLength: 40 } });
        throw new Error("connection reset");
      }),
    });
    checkMock.mockResolvedValue(update);
    const u = await load();
    await u.checkForUpdates({ userInitiated: true });
    await u.downloadUpdate();
    const s = get(u.updateState);
    expect(s.phase).toBe("error");
    expect(s.received).toBe(40);
    expect(s.total).toBe(100);
    expect(calls).not.toContain("invoke:stop_engine");
    update.download.mockImplementation(async () => {});
    await u.downloadUpdate();
    expect(get(u.updateState).phase).toBe("ready");
    expect(update.download).toHaveBeenCalledTimes(2);
  });

  it("restart stops the engine first", async () => {
    checkMock.mockResolvedValue(fakeUpdate());
    const u = await load();
    await u.checkForUpdates({ userInitiated: true });
    await u.downloadUpdate();
    expect(get(u.updateState).phase).toBe("ready");
    calls.length = 0;
    await u.restartToUpdate();
    expect(calls).toEqual(["invoke:stop_engine", "install", "relaunch"]);
  });

  it("install failure after stop_engine asks for a manual restart", async () => {
    const update = fakeUpdate({
      install: vi.fn(async () => {
        throw new Error("locked");
      }),
    });
    checkMock.mockResolvedValue(update);
    const u = await load();
    await u.checkForUpdates({ userInitiated: true });
    await u.downloadUpdate();
    await u.restartToUpdate();
    const s = get(u.updateState);
    expect(s.phase).toBe("error");
    expect(s.error).toContain("Restart Mishkah Stats to try again");
    expect(relaunchMock).not.toHaveBeenCalled();
  });

  it("Later hides the notice", async () => {
    checkMock.mockResolvedValue(fakeUpdate());
    const u = await load();
    await u.checkForUpdates({ userInitiated: false });
    expect(get(u.noticeVisible)).toBe(true);
    u.dismissNotice();
    expect(get(u.noticeVisible)).toBe(false);
    expect(get(u.updateState).phase).toBe("available");
  });
});
