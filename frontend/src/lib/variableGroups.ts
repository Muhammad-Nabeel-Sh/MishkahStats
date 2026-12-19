/** One group of columns that Wide to Long stacks into a single new column. */
export type VariableGroup = { name: string; columns: string[] };

/**
 * Checks the groups before the dialog runs. Returns the first problem as a
 * message, or null when the groups can be used (an empty list is valid: the
 * step then stacks the plain "Columns to stack" selection).
 */
export function validateGroups(
  groups: VariableGroup[],
  allColumns: string[],
): string | null {
  if (groups.length === 0) return null;

  const known = new Set(allColumns);
  const seenNames = new Set<string>();
  for (const g of groups) {
    const name = g.name.trim();
    if (!name) return "Give every group a name.";
    if (seenNames.has(name.toLowerCase())) {
      return `Two groups share the name “${name}”; group names must be different.`;
    }
    seenNames.add(name.toLowerCase());
    if (g.columns.length === 0) return `Group “${name}” has no columns.`;
  }

  const owner = new Map<string, string>();
  for (const g of groups) {
    const name = g.name.trim();
    for (const c of g.columns) {
      if (!known.has(c)) return `Column “${c}” in group “${name}” is not in the dataset.`;
      const prev = owner.get(c);
      if (prev !== undefined) {
        return prev === name
          ? `Column “${c}” is listed twice in group “${name}”.`
          : `Column “${c}” is in more than one group (“${prev}” and “${name}”).`;
      }
      owner.set(c, name);
    }
  }

  const first = groups[0];
  for (const g of groups.slice(1)) {
    if (g.columns.length !== first.columns.length) {
      return (
        `Group “${g.name.trim()}” has ${g.columns.length} column${g.columns.length === 1 ? "" : "s"} ` +
        `but “${first.name.trim()}” has ${first.columns.length}; every group needs the same number.`
      );
    }
  }
  return null;
}
