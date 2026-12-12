import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import katex from "katex";
import { describe, expect, it } from "vitest";
import { parseInline, parseMarkdown } from "../markdown.js";

// Every formula in the study design store must render in KaTeX's strict mode,
// so a typo shows up here rather than as red error text on a design page.
const storePath = fileURLToPath(new URL("../../../../engine/data/study_designs.json", import.meta.url));
const designs: { id: string; sections: Record<string, unknown> }[] = JSON.parse(readFileSync(storePath, "utf8"));

type Frag = { id: string; tex: string; display: boolean };

function collectParts(parts: any[], id: string, out: Frag[]) {
  for (const p of parts) {
    if (p.kind === "inline" || p.kind === "display") out.push({ id, tex: p.tex, display: p.kind === "display" });
    else if (p.parts) collectParts(p.parts, id, out);
  }
}

function collect(value: unknown, id: string, out: Frag[]) {
  if (typeof value === "string") {
    for (const b of parseMarkdown(value) as any[]) {
      if (b.parts) collectParts(b.parts, id, out);
      if (b.rows) for (const row of [b.header, ...b.rows]) for (const cell of row) collectParts(parseInline(cell), id, out);
    }
  } else if (Array.isArray(value)) {
    for (const v of value) collect(v, id, out);
  } else if (value && typeof value === "object") {
    for (const [k, v] of Object.entries(value)) if (k !== "code_examples") collect(v, id, out);
  }
}

const frags: Frag[] = [];
for (const d of designs) collect(d.sections, d.id, frags);

describe("study design formulas", () => {
  it("has display formulas to check", () => {
    expect(frags.filter((f) => f.display).length).toBeGreaterThan(50);
  });

  it("renders every formula in KaTeX strict mode", () => {
    const failures: string[] = [];
    for (const f of frags) {
      try {
        katex.renderToString(f.tex, { displayMode: f.display, throwOnError: true, strict: "error" });
      } catch (e) {
        failures.push(`${f.id}: ${f.tex} :: ${(e as Error).message}`);
      }
    }
    expect(failures).toEqual([]);
  });
});
