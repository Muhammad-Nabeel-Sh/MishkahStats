// @vitest-environment jsdom
import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/svelte";

vi.mock("../../api", () => ({
  finderMatch: vi.fn(),
  getFinderCatalog: vi.fn(),
  getFinderDefinition: vi.fn(),
  getMeta: vi.fn(),
  getSummary: vi.fn(),
}));

import { finderMatch, getFinderCatalog, getMeta, getSummary } from "../../api";
import { activeDatasetId } from "../../stores";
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
        objective: "Compare groups", fields: ["dependent_var", "independent_var", "groups"],
        fixed: {}, defaults: {},
        options: {
          dependent_var: ["Binary/Dichotomous", "Continuous"],
          independent_var: ["None", "Binary/Dichotomous", "Categorical", "Continuous"],
          groups: ["1", "2", "More than 2"],
        },
        refinements: [], hints: [],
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

describe("FinderPage infer types", () => {
  it("asks which variables to use and fills the answers from their types", async () => {
    vi.mocked(getFinderCatalog).mockResolvedValue({
      registry_categories: [], registry_titles: {}, field_labels: {}, checks: {},
      finder_status: {}, finder_catalog_only: {},
      objectives: [{
        objective: "Compare groups", fields: ["dependent_var", "independent_var", "groups"],
        fixed: {}, defaults: {},
        options: {
          dependent_var: ["Binary/Dichotomous", "Continuous"],
          independent_var: ["None", "Binary/Dichotomous", "Categorical", "Continuous"],
          groups: ["1", "2", "More than 2"],
        },
        refinements: [], hints: [],
      }],
    } as any);
    vi.mocked(getMeta).mockResolvedValue({
      id: "d", label: "d", n: 10,
      variables: [
        { name: "id", type: "BIGINT", kind: "id" },
        { name: "score", type: "DOUBLE", measure: "scale" },
        { name: "site", type: "VARCHAR", measure: "nominal" },
        { name: "sex", type: "VARCHAR", kind: "binary" },
      ],
    } as any);
    vi.mocked(getSummary).mockResolvedValue({
      id: "d", n: 10, version: 1,
      variables: [{ name: "site", distinct: 3 }, { name: "score", distinct: 10 }],
    } as any);
    activeDatasetId.set("d");
    render(FinderPage);
    await fireEvent.click(await screen.findByText("Infer types from active dataset"));

    const y = (await screen.findByLabelText("Outcome (Y)")) as HTMLSelectElement;
    // Nothing is filled in before the user chooses; IDs are not offered.
    expect((document.getElementById("f-dependent_var") as HTMLSelectElement).value).toBe("Binary/Dichotomous");
    expect([...y.options].map((o) => o.value)).toEqual(["score", "site", "sex"]);
    await fireEvent.change(y, { target: { value: "score" } });
    await fireEvent.click(screen.getByLabelText("site (Categorical)"));
    await fireEvent.click(screen.getByLabelText("sex (Binary/Dichotomous)"));
    await fireEvent.click(screen.getByText("Use these variables"));

    await waitFor(() => expect(screen.queryByLabelText("Outcome (Y)")).toBeNull());
    expect((document.getElementById("f-dependent_var") as HTMLSelectElement).value).toBe("Continuous");
    // Two grouping predictors: a factorial design.
    expect((document.getElementById("f-independent_var") as HTMLSelectElement).value).toBe("Categorical");
    expect((document.getElementById("f-groups") as HTMLSelectElement).value).toBe("More than 2");
    expect(screen.getByText(/site, sex \(predictors\)/)).toBeTruthy();
  });
});
