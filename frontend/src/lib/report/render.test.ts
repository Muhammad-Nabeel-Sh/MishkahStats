// @vitest-environment jsdom
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { collectCitations, newDoc, normalizeDoc, numbering, stripNumber, type ReportDoc } from "./model";
import { layout, reportHtml, reportLatex, reportMarkdown, reportPayload, textSequence } from "./render";

const PNG =
  "iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAIAAAD91JpzAAAAFklEQVR4nGP4z8DwHxjAwMDA8B8MGAAATAv5xdGqHosAAAAASUVORK5CYII=";

/** A report with one of everything (the parity fixture). */
function fixtureDoc(templateId: "apa" | "plain"): ReportDoc {
  const src = { kind: "output" as const, label: "t-test", testId: "cox", datasetId: "trial" };
  return {
    ...newDoc(),
    title: "Trial report",
    templateId,
    blocks: [
      { kind: "heading", id: "h1", level: 1, text: "Results" },
      { kind: "text", id: "t1", text: "Participants were **randomised** in *two* arms.\n- First point\n- Second point" },
      {
        kind: "table", id: "tb1", caption: "Baseline characteristics", footnote: "Values are n (%) or mean (SD).",
        note: "Two sites.", columns: [{ name: "Characteristic" }, { name: "Drug" }, { name: "Placebo" }],
        rows: [["Age, years", "61.2 (9.8)", "60.7 (10.1)"], ["Female", "42 (51%)", "39 (48%)"]],
        source: src, citations: ["Cox DR (1972). Regression models and life-tables."],
      },
      { kind: "heading", id: "h2", level: 2, text: "Survival" },
      {
        kind: "table", id: "tb2", caption: "Cox regression", landscape: true,
        columns: [{ name: "Term" }, { name: "HR" }, { name: "*p*" }],
        rows: [["Drug", 0.7123, 0.0314]], source: src,
        citations: ["Cox DR (1972). Regression models and life-tables.", "Efron B (1977). The efficiency of Cox's likelihood."],
      },
      { kind: "pagebreak", id: "pb1" },
      { kind: "figure", id: "f1", caption: "Kaplan–Meier curves", note: "Shaded: 95% CI.", png: PNG, widthIn: 5.5, heightIn: 3.5, source: { kind: "figure", label: "graph" } },
      { kind: "references", id: "r1", title: "References" },
    ],
  };
}

describe("report model", () => {
  it("strips stored numbers from titles and numbers tables and figures apart", () => {
    expect(stripNumber("Table 2. Cox regression")).toBe("Cox regression");
    expect(stripNumber("Figure 1: KM")).toBe("KM");
    expect(stripNumber("Table 1")).toBe("Table 1");
    expect(stripNumber("Tables of results")).toBe("Tables of results");
    const n = numbering(fixtureDoc("apa").blocks);
    expect([n.get("tb1"), n.get("tb2"), n.get("f1")]).toEqual(["Table 1", "Table 2", "Figure 1"]);
  });

  it("collects each citation once, in first-use order", () => {
    expect(collectCitations(fixtureDoc("apa").blocks)).toEqual([
      "Cox DR (1972). Regression models and life-tables.",
      "Efron B (1977). The efficiency of Cox's likelihood.",
    ]);
  });

  it("normalizes partial or foreign documents", () => {
    const d = normalizeDoc({ id: "x", blocks: [{ kind: "heading", id: "a", level: 1, text: "Hi" }, { kind: "bogus", id: "b" }, null] });
    expect(d.id).toBe("x");
    expect(d.blocks.map((b) => b.id)).toEqual(["a"]);
    expect(d.templateId).toBe("apa");
    expect(d.page.size).toBe("a4");
  });
});

