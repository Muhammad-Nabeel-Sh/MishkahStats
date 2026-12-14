// Helpers for the Study Designs reference portal: the one-line summary on
// each design card, and the search across all designs.

export interface DesignFamilyGroup {
  name: string;
  ids: string[];
}

export interface DesignFamily {
  key: string;
  tier: string;
  name: string;
  lead: string;
  groups: DesignFamilyGroup[];
}

/** Definition text without markdown emphasis, code ticks or LaTeX. */
function plainText(md: string): string {
  return md
    .replace(/\$\$[\s\S]+?\$\$/g, " ")
    .replace(/\$[^$\n]+\$/g, " ")
    .replace(/\*\*|\*|`/g, "")
    .replace(/\s+/g, " ")
    .trim();
}

/**
 * The card summary: the definition's first sentence, or its first two when
 * the first is too short to say anything (e.g. "The SCCS uses only cases.").
 */
export function designBlurb(definition: string | undefined, max = 230): string {
  const text = plainText(definition ?? "");
  if (!text) return "";
  const parts = text.split(/(?<=[.!?])\s+(?=[A-Z(])/);
  let out = parts[0];
  if (out.length < 80 && parts.length > 1) out = `${out} ${parts[1]}`;
  if (out.length <= max) return out;
  const cut = out.slice(0, max - 1);
  return `${cut.slice(0, cut.lastIndexOf(" "))}…`;
}

/** True when the query appears in the design's name, aliases or definition. */
export function designMatches(design: any, query: string): boolean {
  const q = query.trim().toLowerCase();
  if (!q) return true;
  if (String(design.name ?? "").toLowerCase().includes(q)) return true;
  if ((design.aliases ?? []).some((a: string) => a.toLowerCase().includes(q))) return true;
  return plainText(design.sections?.definition ?? "").toLowerCase().includes(q);
}

/** The family and group a design belongs to, or null if it is in none. */
export function familyOf(
  families: DesignFamily[],
  id: string,
): { family: DesignFamily; group: string } | null {
  for (const family of families)
    for (const g of family.groups) if (g.ids.includes(id)) return { family, group: g.name };
  return null;
}

export function familySize(family: DesignFamily): number {
  return family.groups.reduce((n, g) => n + g.ids.length, 0);
}
