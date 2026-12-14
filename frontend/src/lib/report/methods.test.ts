import { expect, test } from "vitest";
import type { FinderDefinition } from "../types";
import type { TextBlock } from "./model";
import { methodsBlocks, methodsText, plainMarkdown } from "./methods";

const def = {
  name: "Mann-Whitney U Test",
  test_id: "mann_whitney",
  explanation: "Compares two independent groups using ranks. It is robust to outliers.",
  core_assumptions: "• Independent observations\n• **Ordinal** or continuous outcome",
} as FinderDefinition;

test("paragraph names the test and uses the first sentence", () => {
  expect(methodsText(def)).toMatch(
    /^Mann-Whitney U Test was used\. Compares two independent groups using ranks\.\n\nIts assumptions are:\n- Independent observations\n- \*\*Ordinal\*\* or continuous outcome$/,
  );
});
test("no assumptions → no assumptions line", () => {
  expect(methodsText({ ...def, core_assumptions: null })).not.toContain("assumptions");
});
test("empty explanation → just the name sentence, never 'undefined'", () => {
  expect(methodsText({ ...def, explanation: null, core_assumptions: null })).toBe("Mann-Whitney U Test was used.");
});
test("html tags are removed", () => {
  expect(plainMarkdown("<b>x</b><br/>y")).toBe("x\ny");
});
test("methodsBlocks carries citations on the text block", () => {
  const [h, t] = methodsBlocks(def, ["Ref"]);
  expect(h.kind).toBe("heading");
  expect((t as TextBlock).citations).toEqual(["Ref"]);
});
test("TeX with < and > is kept intact", () => {
  expect(plainMarkdown("$p < 0.05$ and $n > 30$")).toBe("$p < 0.05$ and $n > 30$");
  const real = "reject H0 if $p < \alpha$) or if $|t| > t_{crit}$";
  expect(plainMarkdown(real)).toBe(real);
  expect(plainMarkdown("<b>$a <b$</b>")).toBe("$a <b$");
});