describe("report layout", () => {
  it("formats cells in the number style and puts the note after the footnote", () => {
    const items = layout(fixtureDoc("apa"), "apa");
    const t2 = items.find((i) => i.kind === "table" && i.blockId === "tb2");
    expect(t2 && t2.kind === "table" && t2.rows[0]).toEqual(["Drug", "0.712", "0.031"]);
    const t1 = items.find((i) => i.kind === "table" && i.blockId === "tb1");
    expect(t1 && t1.kind === "table" && t1.note).toBe("Values are n (%) or mean (SD). Two sites.");
  });

  it("drops an empty references block and keeps lists as marked paragraphs", () => {
    const doc = fixtureDoc("apa");
    doc.blocks = doc.blocks.filter((b) => b.kind === "text" || b.kind === "references");
    const seq = textSequence(layout(doc, "apa"), "apa");
    expect(seq).toEqual(["Trial report", "Participants were randomised in two arms.", "• First point", "• Second point"]);
  });
});

/** The text of an HTML report, paragraph by paragraph, as a reader (and Word) sees it. */
function htmlSequence(html: string): string[] {
  const dom = new DOMParser().parseFromString(html, "text/html");
  return [...dom.querySelectorAll("p, h1, h2, h3, th, td")]
    .map((el) => (el.textContent ?? "").replace(/\s+/g, " ").trim())
    .filter(Boolean);
}

describe("export parity", () => {
  for (const tpl of ["apa", "plain"] as const) {
    it(`the HTML (preview, file, print) has exactly the report's text sequence — ${tpl}`, () => {
      const doc = fixtureDoc(tpl);
      const expected = textSequence(layout(doc, "apa"), tpl);
      expect(htmlSequence(reportHtml(doc, "apa", "file"))).toEqual(expected);
      expect(htmlSequence(reportHtml(doc, "apa", "print"))).toEqual(expected);
    });
  }

  it("APA captions go above figures, plain captions below", () => {
    const apa = reportHtml(fixtureDoc("apa"), "apa");
    expect(apa.indexOf("Figure 1")).toBeLessThan(apa.indexOf("<img"));
    const plain = reportHtml(fixtureDoc("plain"), "apa");
    expect(plain.indexOf("<img")).toBeLessThan(plain.indexOf("Figure 1."));
  });

  it("keeps the shared Word fixture in step (engine/tests_auto/fixtures/report_parity.json)", () => {
    const here = dirname(fileURLToPath(import.meta.url));
    const file = resolve(here, "../../../../engine/tests_auto/fixtures/report_parity.json");
    const cases = (["apa", "plain"] as const).map((tpl) => {
      const doc = fixtureDoc(tpl);
      return { template: tpl, payload: reportPayload(doc, "apa"), sequence: textSequence(layout(doc, "apa"), tpl) };
    });
    const text = JSON.stringify(cases, null, 1) + "\n";
    if (process.env.UPDATE_REPORT_FIXTURE || !existsSync(file)) writeFileSync(file, text);
    // Git may check the file out with CRLF line endings (core.autocrlf on Windows).
    const onDisk = readFileSync(file, "utf8").replace(/\r\n/g, "\n");
    expect(onDisk, "run UPDATE_REPORT_FIXTURE=1 npx vitest run src/lib/report").toBe(text);
  });
});

describe("markdown and latex", () => {
  it("number, caption and note every table and figure", () => {
    const md = reportMarkdown(fixtureDoc("apa"), "apa");
    expect(md).toContain("**Table 1.** Baseline characteristics");
    expect(md).toContain("*Note.* Values are n (%) or mean (SD). Two sites.");
    expect(md).toContain("- First point");
    expect(md).toContain("## Results");
    const { tex, figures } = reportLatex(fixtureDoc("apa"), "apa");
    expect(tex).toContain("\\label{tbl:tb2}");
    expect(tex).toContain("\\begin{landscape}");
    expect(tex).toContain("\\begin{itemize}");
    expect(tex).toContain("\\textbf{randomised}");
    expect(tex).toContain("\\clearpage");
    expect(figures).toEqual([{ name: "figure-1.png", png: PNG }]);
  });
});
