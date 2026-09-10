import type { MarkdownInlinePart, MarkdownBlock } from "./types";
export function parseInline(line: string): MarkdownInlinePart[];
export function parseMarkdown(text: string): MarkdownBlock[];
export function assertClean(blocks: MarkdownBlock[]): string[];
