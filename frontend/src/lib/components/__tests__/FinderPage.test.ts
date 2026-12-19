// @vitest-environment jsdom
import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/svelte";

vi.mock("../../api", () => ({
  finderMatch: vi.fn(),
  getFinderCatalog: vi.fn(),
  getFinderDefinition: vi.fn(),
  getMeta: vi.fn(),
}));

import { finderMatch, getFinderCatalog } from "../../api";
import FinderPage from "../FinderPage.svelte";

const OPTIONS = [
  { label: "Paired", tests: ["t2"] },
  { label: "Independent", tests: ["t1"] },
];

function response(refinement: string | null, options = OPTIONS) {
  return {
    matches: refinement ? ["t1"] : ["t1", "t2"],
    results: [],
    all_matches: ["t1", "t2"],
    refinement,
    conditional: { question: "Are the groups paired?", options },
  };
}

function radio(label: string): HTMLInputElement {
  return screen.getByText(label).closest("label")!.querySelector("input")!;
}

describe("FinderPage refinement", () => {
  beforeEach(() => {
    vi.mocked(getFinderCatalog).mockResolvedValue({
      registry_categories: [], registry_titles: {}, field_labels: {}, checks: {},
      finder_status: {}, finder_catalog_only: {},
      objectives: [{
        objective: "Compare groups", fields: ["outcome"], fixed: {}, defaults: {},
        options: { outcome: ["Continuous", "Categorical"] }, refinements: [], hints: [],
      }],
    } as any);
    vi.mocked(finderMatch).mockReset();
    vi.mocked(finderMatch).mockImplementation(async (p: any) => response(p.refinement ?? null) as any);
  });

  it("keeps the chosen refinement when Find My Test is clicked again", async () => {
    render(FinderPage);
    await fireEvent.click(await screen.findByText("Find My Test"));
    await waitFor(() => expect(radio("Independent")).toBeTruthy());
    await fireEvent.click(radio("Independent"));
    await waitFor(() => expect(radio("Independent").checked).toBe(true));

    await fireEvent.click(screen.getByText("Find My Test"));
    await waitFor(() => expect(screen.getByText("Find My Test")).toBeTruthy());
    expect(radio("Independent").checked).toBe(true);
    expect(vi.mocked(finderMatch).mock.calls.at(-1)![0]).toMatchObject({ refinement: "Independent" });
  });

  it("falls back to all matches when the new results no longer offer the refinement", async () => {
    render(FinderPage);
    await fireEvent.click(await screen.findByText("Find My Test"));
    await waitFor(() => expect(radio("Independent")).toBeTruthy());
    await fireEvent.click(radio("Independent"));
    await waitFor(() => expect(radio("Independent").checked).toBe(true));

    vi.mocked(finderMatch).mockImplementation(
      async (p: any) => response(p.refinement ?? null, [{ label: "Paired", tests: ["t2"] }]) as any,
    );
    await fireEvent.click(screen.getByText("Find My Test"));
    await waitFor(() => expect(radio("All matches (2)").checked).toBe(true));
    expect(vi.mocked(finderMatch).mock.calls.at(-1)![0]).not.toHaveProperty("refinement");
  });
});
