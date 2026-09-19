// Summary-statistics variants for the Analyze dialog (MedCalc-style): a test can
// be run from summary inputs (mean/SD/n) instead of dataset columns. The run is
// delegated to the engine (`POST /api/solved-examples/compute`), which returns the
// step-by-step derivation; this module maps the dialog's fields to the engine's
// parameters and converts the engine response into an Output-page result.
import type { AnalysisResult, Block } from "../../result-contract";
import type { SolvedExampleResult, SolvedExampleStep } from "../../api";

export interface SummaryField {
  key: string;
  label: string;
  default: number;
  min?: number;
  step?: number;
}

export interface SummaryTestDef {
  testId: string;
  /** `test_id` understood by the engine's solved-examples endpoint. */
  engineTestId: string;
  fields: SummaryField[];
  /** Map the dialog's field values to the engine's parameter names. */
  toEngineParams: (values: Record<string, number>) => Record<string, number>;
}

const n = (key: string, label: string, def = 30): SummaryField => ({ key, label, default: def, min: 2, step: 1 });
const dec = (key: string, label: string, def = 0, min?: number): SummaryField => ({ key, label, default: def, min, step: 0.1 });

export const SUMMARY_TESTS: Record<string, SummaryTestDef> = {
  one_sample_ttest: {
    testId: "one_sample_ttest",
    engineTestId: "one_sample_ttest",
    fields: [dec("xbar", "Sample mean (x̄)"), dec("s", "Sample SD (s)", 1, 0.01), n("n", "Sample size (n)"), dec("mu", "Hypothesized mean (μ₀)")],
    toEngineParams: (v) => ({ xbar: v.xbar, s: v.s, n: v.n, mu0: v.mu }),
  },
  one_sample_z_test: {
    testId: "one_sample_z_test",
    engineTestId: "one_sample_ztest",
    fields: [dec("xbar", "Sample mean (x̄)"), n("n", "Sample size (n)"), dec("mu", "Population mean (μ₀)"), dec("sigma", "Known σ", 1, 0.0001)],
    toEngineParams: (v) => ({ xbar: v.xbar, n: v.n, mu0: v.mu, sigma: v.sigma }),
  },
  independent_ttest: {
    testId: "independent_ttest",
    engineTestId: "students_ttest",
    fields: [n("n1", "Group 1 n"), dec("m1", "Group 1 mean"), dec("s1", "Group 1 SD", 1, 0.01), n("n2", "Group 2 n"), dec("m2", "Group 2 mean"), dec("s2", "Group 2 SD", 1, 0.01)],
    toEngineParams: (v) => ({ n1: v.n1, mean1: v.m1, s1: v.s1, n2: v.n2, mean2: v.m2, s2: v.s2 }),
  },
  welch_ttest: {
    testId: "welch_ttest",
    engineTestId: "welch_ttest",
    fields: [n("n1", "Group 1 n"), dec("m1", "Group 1 mean"), dec("s1", "Group 1 SD", 1, 0.01), n("n2", "Group 2 n"), dec("m2", "Group 2 mean"), dec("s2", "Group 2 SD", 1, 0.01)],
    toEngineParams: (v) => ({ n1: v.n1, mean1: v.m1, s1: v.s1, n2: v.n2, mean2: v.m2, s2: v.s2 }),
  },
  paired_ttest: {
    testId: "paired_ttest",
    engineTestId: "paired_ttest",
    fields: [dec("dbar", "Mean difference (d̄)"), dec("sd", "SD of differences (s_d)", 1, 0.01), n("n", "Number of pairs (n)")],
    toEngineParams: (v) => ({ mean_diff: v.dbar, sd_diff: v.sd, n: v.n }),
  },
};

export function summarySpecFor(testId: string): SummaryTestDef | undefined {
  return SUMMARY_TESTS[testId];
}

function engineStepMarkdown(step: SolvedExampleStep): string {
  const parts: string[] = [];
  if (step.header) parts.push(`**${step.header}**`);
  if (step.subresult) parts.push(step.subresult);
  if (step.formula) parts.push(`$$${step.formula}$$`);
  return parts.join("\n\n");
}

/** Build an engine-shaped Output result from the engine's summary response. */
export function engineExampleToResult(
  testName: string,
  def: SummaryTestDef,
  values: Record<string, number>,
  engine: SolvedExampleResult,
): AnalysisResult {
  const inputs = def.fields.map((f) => `${f.label}: ${values[f.key]}`).join(" · ");
  const blocks: Block[] = [
    { type: "info", content: `Computed by the engine from summary statistics — ${inputs}.` },
  ];
  const metrics = engine.summary?.metrics ?? [];
  const vals = engine.summary?.values ?? [];
  if (metrics.length) {
    blocks.push({
      type: "table",
      title: "Results",
      columns: [
        { name: "Metric", type: "str" as const },
        { name: "Value", type: "str" as const },
      ],
      data: metrics.map((m, i) => [m, vals[i]]),
    });
  }
  for (let i = 0; i < (engine.tables ?? []).length; i++) {
    const t = engine.tables[i];
    blocks.push({
      type: "table",
      title: engine.tables.length === 1 ? "Details" : `Details ${i + 1}`,
      columns: t.columns.map((c) => ({ name: c, type: "str" as const })),
      data: t.data,
    });
  }
  for (const step of engine.steps ?? []) {
    blocks.push({ type: "text", content: engineStepMarkdown(step) });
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
