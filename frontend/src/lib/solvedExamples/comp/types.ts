import type { Step, SummaryTable } from "../types";

export interface ProduceResult {
  steps: Step[];
  summary: SummaryTable | null;
  summaryCsv: string;
  summaryCsvFilename: string;
}
