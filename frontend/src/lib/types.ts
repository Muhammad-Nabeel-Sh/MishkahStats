export interface Column {
  name: string;
  type: "str" | "int" | "float";
  format?: string;
}

export interface TableBlock {
  type: "table";
  title: string;
  columns: Column[];
  data: (string | number)[][];
  footnote?: string | null;
  style?: string | null;
}

export interface FigureBlock {
  type: "figure";
  title: string;
  plotly: { data: unknown[]; layout: Record<string, unknown> };
}

export interface CalloutBlock {
  type: "text" | "info" | "success" | "warning" | "error";
  content: string;
}

export type Block = TableBlock | FigureBlock | CalloutBlock;

export interface Result {
  test_id: string;
  title: string;
  dataset_id: string | null;
  blocks: Block[];
  syntax: string;
  citations: string[];
  cached?: boolean;
}

export interface RunEntry {
  id: string;
  ts: number;
  title: string;
  datasetId: string;
  testId: string;
  params: Record<string, unknown>;
  result: Result;
}

export interface SpecField {
  name: string;
  label: string;
  kind:
    | "variable"
    | "variables"
    | "variables_multi"
    | "number"
    | "select"
    | "levels"
    | "text"
    | "checkbox"
    | "radio";
  numeric?: boolean;
  required?: boolean;
  min?: number;
  default?: unknown;
  step?: number;
  options?: { value: string; label: string }[];
  from?: string;
  placeholder?: string;
  multiline?: boolean;
}

export interface TestSpec {
  roles: SpecField[];
  levels: SpecField[];
  options: SpecField[];
}

export interface DatasetInfo {
  id: string;
  label: string;
  n: number;
  source: string;
}

export interface VariableInfo {
  name: string;
  type: string;
  label: string;
  measure: "nominal" | "ordinal" | "scale" | string;
  value_labels: Record<string, string> | null;
  missing: number | null;
}

export interface SyntaxEntry {
  op: string;
  syntax: string;
  ts: string;
}

export interface DatasetMeta {
  id: string;
  label: string;
  n: number;
  variables: VariableInfo[];
}

export interface TestInfo {
  id: string;
  name: string;
  category: string;
  group: string;
  kind: string;
  params: Record<string, string>;
  previewable?: boolean;
  spec?: TestSpec;
}

// ----------------------------------------------------------------------
// Test finder
// ----------------------------------------------------------------------

export interface CheckEntry {
  name: string;
  category: string;
  description: string;
}

export interface FinderDefinition {
  name: string;
  objective: string | string[] | null;
  dependent_var: string | string[] | null;
  independent_var: string | string[] | null;
  groups: string | string[] | null;
  relation: string | string[] | null;
  distribution: string | string[] | null;
  explanation: string | null;
  example: string | null;
  formula: string | null;
  decision_rules: string | null;
  core_assumptions: string | null;
  interpretation: string | null;
  post_hoc: string | null;
  realworld_apps: string | null;
  test_id: string | null;
}

export interface FinderCategory {
  main: string;
  sub: string | null;
  tests: string[];
}

export interface FinderCatalog {
  definitions: FinderDefinition[];
  categories: FinderCategory[];
  registry_categories: FinderCategory[];
  registry_titles: Record<string, string>;
  checks: Record<string, [string, string, string, string | null][]>;
  registry_details: Record<string, FinderDefinition>;
}

export interface ConditionalOption {
  label: string;
  tests: string[];
}

export interface FinderMatchResponse {
  matches: string[];
  conditional: {
    question: string;
    options: ConditionalOption[];
  } | null;
}
