import type { FinderDefinition } from "../types";
import { headingBlock, textBlock } from "./blocks";
import type { ReportBlock, SourceRef } from "./model";

/** Rich catalog text (HTML-ish) as plain Markdown: tags removed, bullets as "- ". */
export function plainMarkdown(rich: string): string {
  return rich
    .replace(/<br\s*\/?>/gi, "\n")
    .replace(/<\/(p|li|div)>/gi, "\n")
    .replace(/\$[^$]*\$|<\/?[a-zA-Z][^>]*>/g, (m) => (m.startsWith("$") ? m : ""))
    .split("\n")
    .map((line) => line.replace(/^\s*[•·]\s*/, "- ").trimEnd())
    .join("\n")
    .trim();
}

function firstSentence(text: string): string {
  const m = /\.\s+(?=[A-Z])/.exec(text);
  return m ? text.slice(0, m.index + 1) : text;
}

export function methodsText(def: FinderDefinition): string {
  let out = `${def.name} was used.`;
  const explanation = def.explanation ? plainMarkdown(def.explanation) : "";
  if (explanation) out += ` ${firstSentence(explanation)}`;
  const items = (def.core_assumptions ? plainMarkdown(def.core_assumptions) : "")
    .split("\n")
    .map((l) => l.replace(/^\s*(?:[-*]|\d+[.)])\s+/, "").trim())
    .filter(Boolean);
  if (items.length) out += `\n\nIts assumptions are:\n${items.map((i) => `- ${i}`).join("\n")}`;
  return out;
}

export function methodsBlocks(def: FinderDefinition, citations: string[], source?: SourceRef): ReportBlock[] {
  return [headingBlock(def.name, 2), textBlock(methodsText(def), citations, source)];
}
