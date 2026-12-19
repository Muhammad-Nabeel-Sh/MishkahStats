import type { MrSet } from "./mrSets";
import type { SpecField } from "./types";

// Wide to Long: with groups defined the engine ignores the single-group
// fields; without them the group-only fields mean nothing.
const SINGLE_GROUP_FIELDS = ["cols", "names_to", "values_to"];
const GROUP_ONLY_FIELDS = ["index_name", "drop_empty"];

/** True when the dialog should not show (or send) this field right now. */
export function fieldHidden(
  allFields: SpecField[],
  f: SpecField,
  params: Record<string, unknown>,
): boolean {
  const gf = allFields.filter((x) => x.kind === "variable_groups");
  if (gf.length === 0) return false;
  const active = gf.some((x) => ((params[x.name] as unknown[]) ?? []).length > 0);
  if (SINGLE_GROUP_FIELDS.includes(f.name)) return active;
  if (GROUP_ONLY_FIELDS.includes(f.name)) return !active;
  return false;
}

/** The first unmet role/option requirement among visible fields, or "". */
export function unmetRequirement(
  roles: SpecField[],
  options: SpecField[],
  params: Record<string, unknown>,
  allFields: SpecField[],
): string {
  for (const f of roles) {
    if (fieldHidden(allFields, f, params)) continue;
    const v = params[f.name];
    if (f.kind === "variables" || f.kind === "variables_multi") {
      const min = f.min ?? (f.kind === "variables" ? 2 : 1);
      if (((v as string[]) ?? []).length < min) {
        return `Select at least ${min} variable${min > 1 ? "s" : ""} for “${f.label}”.`;
      }
      continue;
    }
    if (f.required && (v === undefined || v === null || v === "")) {
      return `“${f.label}” is required.`;
    }
  }
  const alternatives = new Set(roles.flatMap((f) => (f.one_of ? [f.one_of] : [])));
  for (const name of alternatives) {
    const fields = roles.filter((f) => f.one_of === name);
    const filled = fields.filter((f) => params[f.name]).length;
    if (filled === 1) continue;
    const labels = fields.map((f) => `“${f.label}”`).join(" or ");
    return filled === 0 ? `Choose ${labels}.` : `Choose only one of ${labels}.`;
  }
  for (const f of options) {
    if (fieldHidden(allFields, f, params)) continue;
    const v = params[f.name];
    if (f.required && (v === undefined || v === null || v === "")) {
      return `“${f.label}” is required.`;
    }
  }
  return "";
}

export const NO_MR_SETS = "Define a multiple-response set in Variable View first.";

/** What stops a run because of the dataset's multiple-response sets (null: still being read), or "". */
export function mrSetIssue(
  fields: SpecField[],
  params: Record<string, unknown>,
  sets: MrSet[] | null,
): string {
  const setFields = fields.filter((f) => f.kind === "mr_set");
  if (setFields.length === 0 || sets === null) return "";
  if (sets.length === 0) return NO_MR_SETS;
  for (const f of setFields) {
    const name = params[f.name];
    if (!name) continue;
    const found = sets.find((s) => s.name === name);
    if (!found) return `There is no multiple-response set named ${name}.`;
    if (found.problem) return `${found.name}: ${found.problem}`;
  }
  return "";
}

/** The set to pre-select in each required, still empty set field: the first usable one. */
export function defaultSets(
  fields: SpecField[],
  params: Record<string, unknown>,
  sets: MrSet[],
): Record<string, string> {
  const first = sets.find((s) => !s.problem);
  if (!first) return {};
  return Object.fromEntries(
    fields
      .filter((f) => f.kind === "mr_set" && f.required && !params[f.name])
      .map((f) => [f.name, first.name]),
  );
}
