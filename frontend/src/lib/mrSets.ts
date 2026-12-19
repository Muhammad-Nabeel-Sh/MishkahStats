// Pure logic for the multiple-response sets dialog (MrSetsModal.svelte).

export type MrType = "dichotomy" | "category";

/** A set as the engine stores it. `counted_value` is a number, text or true/false (null for a
 *  category set). `problem` is set by the engine when the counted value no longer fits the data. */
export interface MrSet {
  name: string;
  label: string;
  type: MrType;
  variables: string[];
  counted_value: number | string | boolean | null;
  problem?: string;
  /** Sent with a save when a set was renamed: the name it had, so the engine finds the stored one. */
  original_name?: string;
}

/** A set being edited: the counted value is what the user typed. */
export interface MrDraft {
  name: string;
  label: string;
  type: MrType;
  variables: string[];
  counted: string;
  /** The name the set had when the dialog opened it ("" for a new set). */
  original: string;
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
  return { name: "", label: "", type: "dichotomy", variables: [], counted: "1", original: "" };
}

export function toDraft(s: MrSet): MrDraft {
  return {
    name: s.name,
    label: s.label === s.name ? "" : s.label,
    type: s.type,
    variables: [...s.variables],
    counted: s.counted_value === null || s.counted_value === undefined ? "" : String(s.counted_value),
    original: s.name,
  };
}

export function toSet(d: MrDraft): MrSet {
  const set: MrSet = {
    name: d.name.trim(),
    label: d.label.trim() || d.name.trim(),
    type: d.type,
    variables: [...d.variables],
    // The typed text goes as it is: the engine converts it by the columns' type, so "01" stays
    // text on a text column and "1" becomes the number 1 on a numeric one.
    counted_value: d.type === "dichotomy" ? d.counted.trim() : null,
  };
  if (d.original) set.original_name = d.original;
  return set;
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

/** What the dialog shows in place of the list: editing stays off unless the sets were read. */
export type ListMode = "loading" | "failed" | "empty" | "list";

export function listMode(loaded: boolean, failed: boolean, count: number): ListMode {
  if (failed) return "failed";
  if (!loaded) return "loading";
  return count === 0 ? "empty" : "list";
}
