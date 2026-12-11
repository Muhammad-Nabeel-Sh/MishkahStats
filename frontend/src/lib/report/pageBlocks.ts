/** Report blocks for the Calculator, Study Designs, Trial Design and DOE pages. */
import { headingBlock, tableBlock, textBlock } from "./blocks";
import { plainMarkdown } from "./methods";
import type { ReportBlock, SourceRef, TableBlock } from "./model";

const JUSTIFICATION_TITLE = "**Sample Size Justification**";

interface ResultLike {
  blocks?: unknown[];
}

/** The power calculation as a report: justification paragraph and the summary table. */
export function calculatorBlocks(
  result: ResultLike,
  typeLabel: string,
  params: Record<string, unknown>,
  testId?: string,
): ReportBlock[] {
  const raw = (result.blocks ?? []) as any[];
  const justification = raw.find(
    (b) => b?.type === "text" && String(b.content ?? "").includes(JUSTIFICATION_TITLE),
  );
  const table = raw.find((b) => b?.type === "table" && b.title === "Summary") ?? raw.find((b) => b?.type === "table");
  if (!justification && !table) return [];

  const source: SourceRef = { kind: "calculator", label: `Power & sample size: ${typeLabel}`, params };
  if (testId) source.testId = testId;
  const out: ReportBlock[] = [headingBlock("Sample size", 2)];
  if (justification) {
    const body = String(justification.content)
      .split("\n")
      .filter((line) => !line.includes(JUSTIFICATION_TITLE))
      .join("\n")
      .trim();
    if (body) out.push(textBlock(body, undefined, source));
  }
  if (table) {
    out.push(tableBlock(table, source));
  }
  return out;
}

/** A study design's description as a heading and one text block (nothing when it has no text). */
export function designBlocks(design: {
  name: string;
  sections?: { definition?: string; when_to_use?: string; assumptions?: string[] };
}): ReportBlock[] {
  const s = design.sections ?? {};
  const paragraphs: string[] = [];
  for (const part of [s.definition, s.when_to_use]) {
    const text = part ? plainMarkdown(part) : "";
    if (text) paragraphs.push(text);
  }
  if (s.assumptions?.length) {
    paragraphs.push(`Assumptions:\n${s.assumptions.map((a) => `- ${plainMarkdown(a)}`).join("\n")}`);
  }
  if (!paragraphs.length) return [];
  return [
    headingBlock(design.name, 2),
    textBlock(paragraphs.join("\n\n"), undefined, { kind: "other", label: `Study design: ${design.name}` }),
  ];
}

/** The bias checklist as a table: one row per bias, in the page's order. */
export function checklistBlock<B extends { label: string; risk?: string }>(
  designName: string,
  biases: B[],
  responses: Record<string, string>,
  keyOf: (b: B) => string,
): TableBlock {
  return tableBlock(
    {
      title: `Bias checklist: ${designName}`,
      columns: [{ name: "Bias" }, { name: "Risk" }, { name: "Response" }],
      data: biases.map((b) => [b.label, b.risk ?? "", responses[keyOf(b)] || "Not answered"]),
    },
    { kind: "other", label: `Bias checklist: ${designName}` },
  );
}
