// Shared types for the Solved Examples feature (audit S3).
// Keeping these here lets the page, the catalog, the defaults and the
// registry all agree on one shape, and lets new tests be added as data.

export interface TestGroup {
  label: string;
  disabled?: boolean;
  tests: string[];
}

export interface StepTable {
  columns: string[];
  data: (string | number)[][];
}

export interface Step {
  num: number;
  title: string;
  formula?: string;
  subresult?: string;
  table?: StepTable;
  csv_data?: string;
  csv_filename?: string;
}

export interface SummaryTable {
  columns: string[];
  data: (string | number)[][];
}

export type ExamplesOutput = {
  steps: Step[];
  summary: SummaryTable | null;
  summaryCsv: string;
  summaryCsvFilename: string;
  error: string;
};