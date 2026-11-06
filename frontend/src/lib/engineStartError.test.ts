import { afterEach, describe, expect, it, vi } from "vitest";
import { checkEngineHealth, engineFetch, engineStartError } from "./api";

afterEach(() => vi.unstubAllGlobals());

describe("when the desktop shell's engine did not start", () => {
  const reason = "Another Statistics Desktop engine has your datasets open.";

  it("fails requests with the reason and never reaches the browser-dev port", async () => {
    const fetchSpy = vi.fn();
    vi.stubGlobal("fetch", fetchSpy);
    vi.stubGlobal("window", { __ENGINE_ERROR__: reason });
    expect(engineStartError()).toBe(reason);
    await expect(engineFetch("http://127.0.0.1:8765/health")).rejects.toThrow(reason);
    expect(await checkEngineHealth()).toBe(false);
    expect(fetchSpy).not.toHaveBeenCalled();
  });

  it("does not affect a normal start", async () => {
    const fetchSpy = vi.fn().mockResolvedValue({ ok: true });
    vi.stubGlobal("fetch", fetchSpy);
    vi.stubGlobal("window", { __ENGINE__: { baseUrl: "http://127.0.0.1:5000", token: "t" } });
    expect(engineStartError()).toBeNull();
    expect(await checkEngineHealth()).toBe(true);
    const [url, init] = fetchSpy.mock.calls[0];
    expect(url).toBe("http://127.0.0.1:5000/health");
    expect(new Headers(init.headers).get("Authorization")).toBe("Bearer t");
  });
});
