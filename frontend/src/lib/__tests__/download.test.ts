// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const invoke = vi.fn();
vi.mock("@tauri-apps/api/core", () => ({ invoke: (...a: unknown[]) => invoke(...a) }));

import { dataUrlToBlob, downloadBase64, saveBlob, saveText } from "../download";

describe("dataUrlToBlob", () => {
  it("decodes base64 data URLs", async () => {
    const blob = dataUrlToBlob("data:image/png;base64,AAEC/w==");
    expect(blob.type).toBe("image/png");
    expect([...new Uint8Array(await blob.arrayBuffer())]).toEqual([0, 1, 2, 255]);
  });

  it("decodes percent-encoded data URLs and drops the charset", async () => {
    const blob = dataUrlToBlob("data:text/csv;charset=utf-8," + encodeURIComponent("a,b\n1,ب"));
    expect(blob.type).toBe("text/csv");
    expect(await blob.text()).toBe("a,b\n1,ب");
  });
});

describe("saveBlob in the desktop app", () => {
  beforeEach(() => {
    (window as unknown as Record<string, unknown>).__TAURI_INTERNALS__ = {};
    invoke.mockReset();
  });
  afterEach(() => {
    delete (window as unknown as Record<string, unknown>).__TAURI_INTERNALS__;
  });

  it("sends the bytes and the encoded file name to save_export", async () => {
    invoke.mockResolvedValue("C:\\Users\\me\\بيانات.csv");
    const saved = await saveText("بيانات.csv", "x,y", "text/csv");
    expect(saved).toBe(true);
    const [cmd, body, opts] = invoke.mock.calls[0];
    expect(cmd).toBe("save_export");
    expect(new TextDecoder().decode(body as Uint8Array)).toBe("x,y");
    expect(opts).toEqual({ headers: { "x-file-name": encodeURIComponent("بيانات.csv") } });
  });

  it("returns false when the user cancels", async () => {
    invoke.mockResolvedValue(null);
    expect(await downloadBase64("r.pdf", "application/pdf", "AAE=")).toBe(false);
  });

  it("passes a write failure on to the caller", async () => {
    invoke.mockRejectedValue("Could not save C:\\x.csv: access denied");
    await expect(saveBlob(new Blob(["1"]), "x.csv")).rejects.toMatch("access denied");
  });
});

describe("saveBlob in a browser", () => {
  it("downloads through a link with the suggested name", async () => {
    invoke.mockReset();
    const clicked: string[] = [];
    const spy = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (this: HTMLAnchorElement) {
      clicked.push(this.download);
    });
    URL.createObjectURL = vi.fn(() => "blob:x");
    URL.revokeObjectURL = vi.fn();
    expect(await saveBlob(new Blob(["1"]), "")).toBe(true);
    expect(clicked).toEqual(["export"]);
    expect(invoke).not.toHaveBeenCalled();
    spy.mockRestore();
  });
});

describe("saveBlob in a browser with a save picker", () => {
  const win = window as unknown as Record<string, unknown>;
  afterEach(() => {
    delete win.showSaveFilePicker;
  });

  it("writes to the file the user picks", async () => {
    const written: Blob[] = [];
    const picker = vi.fn(async () => ({
      createWritable: async () => ({ write: async (b: Blob) => void written.push(b), close: async () => {} }),
    }));
    win.showSaveFilePicker = picker;
    expect(await saveText("t.csv", "a,b", "text/csv")).toBe(true);
    expect(picker).toHaveBeenCalledWith({
      suggestedName: "t.csv",
      types: [{ description: "CSV file", accept: { "text/csv": [".csv"] } }],
    });
    expect(await written[0].text()).toBe("a,b");
  });

  it("returns false when the picker is cancelled", async () => {
    win.showSaveFilePicker = vi.fn(async () => {
      throw Object.assign(new Error("aborted"), { name: "AbortError" });
    });
    expect(await saveText("t.csv", "x")).toBe(false);
  });

  it("falls back to a download when the browser refuses the picker", async () => {
    win.showSaveFilePicker = vi.fn(async () => {
      throw Object.assign(new Error("needs a click"), { name: "SecurityError" });
    });
    const clicked: string[] = [];
    const spy = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (this: HTMLAnchorElement) {
      clicked.push(this.download);
    });
    URL.createObjectURL = vi.fn(() => "blob:x");
    URL.revokeObjectURL = vi.fn();
    expect(await saveText("late.csv", "x")).toBe(true);
    expect(clicked).toEqual(["late.csv"]);
    spy.mockRestore();
  });
});
