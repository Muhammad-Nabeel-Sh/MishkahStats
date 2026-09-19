import { describe, it, expect, vi, beforeEach } from "vitest";
import { summaryCompute } from "../api";

// End-to-end-ish flow test for the summary run: the API client must POST the
// Analyze test id + summary params to the engine and surface the Result (which
// carries the steps the Output page renders).

beforeEach(() => {
  (globalThis as unknown as { window: unknown }).window = {
    __ENGINE__: { baseUrl: "http://engine.test" },
  };
});

describe("summaryCompute", () => {
  it("POSTs the test id + params and returns the parsed Result", async () => {
    const payload = {
      test_id: "one_sample_ttest",
      title: "One-sample t-test",
      dataset_id: null,
      blocks: [],
      syntax: "",
      citations: [],
      steps: [{ num: 1, title: "State the hypotheses" }],
    };
    const fetchMock = vi.fn(async () => ({ ok: true, json: async () => payload }));
    (globalThis as unknown as { fetch: unknown }).fetch = fetchMock;

    const res = await summaryCompute("one_sample_ttest", { xbar: 10, s: 2, n: 25, mu0: 9 });

    expect(fetchMock).toHaveBeenCalledOnce();
    const [url, opts] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe("http://engine.test/api/summary/compute");
    expect(opts.method).toBe("POST");
    expect(JSON.parse(String(opts.body))).toEqual({
      test_id: "one_sample_ttest",
      params: { xbar: 10, s: 2, n: 25, mu0: 9 },
    });
    expect(res.steps?.[0].title).toBe("State the hypotheses");
    expect(res.dataset_id).toBeNull();
  });

  it("surfaces an engine error payload", async () => {
    const fetchMock = vi.fn(async () => ({ ok: true, json: async () => ({ error: "bad input" }) }));
    (globalThis as unknown as { fetch: unknown }).fetch = fetchMock;
    const res = await summaryCompute("x", {});
    expect(res.error).toBe("bad input");
  });
});
