// Pure logic for the multiple-response sets dialog (MrSetsModal.svelte).

export type MrType = "dichotomy" | "category";

/** A set as the engine stores it. `counted_value` is a number or text (null for a category set). */
export interface MrSet {
  name: string;
  label: string;
  type: MrType;
  variables: string[];
  counted_value: number | string | null;
}

/** A set being edited: the counted value is what the user typed. */
export interface MrDraft {
  name: string;
  label: string;
  type: MrType;
  variables: string[];
  counted: string;
}

export const MR_TYPES: { id: MrType; label: string; hint: string }[] = [
  {
    id: "dichotomy",
    label: "Dichotomy",
    hint: "One yes/no variable per choice. A respondent chose it when the variable equals the counted value.",
  },
  {
    id: "category",
    label: "Category",
    hint: "Each variable holds one answer from the same list of categories.",
  },
];

export function emptyDraft(): MrDraft {
  return { name: "", label: "", type: "dichotomy", variables: [], counted: "1" };
}

export function toDraft(s: MrSet): MrDraft {
  return {
    name: s.name,
    label: s.label === s.name ? "" : s.label,
    type: s.type,
    variables: [...s.variables],
    counted: s.counted_value === null || s.counted_value === undefined ? "" : String(s.counted_value),
  };
}

/** The number the user typed, or the text when it is not one. The engine coerces it again to the
 *  column's type, so "1" on a numeric column is stored as 1. */
export function parseCounted(text: string): number | string {
  const t = text.trim();
  if (t !== "" && Number.isFinite(Number(t))) return Number(t);
  return t;
}

export function toSet(d: MrDraft): MrSet {
  return {
    name: d.name.trim(),
    label: d.label.trim() || d.name.trim(),
    type: d.type,
    variables: [...d.variables],
    counted_value: d.type === "dichotomy" ? parseCounted(d.counted) : null,
  };
}

/** The first problem with a draft (the engine checks again), or "" when it can be added. */
export function validateDraft(d: MrDraft, others: MrSet[]): string {
  const name = d.name.trim();
  if (!name) return "Give the set a name.";
  if (others.some((o) => o.name.toLowerCase() === name.toLowerCase())) {
    return `A set named ${name} already exists.`;
  }
  if (d.variables.length < 2) return "Choose at least 2 variables.";
  if (d.type === "dichotomy" && d.counted.trim() === "") return "Enter the counted value.";
  return "";
}

/** The sets with the one at `index` replaced (or appended when `index` is -1). */
export function withSet(sets: MrSet[], index: number, s: MrSet): MrSet[] {
  const next = [...sets];
  if (index < 0) next.push(s);
  else next[index] = s;
  return next;
}

export function describeSet(s: MrSet): string {
  const how = s.type === "dichotomy" ? `counts ${s.counted_value}` : "categories";
  return `${s.variables.length} variables, ${how}`;
}
