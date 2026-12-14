import { describe, expect, it } from "vitest";
import { figureBlock } from "./blocks";
import { calculatorBlocks, checklistBlock, designBlocks } from "./pageBlocks";

const summary = { type: "table", title: "Summary", columns: [{ name: "N" }], data: [[64]] };
const justification = {
  type: "text",
  content: "**Sample Size Justification**\nA sample of 64 gives 80% power.",
};

describe("calculatorBlocks", () => {
  it("makes a heading, the justification without its title, and the Summary table", () => {
    const out = calculatorBlocks(
      { blocks: [{ type: "table", title: "Other", columns: [], data: [] }, summary, justification] },
      "Two-sample t-test",
      { alpha: 0.05 },
      "power:ttest",
    );
    expect((out[1] as any).source).toMatchObject({ kind: "calculator", testId: "power:ttest", params: { alpha: 0.05 } });
    expect((out[2] as any).source.testId).toBe("power:ttest");
    expect(out.map((b) => b.kind)).toEqual(["heading", "text", "table"]);
    expect((out[1] as any).text).toBe("A sample of 64 gives 80% power.");
    const t = out[2] as any;
    expect(t.caption).toBe("Summary");
    expect(t.source).toMatchObject({ kind: "calculator", label: "Power & sample size: Two-sample t-test", params: { alpha: 0.05 } });
  });

  it("falls back to the first table and works without a justification", () => {
    const out = calculatorBlocks({ blocks: [{ type: "table", title: "Only", columns: [], data: [] }] }, "X", {});
    expect(out.map((b) => b.kind)).toEqual(["heading", "table"]);
  });

  it("returns nothing when there is no text and no table", () => {
    expect(calculatorBlocks({ blocks: [{ type: "figure" }] }, "X", {})).toEqual([]);
    expect(calculatorBlocks({}, "X", {})).toEqual([]);
  });
});

describe("designBlocks", () => {
  it("joins definition, when to use and assumptions", () => {
    const out = designBlocks({
      name: "RCT",
      sections: { definition: "<p>Randomised.</p>", when_to_use: "For causal questions.", assumptions: ["No contamination", "Adherence"] },
    });
    expect((out[0] as any).text).toBe("RCT");
    expect((out[1] as any).source).toEqual({ kind: "other", label: "Study design: RCT" });
    expect((out[1] as any).text).toBe(
      "Randomised.\n\nFor causal questions.\n\nAssumptions:\n- No contamination\n- Adherence",
    );
  });

  it("skips missing parts without leaving blank paragraphs", () => {
    const out = designBlocks({ name: "Cohort", sections: { definition: "Follow a group.", assumptions: ["Stable exposure"] } });
    expect((out[1] as any).text).toBe("Follow a group.\n\nAssumptions:\n- Stable exposure");
    expect(designBlocks({ name: "Bare" })).toEqual([]);
  });
});

describe("checklistBlock", () => {
  it("keeps row order and defaults to Not answered", () => {
    const biases = [
      { key: "a", label: "Selection", risk: "High" },
      { key: "b", label: "Recall", risk: "Low" },
    ];
    const t = checklistBlock("Case-control", biases, { b: "Fully Addressed" }, (x) => x.key);
    expect(t.caption).toBe("Bias checklist: Case-control");
    expect(t.columns.map((c) => c.name)).toEqual(["Bias", "Risk", "Response"]);
    expect(t.rows).toEqual([
      ["Selection", "High", "Not answered"],
      ["Recall", "Low", "Fully Addressed"],
    ]);
  });
});

describe("figureBlock", () => {
  it("builds a figure block with a stripped caption and the given source", () => {
    const b = figureBlock({ caption: "Figure 3. Scatter", png: "AAA", widthIn: 6, heightIn: 4, source: { kind: "figure", label: "Scatter" } });
    expect(b).toMatchObject({ kind: "figure", png: "AAA", widthIn: 6, heightIn: 4, source: { kind: "figure", label: "Scatter" } });
    expect(b.caption).toBe("Scatter");
  });
});
