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

  it("no update list published yet -> none, not a connection error", async () => {
    // tauri-plugin-updater's Error::ReleaseNotFound, from a 404 on latest.json.
    checkMock.mockRejectedValue("Could not fetch a valid release JSON from the remote");
    const u = await load();
    await u.checkForUpdates({ userInitiated: true });
    const s = get(u.updateState);
    expect(s.phase).toBe("none");
    expect(s.error).toBeUndefined();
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

  it("deb install failure: engine untouched, points to the release page", async () => {
    kind = "deb";
    const { u, update } = await ready(
      fakeUpdate({ install: vi.fn(async () => { throw new Error("dpkg"); }) }),
    );
    await u.downloadUpdate();
    await u.restartToUpdate();
    expect(calls).not.toContain("invoke:stop_engine");
    const s = get(u.updateState);
    expect(s.phase).toBe("error");
    expect(s.error).toContain("release page");
    expect(s.error).not.toMatch(/restart/i);
    expect(update.install).toHaveBeenCalledTimes(1);
  });

  it("deb restart skips stop_engine on success", async () => {
    kind = "deb";
    const { u } = await ready();
    await u.downloadUpdate();
    calls.length = 0;
    await u.restartToUpdate();
    expect(calls).toEqual(["install", "relaunch"]);
  });

  it("signature failure is reported as unverified, not as a network error", async () => {
    const { u } = await ready(
      fakeUpdate({ download: vi.fn(async () => { throw new Error("Invalid signature for update"); }) }),
    );
    await u.downloadUpdate();
    const s = get(u.updateState);
    expect(s.phase).toBe("error");
    expect(s.error).toContain("could not be verified");
    expect(s.error).not.toMatch(/connection/i);
  });

  it("updatePending covers pending phases and version-bearing errors only", async () => {
    const u = await load();
    for (const phase of ["available", "downloading", "ready"] as const) {
      u.updateState.set({ phase, version: "1" });
      expect(get(u.updatePending)).toBe(true);
    }
    u.updateState.set({ phase: "error", version: "1" });
    expect(get(u.updatePending)).toBe(true);
    u.updateState.set({ phase: "error" });
    expect(get(u.updatePending)).toBe(false);
    u.updateState.set({ phase: "none" });
    expect(get(u.updatePending)).toBe(false);
  });

  it("check passes a timeout and recovers when it times out", async () => {
    vi.useFakeTimers();
    try {
      let rejectCheck!: (e: Error) => void;
      checkMock.mockImplementationOnce(
        () => new Promise((_, rej) => { rejectCheck = rej; }),
      );
      const u = await load();
      const p = u.checkForUpdates({ userInitiated: true });
      await vi.advanceTimersByTimeAsync(0);
      expect(checkMock).toHaveBeenCalledWith({ timeout: 30000 });
      expect(get(u.updateState).phase).toBe("checking");
      await vi.advanceTimersByTimeAsync(30000);
      rejectCheck(new Error("request timed out"));
      await p;
      expect(get(u.updateState).phase).toBe("error");
      checkMock.mockResolvedValueOnce(null);
      await u.checkForUpdates({ userInitiated: true });
      expect(get(u.updateState).phase).toBe("none");
    } finally {
      vi.useRealTimers();
    }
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

  async function ready(update = fakeUpdate()) {
    checkMock.mockResolvedValue(update);
    const u = await load();
    await u.checkForUpdates({ userInitiated: true });
    return { u, update };
  }

  it("restart before download does nothing", async () => {
    const { u, update } = await ready();
    await u.restartToUpdate();
    expect(calls).not.toContain("invoke:stop_engine");
    expect(update.install).not.toHaveBeenCalled();
  });

  it("restart after a failed download does nothing", async () => {
    const { u, update } = await ready(
      fakeUpdate({ download: vi.fn(async () => { throw new Error("x"); }) }),
    );
    await u.downloadUpdate();
    await u.restartToUpdate();
    expect(calls).not.toContain("invoke:stop_engine");
    expect(update.install).not.toHaveBeenCalled();
  });

  it("concurrent restarts install once", async () => {
    const { u, update } = await ready();
    await u.downloadUpdate();
    await Promise.all([u.restartToUpdate(), u.restartToUpdate()]);
    expect(calls.filter((c) => c === "invoke:stop_engine")).toHaveLength(1);
    expect(update.install).toHaveBeenCalledTimes(1);
    expect(relaunchMock).toHaveBeenCalledTimes(1);
  });

  it("check during a download is ignored and the download still finishes", async () => {
    let release!: () => void;
    const { u, update } = await ready(
      fakeUpdate({ download: vi.fn(() => new Promise<void>((r) => (release = r))) }),
    );
    const d = u.downloadUpdate();
    await new Promise((r) => setTimeout(r, 0));
    checkMock.mockClear();
    await u.checkForUpdates({ userInitiated: true });
    expect(checkMock).not.toHaveBeenCalled();
    release();
    await d;
    expect(get(u.updateState).phase).toBe("ready");
    expect(update.download).toHaveBeenCalledTimes(1);
  });

  it("concurrent downloads run once", async () => {
    const { u, update } = await ready();
    await Promise.all([u.downloadUpdate(), u.downloadUpdate()]);
    await u.downloadUpdate();
    expect(update.download).toHaveBeenCalledTimes(1);
  });

  it("concurrent checks run once", async () => {
    const { u } = await ready();
    checkMock.mockClear();
    await Promise.all([
      u.checkForUpdates({ userInitiated: true }),
      u.checkForUpdates({ userInitiated: true }),
    ]);
    expect(checkMock).toHaveBeenCalledTimes(1);
  });

  it("stop_engine failure shows an error and skips install", async () => {
    const { u, update } = await ready();
    await u.downloadUpdate();
    invokeMock.mockImplementationOnce(async () => { throw new Error("no"); });
    await u.restartToUpdate();
    expect(update.install).not.toHaveBeenCalled();
    expect(get(u.updateState).phase).toBe("error");
    expect(get(u.updateState).error).toContain("Restart Mishkah Stats");
  });

  it("relaunch failure asks for a manual restart", async () => {
    const { u } = await ready();
    await u.downloadUpdate();
    relaunchMock.mockRejectedValueOnce(new Error("no"));
    await u.restartToUpdate();
    expect(get(u.updateState).phase).toBe("error");
    expect(get(u.updateState).error).toContain("restart Mishkah Stats manually");
  });

  it("notice shows download errors but not check errors", async () => {
    const { u } = await ready(
      fakeUpdate({ download: vi.fn(async () => { throw new Error("x"); }) }),
    );
    await u.downloadUpdate();
    expect(get(u.updateState).phase).toBe("error");
    expect(get(u.noticeVisible)).toBe(true);
    u.dismissNotice();
    expect(get(u.noticeVisible)).toBe(false);

    checkMock.mockRejectedValue(new Error("offline"));
    const v = await load();
    await v.checkForUpdates({ userInitiated: true });
    expect(get(v.updateState).phase).toBe("error");
    expect(get(v.noticeVisible)).toBe(false);
  });

  it("a failed re-check keeps an available update", async () => {
    const { u } = await ready();
    checkMock.mockRejectedValue(new Error("offline"));
    await u.checkForUpdates({ userInitiated: true });
    expect(get(u.updateState).phase).toBe("available");
    expect(get(u.updateState).version).toBe("0.9.0-beta.4");
  });

  it("auto check on -> check() called once; cancel prevents it", async () => {
    checkMock.mockResolvedValue(null);
    const u = await load();
    u.autoCheckEnabled.set(true);
    const stop = u.startAutoCheck(0);
    await new Promise((r) => setTimeout(r, 10));
    stop();
    expect(checkMock).toHaveBeenCalledTimes(1);

    checkMock.mockClear();
    const cancel = u.startAutoCheck(5);
    cancel();
    await new Promise((r) => setTimeout(r, 20));
    expect(checkMock).not.toHaveBeenCalled();
  });
});

describe("isVerificationError", () => {
  it("knows every signature failure the updater reports", async () => {
    const { isVerificationError } = await import("../updates");
    for (const m of [
      "The signature verification failed",
      "Invalid encoding in minisign data",
      "Unexpected signature algorithm",
      "The signature abc could not be decoded, please check if it is a valid base64 string.",
      "The update was signed for version 1.0.0 but the update endpoint announced version 1.0.1.",
      "The update signature does not specify the version it was signed for, which `requireSignedVersion` requires.",
      "Invalid symbol 45, offset 3.",
      "Invalid last symbol 66, offset 10.",
      "Invalid input length: 7",
      "Invalid padding",
      "Overflow",
      "Invalid input",
    ])
      expect(isVerificationError(m), m).toBe(true);
  });

  it("leaves network and disk errors alone", async () => {
    const { isVerificationError } = await import("../updates");
    for (const m of [
      "error sending request for url (https://github.com/...)",
      "operation timed out",
      "Could not fetch a valid release JSON from the remote",
      "I/O error: The system cannot find the path specified. (os error 3)",
      "failed to create temporary directory",
    ])
      expect(isVerificationError(m), m).toBe(false);
  });
});
