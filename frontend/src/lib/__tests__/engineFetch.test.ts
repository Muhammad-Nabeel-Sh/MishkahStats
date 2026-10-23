import { describe, it, expect, vi } from "vitest";
import { engineFetch } from "../api";

// Every engine request must carry the per-launch bearer token injected by the
// Tauri shell (engine/security.py rejects requests without it).

function setup(token?: string) {
  (globalThis as unknown as { window: unknown }).window = {
    __ENGINE__: { baseUrl: "http://engine.test", token },
  };
  const fetchMock = vi.fn(async () => ({ ok: true }));
  (globalThis as unknown as { fetch: unknown }).fetch = fetchMock;
  return fetchMock;
}

describe("engineFetch", () => {
  it("adds the bearer token and keeps caller headers", async () => {
    const fetchMock = setup("abc123");
    await engineFetch("http://engine.test/api/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
    });
    const [, opts] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
    const headers = new Headers(opts.headers);
    expect(headers.get("Authorization")).toBe("Bearer abc123");
    expect(headers.get("Content-Type")).toBe("application/json");
    expect(opts.method).toBe("POST");
  });

  it("sends no Authorization header without a token (browser dev)", async () => {
    const fetchMock = setup(undefined);
    await engineFetch("http://engine.test/health");
    const [, opts] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
    expect(new Headers(opts.headers).has("Authorization")).toBe(false);
  });
});
