import { describe, it, expect } from "vitest";
import { STEPS_TESTS, buildStepsInputs } from "../comp/registry";
import type { StepsTestDef, WindowData } from "../comp/registry";

// End-to-end wiring test: for one representative engine test per input mode,
// build the inputs from a synthetic dataset and run the solver — this is the
// "acceptance gate" that the registry, builder and solvers agree.

const seq = (n: number, f: (i: number) => number | string) =>
  Array.from({ length: n }, (_, i) => f(i));

const N = 16;

const ALL: Record<string, (number | string)[]> = {
  dv: seq(N, (i) => i + 1),
  grp: seq(N, (i) => (i % 2 === 0 ? "a" : "b")),
  grp3: seq(N, (i) => ["a", "b", "c"][i % 3]),
  x_col: seq(N, (i) => i + 1),
  y_col: seq(N, (i) => i + 1 + (i % 3)),
  outcome: seq(N, (i) => 5 + (i % 4)),
  grp01: seq(N, (i) => String(i % 2)),
  dv01: seq(N, (i) => String(i < N / 2 ? 0 : 1)),
  m1: seq(N, (i) => i + 1),
  m2: seq(N, (i) => i + 2),
  m3: seq(N, (i) => i + 3),
  b1: seq(N, (i) => String(i % 2)),
  b2: seq(N, (i) => String((i + 1) % 2)),
  b3: seq(N, (i) => String(i % 3 === 0 ? 1 : 0)),
  r1: seq(N, (i) => String((i % 3) + 1)),
  r2: seq(N, (i) => String(((i + 1) % 3) + 1)),
  r3: seq(N, (i) => String(((i + 2) % 3) + 1)),
  v1: seq(N, (i) => i + 1),
  v2: seq(N, (i) => (i % 2 === 0 ? i + 2 : i)),
  g2: seq(N, (i) => (i < N / 2 ? "a" : "b")),
  cat: seq(N, (i) => ["x", "y", "z"][i % 3]),
  y: seq(N, (i) => i + 1 + (i % 3)),
  x1: seq(N, (i) => i + 1),
  x2: seq(N, (i) => i % 2),
  predictor: seq(N, (i) => i + 1),
  p1: seq(N, (i) => i + 1),
  p2: seq(N, (i) => (i % 2 === 0 ? i + 2 : i)),
  time: seq(N, (i) => i + 1),
  event: seq(N, () => 1),
};

function windowFrom(names: string[]): WindowData {
  return {
    columns: names,
    rows: ALL[names[0]].map((_, i) => names.map((n) => ALL[n][i])),
  };
}

function run(id: string, names: string[], params: Record<string, unknown>) {
  const def = STEPS_TESTS[id] as StepsTestDef | undefined;
  expect(def, `missing STEPS_TESTS entry for ${id}`).toBeDefined();
  const inputs = buildStepsInputs(def!, windowFrom(names), params);
  const r = def!.compute(inputs);
  expect(Array.isArray(r.steps) && r.steps.length > 0, `${id} produced no steps`).toBe(true);
  return r;
}

describe("STEPS_TESTS registry guards", () => {
  it("is non-empty and every entry has a valid mode + compute", () => {
    const ids = Object.keys(STEPS_TESTS);
    expect(ids.length).toBeGreaterThan(100);
    const modes = new Set([
      "univ", "two-group", "multi-group", "paired", "correlation", "biserial",
      "wide-groups", "matrix", "matrix-labels", "matrix-group", "per-column",
      "per-column-labels", "y-predictors", "mapped", "diag",
    ]);
    for (const id of ids) {
      const def = STEPS_TESTS[id];
      expect(modes.has(def.mode), `${id} has unknown mode ${def.mode}`).toBe(true);
      expect(typeof def.compute, `${id} has no compute fn`).toBe("function");
    }
  });

  it("all keys are snake_case engine ids", () => {
    for (const id of Object.keys(STEPS_TESTS)) {
      expect(id, id).toMatch(/^[a-z][a-z0-9_]*$/);
    }
  });
});

describe("end-to-end pipeline per input mode", () => {
  it("univ", () => run("one_sample_ttest", ["dv"], { dv: "dv", mu: 0 }));
  it("two-group", () =>
    run("independent_ttest", ["dv", "grp"], { dv: "dv", group: "grp", group1: "a", group2: "b" }));
  it("multi-group", () => run("one_way_anova", ["dv", "grp3"], { dv: "dv", group: "grp3" }));
  it("paired", () => run("paired_ttest", ["dv", "y_col"], { dv1: "dv", dv2: "y_col" }));
  it("correlation", () =>
    run("pearson_correlation", ["x_col", "y_col"], { x_col: "x_col", y_col: "y_col" }));
  it("biserial", () => run("point_biserial", ["outcome", "grp01"], { dv: "outcome", group: "grp01" }));
  it("wide-groups", () => run("friedman", ["m1", "m2", "m3"], { variables: ["m1", "m2", "m3"] }));
  it("matrix", () => run("cochrans_q", ["b1", "b2", "b3"], { variables: ["b1", "b2", "b3"] }));
  it("matrix-labels", () =>
    run("fleiss_kappa", ["r1", "r2", "r3"], { variables: ["r1", "r2", "r3"] }));
  it("matrix-group", () =>
    run("hotelling_t2", ["v1", "v2", "g2"], { variables: ["v1", "v2"], group: "g2" }));
  it("per-column", () => run("tab_frequency", ["dv"], { variables: ["dv"], nbins: 5 }));
  it("per-column-labels", () => run("tab_proportion", ["cat"], { variables: ["cat"] }));
  it("y-predictors", () =>
    run("tab_regression_coefficients", ["y", "x1", "x2"], { dependent: "y", predictors: ["x1", "x2"] }));
  it("labelCols", () =>
    run("chi_square_independence", ["cat", "grp3"], { col1: "cat", col2: "grp3" }));
  it("mapped cols", () =>
    run("logistic_regression", ["dv01", "predictor"], { dv: "dv01", predictor: "predictor" }));
  it("mapped pairs", () => run("vif", ["p1", "p2"], { predictors: ["p1", "p2"] }));
  it("diag", () => run("shapiro_wilk", ["dv"], { dv: "dv" }));
  it("cox (time/event/predictor)", () =>
    run("cox_regression", ["time", "event", "predictor"], { time_col: "time", event_col: "event", predictor: "predictor" }));
});
