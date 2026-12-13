/** Rules for the "define your variables" dialog (pure logic, no UI). */

export type VarType =
  | "nominal"
  | "ordinal"
  | "discrete"
  | "continuous"
  | "binary"
  | "date"
  | "text"
  | "id";

export const VAR_TYPES: { id: VarType; label: string }[] = [
  { id: "nominal", label: "Nominal" },
  { id: "ordinal", label: "Ordinal" },
  { id: "discrete", label: "Discrete" },
  { id: "continuous", label: "Continuous" },
  { id: "binary", label: "Binary" },
  { id: "date", label: "Date" },
  { id: "text", label: "Text" },
  { id: "id", label: "ID" },
];

export const TYPE_HINTS: Record<VarType, string> = {
  nominal: "Nominal: groups with no natural order, such as treatment arm or blood group.",
  ordinal: "Ordinal: groups in a natural order, such as pain (mild, moderate, severe).",
  discrete: "Discrete: whole-number counts, such as number of children or visits.",
  continuous: "Continuous: measurements on a scale, such as age, weight or blood pressure.",
  binary: "Binary: exactly two groups, such as yes/no or smoker/non-smoker.",
  date: "Date: calendar dates, such as date of birth. Type them as YYYY-MM-DD.",
  text: "Text: free text, such as comments. Not used in calculations.",
  id: "ID: a code that identifies each case, such as a patient number. Never averaged.",
};

/** The code is kept as typed text so half-typed values survive editing. */
/** The engine's 3-level measure for each type (date keeps its own). */
export const MEASURE_FOR_TYPE: Record<VarType, "nominal" | "ordinal" | "scale" | null> = {
  nominal: "nominal",
  ordinal: "ordinal",
  binary: "nominal",
  discrete: "scale",
  continuous: "scale",
  date: null,
  text: "nominal",
  id: "nominal",
};

/** A variable's type; older engines send only the measure. */
export function kindOf(v: { kind?: string; measure?: string; type?: string }): VarType {
  if (v.kind && VAR_TYPES.some((t) => t.id === v.kind)) return v.kind as VarType;
  if (/^(DATE|TIMESTAMP|TIME)/i.test(v.type ?? "")) return "date";
  if (v.measure === "ordinal") return "ordinal";
  if (v.measure === "scale") return "continuous";
  return "nominal";
}

/** The Test finder's answer for a variable of this type (null: no answer). */
export const FINDER_ANSWER: Record<VarType, string | null> = {
  binary: "Binary/Dichotomous",
  nominal: "Categorical",
  ordinal: "Ordinal",
  discrete: "Discrete",
  continuous: "Continuous",
  date: null,
  text: null,
  id: null,
};

export interface CategoryDraft {
  code: string;
  label: string;
}
export interface VarDraft {
  name: string;
  label: string;
  type: VarType;
  categories: CategoryDraft[];
}
export interface DatasetDraft {
  name: string;
  variables: VarDraft[];
}

export function newVariable(): VarDraft {
  return { name: "", label: "", type: "continuous", categories: [] };
}

export function emptyDraft(): DatasetDraft {
  return { name: "", variables: [newVariable()] };
}

const HAS_CATEGORIES: VarType[] = ["nominal", "ordinal", "binary"];

export function withType(v: VarDraft, t: VarType): VarDraft {
  let categories = v.categories;
  if (t === "binary") {
    if (categories.length !== 2) {
      categories = [
        { code: "0", label: "No" },
        { code: "1", label: "Yes" },
      ];
    }
  } else if (t === "nominal" || t === "ordinal") {
    if (categories.length < 2) {
      categories = [...categories];
      while (categories.length < 2) {
        categories.push({ code: String(categories.length + 1), label: "" });
      }
    }
  }
  return { ...v, type: t, categories };
}

export interface DraftErrors {
  datasetName?: string;
  list?: string;
  vars: { name?: string; categories?: string }[];
}

const NAME_RE = /^[A-Za-z_][A-Za-z0-9_]*$/;
const CODE_RE = /^-?\d+$/;

function categoryError(v: VarDraft): string | undefined {
  if (!HAS_CATEGORIES.includes(v.type)) return undefined;
  const cats = v.categories;
  if (v.type === "binary") {
    if (cats.length !== 2) return "Binary needs exactly two categories.";
  } else if (cats.length < 2) {
    return "Add at least two categories.";
  }
  const codes = cats.map((c) => c.code.trim());
  if (codes.some((c) => !CODE_RE.test(c))) return "Codes must be whole numbers.";
  const nums = codes.map(Number);
  if (new Set(nums).size !== nums.length) return "Each code can be used once.";
  if (cats.some((c) => !c.label.trim())) return "Give each category a label.";
  if (v.type === "ordinal" && nums.some((n, i) => i > 0 && n <= nums[i - 1])) {
    return "List ordinal categories with codes increasing in order.";
  }
  return undefined;
}

export function validateDraft(d: DatasetDraft): DraftErrors {
  const errors: DraftErrors = { vars: [] };
  if (!d.name.trim()) errors.datasetName = "Give the dataset a name.";
  if (d.variables.length === 0) errors.list = "Add at least one variable.";
  const seen = new Set<string>();
  for (const v of d.variables) {
    const e: { name?: string; categories?: string } = {};
    const name = v.name.trim();
    if (!name) e.name = "Give this variable a name.";
    else if (!NAME_RE.test(name)) e.name = "Use letters, digits and _ only, starting with a letter or _.";
    else if (name.toLowerCase() === "rowid") e.name = "rowid is reserved; choose another name.";
    else if (seen.has(name.toLowerCase())) e.name = "Another variable already has this name.";
    if (name) seen.add(name.toLowerCase());
    const c = categoryError(v);
    if (c) e.categories = c;
    errors.vars.push(e);
  }
  return errors;
}

export function hasErrors(e: DraftErrors): boolean {
  return !!(e.datasetName || e.list || e.vars.some((v) => v.name || v.categories));
}

export interface CreateDatasetBody {
  name: string;
  variables: {
    name: string;
    label: string;
    type: VarType;
    categories: { code: number; label: string }[];
  }[];
}

export function toCreateBody(d: DatasetDraft): CreateDatasetBody {
  return {
    name: d.name.trim(),
    variables: d.variables.map((v) => ({
      name: v.name.trim(),
      label: v.label.trim(),
      type: v.type,
      categories: HAS_CATEGORIES.includes(v.type)
        ? v.categories.map((c) => ({ code: Number(c.code.trim()), label: c.label.trim() }))
        : [],
    })),
  };
}
