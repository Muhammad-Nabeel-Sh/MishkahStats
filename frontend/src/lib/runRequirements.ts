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
  for (const f of options) {
    if (fieldHidden(allFields, f, params)) continue;
    const v = params[f.name];
    if (f.required && (v === undefined || v === null || v === "")) {
      return `“${f.label}” is required.`;
    }
  }
  return "";
}
