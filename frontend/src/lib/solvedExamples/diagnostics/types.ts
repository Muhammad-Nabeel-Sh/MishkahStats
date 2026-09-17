// Shared types for modular diagnostics step-by-step modules.
// Reuses the solvedExamples math contract (Step / SummaryTable shapes).
import type {
  Step as MonolithStep,
  SummaryTable as MonolithSummary,
} from "../types";

export interface StepBlock {
  title: string;
  formula?: string;
  subresult?: string;
  blocks?: StepBlock[]; // nested detail under a numbered step
}

export interface Step {
  num: number;
  title: string;
  formula?: string;
  subresult?: string;
  table?: { columns: string[]; data: (string | number)[][] };
  csv_data?: string;
  csv_filename?: string;
}

export interface SummaryTable {
  columns: string[];
  data: (string | number)[][];
}

export interface ProduceResult {
  steps: Step[];
  summary: SummaryTable;
  summaryCsv: string;
  summaryCsvFilename: string;
}

export interface InputSpec {
  name: string;
  label: string;
  kind: "text" | "textarea" | "number";
  default?: string | number;
  help?: string;
  min?: number;
  max?: number;
  step?: number;
}

export type { MonolithStep, MonolithSummary };
