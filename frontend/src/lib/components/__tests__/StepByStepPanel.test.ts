import { describe, it, expect } from "vitest";
import { render } from "svelte/server";
import StepByStepPanel from "../StepByStepPanel.svelte";

// Component-level wiring: the panel must mount, resolve the test id against the
// registry, and render the correct branch — without any DOM/test framework.
describe("StepByStepPanel (server render)", () => {
  it("renders the collapsed toggle for an engine-stepped test", () => {
    const { body } = render(StepByStepPanel, {
      props: {
        datasetId: "ds1",
        testId: "independent_ttest",
        params: { dv: "x", group: "g" },
        steps: [{ num: 1, title: "State the hypotheses", formula: "H_0: \\mu_1 = \\mu_2" }],
      },
    });
    expect(body).toContain("Step-by-step explanation");
    expect(body).toContain("sbs-toggle");
  });

  it("shows the unavailable note for an unsupported test", () => {
    const { body } = render(StepByStepPanel, {
      props: { datasetId: "ds1", testId: "factor_analysis", params: {} },
    });
    expect(body).toContain("not yet available");
  });

  it("renders nothing for an unsupported test when hideWhenUnavailable is set", () => {
    const { body } = render(StepByStepPanel, {
      props: { datasetId: "ds1", testId: "factor_analysis", params: {}, hideWhenUnavailable: true },
    });
    expect(body).not.toContain("not yet available");
    expect(body).not.toContain("Step-by-step explanation");
  });

  it("renders for a diagnostics-backed test too", () => {
    const { body } = render(StepByStepPanel, {
      props: { datasetId: "ds1", testId: "shapiro_wilk", params: { dv: "x" } },
    });
    expect(body).toContain("Step-by-step explanation");
  });

  it("uses engine-provided steps even without a local solver", () => {
    const { body } = render(StepByStepPanel, {
      props: {
        datasetId: "(engine)",
        testId: "some_engine_only_test",
        params: {},
        steps: [{ num: 1, title: "State the hypotheses", formula: "H_0: \\mu = 0" }],
      },
    });
    expect(body).toContain("Step-by-step explanation");
    expect(body).not.toContain("not yet available");
  });
});
