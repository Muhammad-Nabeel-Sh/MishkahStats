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
}
