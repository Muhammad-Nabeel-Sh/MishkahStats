import { describe, it, expect } from "vitest";
import { parseInline, parseMarkdown } from "../markdown.js";

describe("parseInline colour spans", () => {
  it("keeps brackets inside LaTeX intact", () => {
    const parts = parseInline(":orange[$E[J] = \\frac{N^2}{4}$]");
    expect(parts).toEqual([
      {
        kind: "color",
        color: "orange",
        parts: [{ kind: "inline", tex: "E[J] = \\frac{N^2}{4}" }],
      },
    ]);
  });

  it("keeps intervals and nested brackets intact", () => {
    const parts = parseInline(":orange[$[\\hat{\\pi}_L, \\hat{\\pi}_U]$]");
    expect(parts).toEqual([
      {
        kind: "color",
        color: "orange",
        parts: [{ kind: "inline", tex: "[\\hat{\\pi}_L, \\hat{\\pi}_U]" }],
      },
    ]);
  });

  it("still parses colours nested inside bold", () => {
    const parts = parseInline("**see :orange[$x$]**");
    expect(parts).toHaveLength(1);
    expect(parts[0].kind).toBe("bold");
    expect(parts[0].parts[1]).toEqual({
      kind: "color",
      color: "orange",
      parts: [{ kind: "inline", tex: "x" }],
    });
  });

  it("supports plain nested brackets in a colour span", () => {
    const parts = parseInline(":green[see [this] here]");
    expect(parts).toEqual([
      {
        kind: "color",
        color: "green",
        parts: [{ kind: "text", text: "see [this] here" }],
      },
    ]);
  });
});

describe("parseMarkdown display math", () => {
  it("renders a formula containing brackets inside :orange[...]", () => {
    const md = "Where :orange[$E[J] = \\frac{N^2 - \\sum n_k^2}{4}$] is the expectation.";
    const parts = parseMarkdown(md)[0].parts;
    const colour = parts.find((p) => p.kind === "color");
    expect(colour).toBeTruthy();
    expect(colour.parts[0].kind).toBe("inline");
    expect(colour.parts[0].tex).toContain("E[J]");
    // Nothing is left as raw LaTeX prose.
    expect(parts.filter((p) => p.kind === "text").map((p) => p.text).join(" ")).not.toContain("\\frac");
  });
});

describe("parseMarkdown fenced code", () => {
  it("keeps spacing, and does not read $$ inside it as a formula", () => {
    const code = "   a      b\n0  $$1$$  2";
    expect(parseMarkdown("```\n" + code + "\n```")).toEqual([{ type: "code", lang: "", code }]);
  });
});
