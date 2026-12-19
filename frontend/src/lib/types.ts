// Wire-contract types are generated from shared/result.schema.json (S2).
// Regenerate with: npm run schema:types
import type {
  AnalysisResult,
  Block as GeneratedBlock,
  Column as GeneratedColumn,
  Caution as GeneratedCaution,
} from "./result-contract";

export type { GeneratedColumn as Column };
export type Caution = GeneratedCaution;

export type TableBlock = Extract<GeneratedBlock, { type: "table" }>;

export type MarkdownInlinePart =
  | { kind: "text"; text: string }
  | { kind: "inline"; tex: string }
  | { kind: "display"; tex: string }
  | { kind: "code"; text: string }
  | { kind: "bold"; parts: MarkdownInlinePart[] }
  | { kind: "italic"; parts: MarkdownInlinePart[] }
  | { kind: "link"; href: string; parts: MarkdownInlinePart[] }
  | { kind: "color"; color: string; parts: MarkdownInlinePart[] };

export type MarkdownBlock =
  | { type: "p"; parts: MarkdownInlinePart[] }
  | { type: "h1"; parts: MarkdownInlinePart[] }
  | { type: "h2"; parts: MarkdownInlinePart[] }
  | { type: "h3"; parts: MarkdownInlinePart[] }
  | { type: "quote"; parts: MarkdownInlinePart[] }
  | { type: "li"; ordered: boolean; num: number | null; parts: MarkdownInlinePart[] }
  | { type: "table"; header: string[]; rows: string[][] }
  | { type: "code"; lang: string; code: string };

export type FigureBlock = Extract<GeneratedBlock, { type: "figure" }>;

export type ImageBlock = Extract<GeneratedBlock, { type: "image" }>;

export type CalloutBlock = Extract<GeneratedBlock, { type: "text" | "info" | "success" | "warning" | "error" }>;

export type Block = CalloutBlock | TableBlock | FigureBlock | ImageBlock;

export type Result = AnalysisResult & { cached?: boolean; dataset_changed?: boolean };

export interface FinderDecision {
  schema_version: string;
  objective: string;
  answers: Record<string, string>;
  refinement: string | null;
  test_id: string;
  selected_at: string;
}

export interface RunEntry {
  id: string;
  ts: number;
  title: string;
  datasetId: string;
  testId: string;
  params: Record<string, unknown>;
  result: Result;
  /** Finder answers that led to this analysis, when launched from the wizard. */
  finder?: FinderDecision;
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
    | "terms"
    | "checkbox"
    | "radio"
    | "variable_groups"
    | "mr_set";
  numeric?: boolean;
  required?: boolean;
  /** Fields that share this name are alternatives: exactly one of them is needed. */
  one_of?: string;
  /** false: never pre-select a variable, because a wrong guess would give a wrong model. */
  auto?: boolean;
  min?: number;
  max?: number;
  default?: unknown;
  step?: number;
  options?: { value: string; label: string }[];
  /** "levels": the role whose column supplies them. "terms": [factors role, covariates role]. */
  from?: string | string[];
  placeholder?: string;
  multiline?: boolean;
  rows?: number;
  /** A short hint under the field. */
  help?: string;
  /** A function library (Compute): clicking an example inserts it. */
  functions?: { group: string; name: string; example: string; desc: string }[];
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
  n_vars?: number;
  description?: string | null;
  domain?: string | null;
  tags?: string[];
  license?: string | null;
  origin?: string | null;
  source_url?: string | null;
  citation?: string | null;
  recommended_for?: string[];
  /** The engine marks one bundled example as the workspace default. */
  default?: boolean;
  /** True for a dataset created by hand in the app. */
  hand_made?: boolean;
}

export interface VariableInfo {
  name: string;
  type: string;
  label: string;
  measure: "nominal" | "ordinal" | "scale" | string;
  /** The variable type used across the app (see VAR_TYPES in defineVariables.ts);
   *  it sets `measure`. Older engines omit it. */
  kind?: string;
  value_labels: Record<string, string> | null;
  missing: number | null;
  /** Declared user-missing codes from an SPSS import (already blanked in the data). */
  user_missing?: { lo: number | string; hi: number | string }[] | null;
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
  /** Set by an import: things the file had that could not be kept (shown to the user). */
  import_notes?: string[];
}

export interface VariableSummary {
  name: string;
  type: string;
  min: string | null;
  max: string | null;
  distinct: number | null;
  mean: string | null;
  std: string | null;
  q25: string | null;
  median: string | null;
  q75: string | null;
  count: number | null;
  null_pct: number | null;
}

export interface DatasetSummary {
  id: string;
  n: number;
  version: number;
  variables: VariableSummary[];
}

export interface TestInfo {
  id: string;
  name: string;
  category: string;
  group: string;
  kind: string;
  params: Record<string, string>;
  previewable?: boolean;
  /** Engine capability: this test can be run from summary statistics. */
  summary?: boolean;
  spec?: TestSpec;
  /** How well the analysis is checked (engine/validation_tiers.py). */
  validation?: { tier: string; label: string; meaning: string } | null;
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
  /** Present for findable entries; catalog-only entries omit the criteria. */
  objective?: string | string[] | null;
  dependent_var?: string | string[] | null;
  independent_var?: string | string[] | null;
  groups?: string | string[] | null;
  relation?: string | string[] | null;
  distribution?: string | string[] | null;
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

export interface ObjectiveRefinementOption {
  label: string;
  tests: string[];
}

export interface ObjectiveRefinement {
  when: Record<string, string | string[]>;
  question: string;
  options: ObjectiveRefinementOption[];
}

export interface ObjectiveHint {
  when: Record<string, string | string[]>;
  message: string;
}

export interface ObjectiveSchema {
  objective: string;
  fields: string[];
  fixed: Record<string, string>;
  defaults: Record<string, string>;
  options: Record<string, string[]>;
  refinements: ObjectiveRefinement[];
  hints: ObjectiveHint[];
}

export interface FinderCatalog {
  registry_categories: FinderCategory[];
  registry_titles: Record<string, string>;
  field_labels: Record<string, string>;
  checks: Record<string, [string, string, string, string | null][]>;
  registry_details?: Record<string, FinderDefinition>;
  finder_status: Record<string, "findable" | "catalog_only">;
  finder_catalog_only: Record<string, string>;
  objectives: ObjectiveSchema[];
}

export interface ConditionalOption {
  label: string;
  tests: string[];
}

export interface FinderResult {
  test_id: string;
  name: string;
  score: number;
  rank: number;
  reasons: string[];
  caveats: string[];
  guidance: string;
  requires_r: boolean;
}

export interface FinderMatchResponse {
  matches: string[];
  results: FinderResult[];
  all_matches: string[];
  refinement: string | null;
  conditional: {
    question: string;
    options: ConditionalOption[];
  } | null;
}
