// @vitest-environment jsdom
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import type * as TL from "@testing-library/svelte";
import type DefineVariablesModalType from "../DefineVariablesModal.svelte";

let render: typeof TL.render;
let screen: typeof TL.screen;
let fireEvent: typeof TL.fireEvent;
let cleanup: typeof TL.cleanup;
let tick: () => Promise<void>;
let get: typeof import("svelte/store").get;
let createDataset: ReturnType<typeof vi.fn>;
let launch: typeof import("../../launch");
let stores: typeof import("../../stores");
let Modal: typeof DefineVariablesModalType;

const TYPES = ["Nominal", "Ordinal", "Discrete", "Continuous", "Binary", "Date", "Text", "ID"];

describe("DefineVariablesModal", () => {
  beforeEach(async () => {
    vi.resetModules();
    createDataset = vi.fn(() => Promise.resolve({ id: "ds-new" }));
    vi.doMock("../../api", async (importActual) => {
      const actual = await importActual<typeof import("../../api")>();
      return { ...actual, createDataset };
    });
    ({ render, screen, fireEvent, cleanup } = await import("@testing-library/svelte"));
    ({ tick } = await import("svelte"));
    ({ get } = await import("svelte/store"));
    launch = await import("../../launch");
    stores = await import("../../stores");
    launch.launchStage.set("define");
    Modal = (await import("../DefineVariablesModal.svelte")).default;
  });

  afterEach(() => cleanup());

  it("renders the title and the eight types in order", () => {
    render(Modal);
    expect(screen.getByText("Define your variables")).toBeTruthy();
    const labels = TYPES.map((t) => screen.getByRole("button", { name: t }).textContent?.trim());
    expect(labels).toEqual(TYPES);
    const all = screen.getAllByRole("button").map((b) => b.textContent?.trim());
    const idx = TYPES.map((t) => all.indexOf(t));
    expect([...idx].sort((a, b) => a - b)).toEqual(idx);
  });

  it("Binary shows two chips and its hint", async () => {
    render(Modal);
    await fireEvent.click(screen.getByRole("button", { name: "Binary" }));
    const codes = screen.getAllByLabelText("Category code").map((i) => (i as HTMLInputElement).value);
    const labels = screen.getAllByLabelText("Category label").map((i) => (i as HTMLInputElement).value);
    expect(codes).toEqual(["0", "1"]);
    expect(labels).toEqual(["No", "Yes"]);
    expect(screen.getByText(/Binary: exactly two groups/)).toBeTruthy();
  });

  it("refuses to create without a dataset name", async () => {
    render(Modal);
    await fireEvent.click(screen.getByRole("button", { name: "Create and open spreadsheet" }));
    await tick();
    expect(screen.getByText("Give the dataset a name.")).toBeTruthy();
    expect(createDataset).not.toHaveBeenCalled();
  });

  it("creates the dataset and opens it", async () => {
    render(Modal);
    await fireEvent.input(screen.getByLabelText("Dataset name"), { target: { value: "My study" } });
    await fireEvent.input(screen.getByLabelText("Name"), { target: { value: "age" } });
    await fireEvent.click(screen.getByRole("button", { name: "Create and open spreadsheet" }));
    await tick();
    await tick();
    expect(createDataset).toHaveBeenCalledOnce();
    expect(createDataset).toHaveBeenCalledWith({
      name: "My study",
      variables: [{ name: "age", label: "", type: "continuous", categories: [] }],
    });
    expect(get(stores.activeDatasetId)).toBe("ds-new");
    expect(get(launch.launchStage)).toBe("closed");
  });

  it("shows an engine error and stays open", async () => {
    createDataset.mockRejectedValueOnce(new Error("boom"));
    render(Modal);
    await fireEvent.input(screen.getByLabelText("Dataset name"), { target: { value: "My study" } });
    await fireEvent.input(screen.getByLabelText("Name"), { target: { value: "age" } });
    await fireEvent.click(screen.getByRole("button", { name: "Create and open spreadsheet" }));
    await tick();
    await tick();
    expect(screen.getByText("boom")).toBeTruthy();
    expect(get(launch.launchStage)).toBe("define");
  });

  it("Back keeps the draft", async () => {
    render(Modal);
    await fireEvent.input(screen.getByLabelText("Dataset name"), { target: { value: "Kept" } });
    await fireEvent.click(screen.getByRole("button", { name: "Back" }));
    await tick();
    expect(get(launch.launchStage)).toBe("prompt");
    expect(get(launch.defineDraft).name).toBe("Kept");
  });

  it("Esc goes back when idle", async () => {
    render(Modal);
    await fireEvent.keyDown(window, { key: "Escape" });
    await tick();
    expect(get(launch.launchStage)).toBe("prompt");
  });

  it("ignores Esc while Create is in flight", async () => {
    createDataset.mockReturnValueOnce(new Promise(() => {}));
    render(Modal);
    await fireEvent.input(screen.getByLabelText("Dataset name"), { target: { value: "My study" } });
    await fireEvent.input(screen.getByLabelText("Name"), { target: { value: "age" } });
    await fireEvent.click(screen.getByRole("button", { name: "Create and open spreadsheet" }));
    await tick();
    await fireEvent.keyDown(window, { key: "Escape" });
    await tick();
    expect(get(launch.launchStage)).toBe("define");
  });

  it("disables Back while Create is in flight", async () => {
    createDataset.mockReturnValueOnce(new Promise(() => {}));
    render(Modal);
    const back = screen.getByRole("button", { name: "Back" }) as HTMLButtonElement;
    expect(back.disabled).toBe(false);
    await fireEvent.input(screen.getByLabelText("Dataset name"), { target: { value: "My study" } });
    await fireEvent.input(screen.getByLabelText("Name"), { target: { value: "age" } });
    await fireEvent.click(screen.getByRole("button", { name: "Create and open spreadsheet" }));
    await tick();
    expect(back.disabled).toBe(true);
    await fireEvent.click(back);
    await tick();
    expect(get(launch.launchStage)).toBe("define");
  });
});
