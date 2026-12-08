// @vitest-environment jsdom
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import type * as TL from "@testing-library/svelte";
import type LaunchPromptType from "../LaunchPrompt.svelte";

let render: typeof TL.render;
let screen: typeof TL.screen;
let fireEvent: typeof TL.fireEvent;
let cleanup: typeof TL.cleanup;
let get: typeof import("svelte/store").get;
let launch: typeof import("../../launch");
let stores: typeof import("../../stores");
let Prompt: typeof LaunchPromptType;
let getDatasets: ReturnType<typeof vi.fn>;

const LIST = [
  { id: "a", label: "Alpha", source: "builtin", default: true },
  { id: "b", label: "Beta", source: "builtin" },
  { id: "mine", label: "Mine", source: "imported" },
];

async function load(list: unknown, active: string | null = null) {
  vi.resetModules();
  getDatasets = vi.fn(() => (list instanceof Error ? Promise.reject(list) : Promise.resolve(list)));
  vi.doMock("../../api", async (importActual) => {
    const actual = await importActual<typeof import("../../api")>();
    return { ...actual, getDatasets };
  });
  ({ render, screen, fireEvent, cleanup } = await import("@testing-library/svelte"));
  ({ get } = await import("svelte/store"));
  launch = await import("../../launch");
  stores = await import("../../stores");
  stores.activeDatasetId.set(active);
  launch.launchStage.set("prompt");
  Prompt = (await import("../LaunchPrompt.svelte")).default;
  render(Prompt);
}

describe("LaunchPrompt", () => {
  afterEach(() => cleanup());

  it("shows the title and the built-in count", async () => {
    await load(LIST);
    expect(screen.getByText("How would you like to start?")).toBeTruthy();
    expect(await screen.findByText("2 ready-made datasets for learning and trying out tests")).toBeTruthy();
  });

  it("names the active dataset in the footer", async () => {
    await load(LIST, "mine");
    expect(await screen.findByText("Last time: Mine")).toBeTruthy();
    expect(screen.getByText("Press Esc to keep it")).toBeTruthy();
  });

  it("names the default dataset for an unknown id", async () => {
    await load(LIST, "gone");
    expect(await screen.findByText("Last time: Alpha")).toBeTruthy();
  });

  it("omits the footer when there are no datasets", async () => {
    await load([]);
    await screen.findByText("How would you like to start?");
    await new Promise((r) => setTimeout(r, 0));
    expect(screen.queryByText(/Last time/)).toBeNull();
  });

  it("stays usable when the list fails to load", async () => {
    await load(new Error("down"));
    await new Promise((r) => setTimeout(r, 0));
    expect(screen.getByText("Ready-made datasets for learning and trying out tests")).toBeTruthy();
    expect(screen.queryByText(/Last time/)).toBeNull();
  });

  it("Escape closes and keeps the active dataset", async () => {
    await load(LIST, "mine");
    await fireEvent.keyDown(window, { key: "Escape" });
    expect(get(launch.launchStage)).toBe("closed");
    expect(get(stores.activeDatasetId)).toBe("mine");
  });

  it("the close button closes", async () => {
    await load(LIST);
    await fireEvent.click(screen.getByRole("button", { name: "Close" }));
    expect(get(launch.launchStage)).toBe("closed");
  });

  it("built-in card opens the picker", async () => {
    await load(LIST);
    await fireEvent.click(screen.getByRole("button", { name: /Use a built-in dataset/ }));
    expect(get(stores.datasetPickerOpen)).toBe(true);
    expect(get(launch.launchStage)).toBe("picker");
  });

  it("enter by hand goes to define", async () => {
    await load(LIST);
    await fireEvent.click(screen.getByRole("button", { name: /Enter data by hand/ }));
    expect(get(launch.launchStage)).toBe("define");
  });

  it("a chosen file starts the import", async () => {
    await load(LIST);
    const input = document.querySelector('input[type="file"]') as HTMLInputElement;
    const file = new File(["a,b\n1,2"], "x.csv");
    await fireEvent.change(input, { target: { files: [file] } });
    expect(get(launch.launchStage)).toBe("import");
    expect(get(launch.pendingImportFile)).toBe(file);
  });
});
