// Model terms for the model-builder dialogs: the expression is plain text that
// the engine parses and checks; these helpers only build common ones.

const SYNTACTIC = /^[A-Za-z.][A-Za-z0-9._]*$/;

/** A column name as it must be written in a term expression. */
export function termName(name: string): string {
  return SYNTACTIC.test(name) ? name : `\`${name}\``;
}

function combinations<T>(items: T[], size: number): T[][] {
  if (size === 0) return [[]];
  const out: T[][] = [];
  items.forEach((item, i) => {
    for (const rest of combinations(items.slice(i + 1), size - 1)) out.push([item, ...rest]);
  });
  return out;
}

/** Every interaction among these variables, lowest order first. */
export function interactions(vars: string[], maxOrder = 4): string[] {
  const named = vars.map(termName);
  const out: string[] = [];
  for (let k = 2; k <= Math.min(named.length, maxOrder); k++) {
    for (const c of combinations(named, k)) out.push(c.join(":"));
  }
  return out;
}

/** All factor interactions plus covariate main effects (the SPSS and jamovi default). */
export function fullFactorial(factors: string[], covariates: string[]): string {
  const parts: string[] = [];
  if (factors.length) parts.push(factors.map(termName).join(" * "));
  parts.push(...covariates.map(termName));
  return parts.join(" + ");
}

export function mainEffects(factors: string[], covariates: string[]): string {
  return [...factors, ...covariates].map(termName).join(" + ");
}

function topLevelTerms(expr: string): string[] {
  const out: string[] = [];
  let depth = 0;
  let quoted = false;
  let cur = "";
  for (const ch of expr) {
    if (ch === "`") quoted = !quoted;
    if (!quoted && ch === "(") depth++;
    if (!quoted && ch === ")") depth--;
    if (!quoted && depth === 0 && ch === "+") {
      out.push(cur.trim());
      cur = "";
    } else {
      cur += ch;
    }
  }
  if (cur.trim()) out.push(cur.trim());
  return out.filter(Boolean);
}

export function hasTerm(expr: string, term: string): boolean {
  return topLevelTerms(expr).includes(term);
}

/** Add a term to the expression, or remove it if it is one of its "+" parts. */
export function toggleTerm(expr: string, term: string): string {
  const parts = topLevelTerms(expr);
  return (parts.includes(term) ? parts.filter((p) => p !== term) : [...parts, term]).join(" + ");
}
