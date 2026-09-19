// Summary-statistics variants for the Analyze dialog (MedCalc-style): a test can
// be run from summary inputs (mean/SD/n) instead of dataset columns. These run
// entirely in the frontend via the shared step solvers and append a result entry
// to the Output page.
import type { AnalysisResult, Block } from "../../result-contract";
import { computeTtest, computeZtest, computeStudentsT, computeWelchT, computePairedT } from "./solvers";
import type { ProduceResult } from "./types";

export interface SummaryField {
  key: string;
  label: string;
  default: number;
  min?: number;
  step?: number;
}

export interface SummaryTestDef {
  testId: string;
  fields: SummaryField[];
  build: (values: Record<string, number>) => Record<string, string>;
  compute: (inputs: Record<string, string>) => ProduceResult;
}

const n = (key: string, label: string, def = 30): SummaryField => ({ key, label, default: def, min: 2, step: 1 });
const dec = (key: string, label: string, def = 0, min?: number): SummaryField => ({ key, label, default: def, min, step: 0.1 });

export const SUMMARY_TESTS: Record<string, SummaryTestDef> = {
  one_sample_ttest: {
    testId: "one_sample_ttest",
    fields: [dec("xbar", "Sample mean (x̄)"), dec("s", "Sample SD (s)", 1, 0.01), n("n", "Sample size (n)"), dec("mu", "Hypothesized mean (μ₀)")],
    build: (v) => ({ xbar: String(v.xbar), s: String(v.s), n: String(v.n), mu: String(v.mu) }),
    compute: computeTtest,
  },
  one_sample_z_test: {
    testId: "one_sample_z_test",
    fields: [dec("xbar", "Sample mean (x̄)"), n("n", "Sample size (n)"), dec("mu", "Population mean (μ₀)"), dec("sigma", "Known σ", 1, 0.0001)],
    build: (v) => ({ xbar: String(v.xbar), n: String(v.n), mu: String(v.mu), sigma: String(v.sigma) }),
    compute: computeZtest,
  },
  independent_ttest: {
    testId: "independent_ttest",
    fields: [n("n1", "Group 1 n"), dec("m1", "Group 1 mean"), dec("s1", "Group 1 SD", 1, 0.01), n("n2", "Group 2 n"), dec("m2", "Group 2 mean"), dec("s2", "Group 2 SD", 1, 0.01)],
    build: (v) => ({ n1: String(v.n1), m1: String(v.m1), s1: String(v.s1), n2: String(v.n2), m2: String(v.m2), s2: String(v.s2) }),
    compute: computeStudentsT,
  },
  welch_ttest: {
    testId: "welch_ttest",
    fields: [n("n1", "Group 1 n"), dec("m1", "Group 1 mean"), dec("s1", "Group 1 SD", 1, 0.01), n("n2", "Group 2 n"), dec("m2", "Group 2 mean"), dec("s2", "Group 2 SD", 1, 0.01)],
    build: (v) => ({ n1: String(v.n1), m1: String(v.m1), s1: String(v.s1), n2: String(v.n2), m2: String(v.m2), s2: String(v.s2) }),
    compute: computeWelchT,
  },
  paired_ttest: {
    testId: "paired_ttest",
    fields: [dec("dbar", "Mean difference (d̄)"), dec("sd", "SD of differences (s_d)", 1, 0.01), n("n", "Number of pairs (n)")],
    build: (v) => ({ dbar: String(v.dbar), sd: String(v.sd), n: String(v.n) }),
    compute: computePairedT,
  },
};

export function summarySpecFor(testId: string): SummaryTestDef | undefined {
  return SUMMARY_TESTS[testId];
}

function stepMarkdown(step: ProduceResult["steps"][number]): string {
  const parts = [`**Step ${step.num}: ${step.title}**`];
  if (step.subresult) parts.push(step.subresult);
  if (step.formula) parts.push(step.formula);
  return parts.join("\n\n");
}

/** Build an engine-shaped result (for the Output page) from a summary run. */
export function summaryToResult(
  testName: string,
  def: SummaryTestDef,
  values: Record<string, number>,
  solver: ProduceResult,
): AnalysisResult {
  const inputs = def.fields.map((f) => `${f.label}: ${values[f.key]}`).join(" · ");
  const blocks: Block[] = [
    { type: "info", content: `Computed from summary statistics (no dataset) — ${inputs}.` },
  ];
  if (solver.summary) {
    blocks.push({
      type: "table",
      title: "Results",
      columns: solver.summary.columns.map((c) => ({ name: c, type: "str" as const })),
      data: solver.summary.data,
    });
  }
  for (const step of solver.steps) {
    blocks.push({ type: "text", content: stepMarkdown(step) });
  }
  return {
    test_id: def.testId,
    title: `${testName} — summary input`,
    dataset_id: null,
    blocks,
    syntax: "",
    citations: [],
  };
}
