import { describe, it, expect } from "vitest";
import { render } from "svelte/server";
import StepByStepPanel from "../StepByStepPanel.svelte";

// Engine steps are the only source now: the panel shows a collapsed toggle when
// the run carries steps, and an "unavailable" note otherwise.
describe("StepByStepPanel (server render)", () => {
  it("renders the collapsed toggle when the run carries steps", () => {
    const { body } = render(StepByStepPanel, {
      props: {
        steps: [
          { num: 1, title: "State the hypotheses", formula: "H_0: \\mu = 0" },
          { num: 2, title: "Decision" },
        ],
      },
    });
    expect(body).toContain("Step-by-step explanation");
    expect(body).toContain("sbs-toggle");
  });

  it("shows the unavailable note when there are no steps", () => {
    const { body } = render(StepByStepPanel, { props: { steps: [] } });
    expect(body).toContain("not yet available");
    expect(body).not.toContain("sbs-toggle");
  });

  it("shows the unavailable note when steps are absent", () => {
    const { body } = render(StepByStepPanel, { props: {} });
    expect(body).toContain("not yet available");
  });
});
