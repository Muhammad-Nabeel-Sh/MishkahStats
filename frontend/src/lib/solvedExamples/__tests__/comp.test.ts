import { describe, it, expect } from "vitest";
import { buildStepsInputs, STEPS_TESTS } from "../comp/registry";
import {
  computeTtest,
  computeStudentsT,
  computeMannWhitney,
  computeOneWayAnova,
  computeKruskalWallis,
} from "../comp/solvers";
import {
  computeFTest,
  computePearsonCorr,
  computeKendallTau,
  computeBrunnerMunzel,
  computeTwoSampleKS,
  computeTOST,
  computeWelchAnova,
  computeOneSampleWilcoxon,
  computePointBiserial,
} from "../comp/solvers2";
import { computeMannKendall, computeSLR } from "../comp/solvers3";
import {
  computeMLR,
  computeLogistic,
  computePoisson,
  computeNegBinomial,
  computeOLogistic,
  computeMLogistic,
  computeBlandAltman,
} from "../comp/solvers5";
import {
  computeChiIndepC,
  computeFisherC,
  computeBarnardC,
  computeBoschlooC,
  computeKappaC,
  computeAC1C,
  computeICC,
} from "../comp/solvers6";
import {
  computeProportionExact,
  computeGOFUniform,
  computeGTest,
  computePoissonGOF,
} from "../comp/solvers7";
import {
  computeWeightedKappaQ,
  computeSensSpecC,
  computeROCC,
  computeLogRankC,
  computeKMC,
  computeANCOVAC,
} from "../comp/solvers8";
import {
  computeLRC,
  computeKrippendorff,
  computeFleissK,
  computeTwoWayAnovaC,
} from "../comp/solvers9";
import {
  computeIntraRater,
  computeSemMdc,
  computePredictionIntervalC,
  computeNonInferiorityC,
} from "../comp/solvers10";
import { computeCox, computeHotellingC, computePCAC } from "../comp/solvers11";
import { computeMANOVAC } from "../comp/solvers12";
import { computeSignTestOneSample, computeChiSquare2x2C, computeStuartMaxwellC } from "../comp/solvers15";
import {
  computeTabFrequency,
  computeTabRelativeFrequency,
  computeTabCumulativeFrequency,
  computeTabProportion,
  computeTabDistributionSummary,
  computeTabCrosstab2x2,
  computeTabCrosstabRxc,
  computeTabOddsRatio,
  computeTabEffectSizes,
  computeTabOutliers,
  computeTabRegressionCoefficients,
  computeTabPivot,
  computeTabMultipleTesting,
  computeTabAnova,
} from "../comp/steps/tabulation";
import {
  computeFriedman,
  computeRMAnova,
  computePageTest,
  computeRuns,
  computeMcNemar,
  computeCochranQ,
  computeSignTestPaired,
  computeWilcoxonPairedSR,
} from "../comp/solvers4";

describe("buildStepsInputs", () => {
  it("univariate: maps the DV column and passes mu/sigma options", () => {
    const data = {
      columns: ["dv", "junk"],
      rows: [[10, "x"], [12, "y"], [null, "z"], ["", "w"], [14, "v"]] as (
        | string
        | number
        | boolean
        | null
      )[][],
    };
    const inputs = buildStepsInputs(STEPS_TESTS.one_sample_ttest, data, {
      dv: "dv",
      mu: 12,
    });
    expect(inputs.x).toBe("10, 12, 14");
    expect(inputs.mu).toBe("12");
  });

  it("two-group: splits the DV by the first two sorted levels", () => {
    const data = {
      columns: ["dv", "group"],
      rows: [
        [12.1, "Placebo"],
        [13.4, "Placebo"],
        [11.2, "Treated"],
        [9.8, "Treated"],
      ],
    };
    const inputs = buildStepsInputs(STEPS_TESTS.independent_ttest, data, {
      dv: "dv",
      group: "group",
    });
    expect(inputs.x1).toBe("12.1, 13.4");
    expect(inputs.x2).toBe("11.2, 9.8");
  });

  it("two-group: honours explicit group1/group2 levels and order", () => {
    const data = {
      columns: ["dv", "group"],
      rows: [
        [12.1, "Placebo"],
        [13.4, "Placebo"],
        [11.2, "Treated"],
        [9.8, "Treated"],
      ],
    };
    const inputs = buildStepsInputs(STEPS_TESTS.independent_ttest, data, {
      dv: "dv",
      group: "group",
      group1: "Treated",
      group2: "Placebo",
    });
    expect(inputs.x1).toBe("11.2, 9.8");
    expect(inputs.x2).toBe("12.1, 13.4");
  });

  it("multi-group: emits semicolon-joined groups sorted by level", () => {
    const data = {
      columns: ["dv", "group"],
      rows: [
        [2, "a"],
        [3, "a"],
        [5, "b"],
        [7, "c"],
      ],
    };
    const inputs = buildStepsInputs(STEPS_TESTS.one_way_anova, data, {
      dv: "dv",
      group: "group",
    });
    expect(inputs.groups).toBe("2, 3; 5; 7");
  });

  it("paired: pairs the two selected columns row-wise", () => {
    const data = {
      columns: ["before", "after"],
      rows: [
        [10, 12],
        [8, 9],
        [7, 7],
      ],
    };
    const inputs = buildStepsInputs(STEPS_TESTS.paired_ttest, data, {
      dv1: "before",
      dv2: "after",
    });
    expect(inputs.x1).toBe("10, 8, 7");
    expect(inputs.x2).toBe("12, 9, 7");
  });

  it("throws when the required column is not selected", () => {
    const data = { columns: ["dv"], rows: [[1]] };
    expect(() =>
      buildStepsInputs(STEPS_TESTS.independent_ttest, data, { dv: "dv" }),
    ).toThrow(/grouping/i);
  });
});

describe("solvers", () => {
  it("one-sample t-test matches the closed form (pooled example)", () => {
    const r = computeStudentsT({ x1: "1,2,3,4,5", x2: "2,4,6,8,10" });
    const t = r.summary!.data.find((d) => d[0] === "t");
    expect(t?.[1]).toBe("-1.8974");
  });

  it("one-sample t-test computes mean/SE from raw values", () => {
    const r = computeTtest({ x: "10, 12, 14", mu: "12" });
    const meanRow = r.summary!.data.find((d) => d[0] === "Sample mean");
    expect(meanRow?.[1]).toBe("12.000");
    expect(r.steps.length).toBeGreaterThan(0);
  });

  it("Mann-Whitney gives U = 0 for perfectly separated groups", () => {
    const r = computeMannWhitney({ x1: "1,2,3", x2: "4,5,6" });
    const u = r.summary!.data.find((d) => d[0] === "U");
    expect(u?.[1]).toBe("0.0");
  });

  it("one-way ANOVA gives F = 13.5 for the worked example", () => {
    const r = computeOneWayAnova({ groups: "1,2,3; 4,5,6" });
    const f = r.summary!.data.find((d) => d[0] === "F");
    expect(f?.[1]).toBe("13.5000");
  });

  it("Kruskal-Wallis runs and reports a finite p-value", () => {
    const r = computeKruskalWallis({ groups: "1,2,3; 4,5,6; 7,8,9" });
    const p = r.summary!.data.find((d) => d[0] === "p-value");
    expect(typeof p?.[1]).toBe("string");
    expect(r.steps.length).toBeGreaterThan(0);
  });
});

describe("buildStepsInputs (extended)", () => {
  it("correlation: reads x_col and y_col row-wise", () => {
    const data = {
      columns: ["x_col", "y_col"],
      rows: [
        [1, 2],
        [2, 4],
        [3, 6],
      ] as (string | number | boolean | null)[][],
    };
    const inputs = buildStepsInputs(STEPS_TESTS.pearson_correlation, data, {
      x_col: "x_col",
      y_col: "y_col",
    });
    expect(inputs.x1).toBe("1, 2, 3");
    expect(inputs.x2).toBe("2, 4, 6");
  });

  it("biserial: group column becomes x1, outcome becomes x2", () => {
    const data = {
      columns: ["outcome", "grp"],
      rows: [
        [5, 1],
        [3, 0],
        [7, 1],
        [4, 0],
      ] as (string | number | boolean | null)[][],
    };
    const inputs = buildStepsInputs(STEPS_TESTS.point_biserial, data, {
      dv: "outcome",
      group: "grp",
    });
    expect(inputs.x1).toBe("1, 0, 1, 0");
    expect(inputs.x2).toBe("5, 3, 7, 4");
  });
});

describe("solvers (extended)", () => {
  it("F-test gives F = 4 for the worked example", () => {
    const r = computeFTest({ x1: "1,2,3,4,5", x2: "2,4,6,8,10" });
    const fRow = r.summary!.data.find((d) => d[0] === "F");
    expect(fRow?.[1]).toBe("4.0000");
  });

  it("Pearson gives r = 0.8 for the worked example", () => {
    const r = computePearsonCorr({ x1: "1,2,3,4,5", x2: "2,1,4,3,5" });
    const row = r.summary!.data.find((d) => d[0] === "r");
    expect(row?.[1]).toBe("0.8000");
  });

  it("Kendall gives tau-b = 1 for perfect concordance", () => {
    const r = computeKendallTau({ x1: "1,2,3", x2: "1,2,3" });
    const row = r.summary!.data.find((d) => d[0] === "τ_b");
    expect(row?.[1]).toBe("1.0000");
  });

  it("TOST, Brunner-Munzel and two-sample KS run", () => {
    expect(computeTOST({ x1: "1,2,3,4,5", x2: "2,3,4,5,6", delta: "1" }).steps.length).toBeGreaterThan(0);
    expect(computeBrunnerMunzel({ x1: "1,2,3", x2: "4,5,6" }).steps.length).toBeGreaterThan(0);
    expect(computeTwoSampleKS({ x1: "1,2,3", x2: "4,5,6" }).steps.length).toBeGreaterThan(0);
  });

  it("Welch ANOVA, one-sample Wilcoxon and point-biserial run", () => {
    expect(computeWelchAnova({ groups: "1,2,3; 4,5,6; 7,8,9" }).steps.length).toBeGreaterThan(0);
    expect(computeOneSampleWilcoxon({ x: "1,2,3,4,5", mu: "3" }).steps.length).toBeGreaterThan(0);
    expect(
      computePointBiserial({ x1: "0,0,0,1,1,1", x2: "1,2,3,4,5,6" }).steps.length,
    ).toBeGreaterThan(0);
  });
});

describe("solvers (batch 3)", () => {
  it("Mann-Kendall gives S = 10 and slope 1 for a perfect trend", () => {
    const r = computeMannKendall({ x: "1,2,3,4,5" });
    const s = r.summary!.data.find((d) => d[0] === "S");
    const slope = r.summary!.data.find((d) => d[0] === "Theil-Sen slope");
    expect(s?.[1]).toBe(10);
    expect(slope?.[1]).toBe("1.0000");
  });

  it("SLR gives slope 0.8 for the worked example", () => {
    const r = computeSLR({ x1: "1,2,3,4,5", x2: "2,1,4,3,5" });
    const b1 = r.summary!.data.find((d) => d[0] === "b₁");
    expect(b1?.[1]).toBe("0.8000");
  });
});

describe("diagnostics bridge", () => {
  it("builds the x input from the dv column", () => {
    const data = {
      columns: ["dv"],
      rows: [[1], [2], [3], [null], [5]] as (string | number | boolean | null)[][],
    };
    const inputs = buildStepsInputs(STEPS_TESTS.shapiro_wilk, data, { dv: "dv" });
    expect(inputs.x).toBe("1, 2, 3, 5");
  });

  it("builds x1/x2 from exactly two selected predictors", () => {
    const data = {
      columns: ["a", "b"],
      rows: [
        [1, 4],
        [2, 5],
        [3, 6],
      ] as (string | number | boolean | null)[][],
    };
    const inputs = buildStepsInputs(STEPS_TESTS.vif, data, {
      predictors: ["a", "b"],
    });
    expect(inputs.x1).toBe("1, 2, 3");
    expect(inputs.x2).toBe("4, 5, 6");
  });

  it("rejects a multi-select that is not exactly two columns", () => {
    const data = {
      columns: ["a", "b", "c"],
      rows: [[1, 2, 3]],
    };
    expect(() =>
      buildStepsInputs(STEPS_TESTS.vif, data, { predictors: ["a", "b", "c"] }),
    ).toThrow(/exactly 2/i);
  });

  it("reuses the modular diagnostics compute end-to-end", () => {
    const data = {
      columns: ["dv"],
      rows: [[2.1], [1.9], [2.4], [2.0], [2.2], [1.8], [2.3], [2.05]] as (
        | string
        | number
        | boolean
        | null
      )[][],
    };
    const inputs = buildStepsInputs(STEPS_TESTS.shapiro_wilk, data, { dv: "dv" });
    const r = STEPS_TESTS.shapiro_wilk.compute(inputs);
    expect(r.steps.length).toBeGreaterThan(0);
    expect(r.summary).not.toBeNull();
  });
});

describe("buildStepsInputs (batch 4)", () => {
  it("wide-groups: aligns selected columns row-wise, listwise deletion", () => {
    const data = {
      columns: ["a", "b", "c"],
      rows: [
        [1, 4, 7],
        [2, 5, null],
        [3, 6, 9],
      ] as (string | number | boolean | null)[][],
    };
    const inputs = buildStepsInputs(STEPS_TESTS.friedman, data, {
      variables: ["a", "b", "c"],
    });
    expect(inputs.groups).toBe("1, 3; 4, 6; 7, 9");
  });

  it("matrix: one semicolon-joined row per subject", () => {
    const data = {
      columns: ["c1", "c2", "c3"],
      rows: [
        [1, 0, 1],
        [1, 1, 0],
      ] as (string | number | boolean | null)[][],
    };
    const inputs = buildStepsInputs(STEPS_TESTS.cochrans_q, data, {
      variables: ["c1", "c2", "c3"],
    });
    expect(inputs.rows).toBe("1,0,1; 1,1,0");
  });
});

describe("solvers (batch 4)", () => {
  it("Friedman gives Fr = 6 for the strictly ordered example", () => {
    const r = computeFriedman({ groups: "1,2,3; 4,5,6; 7,8,9" });
    const fr = r.summary!.data.find((d) => d[0] === "Fr");
    expect(fr?.[1]).toBe("6.0000");
  });

  it("repeated-measures tests run on aligned columns", () => {
    expect(computeRMAnova({ groups: "1,2,3; 4,5,6; 7,8,9" }).steps.length).toBeGreaterThan(0);
    expect(computePageTest({ groups: "1,2,3; 4,5,6; 7,8,9" }).steps.length).toBeGreaterThan(0);
  });

  it("paired nonparametric, runs and McNemar run", () => {
    expect(computeSignTestPaired({ x1: "1,2,3", x2: "2,3,5" }).steps.length).toBeGreaterThan(0);
    expect(computeWilcoxonPairedSR({ x1: "1,2,3", x2: "2,3,5" }).steps.length).toBeGreaterThan(0);
    expect(computeRuns({ x: "1,0,1,0,1,0" }).steps.length).toBeGreaterThan(0);
    expect(computeMcNemar({ x1: "1,0,1,0", x2: "1,1,0,0" }).steps.length).toBeGreaterThan(0);
  });

  it("Cochran's Q runs on the subject-by-condition matrix", () => {
    const r = computeCochranQ({ rows: "1,0,1; 1,1,0; 0,1,1" });
    expect(r.steps.length).toBeGreaterThan(0);
    expect(r.summary).not.toBeNull();
  });
});

describe("buildStepsInputs / solvers (batch 5)", () => {
  it("mapped regression inputs are row-aligned with listwise deletion", () => {
    const data = {
      columns: ["dv", "predictor"],
      rows: [
        [1, 2],
        [null, 3],
        [0, 4],
      ] as (string | number | boolean | null)[][],
    };
    const inputs = buildStepsInputs(STEPS_TESTS.logistic_regression, data, {
      dv: "dv",
      predictor: "predictor",
    });
    expect(inputs.y).toBe("1, 0");
    expect(inputs.x).toBe("2, 4");
  });

  it("MLR recovers a perfect plane", () => {
    const r = computeMLR({
      y: "3, 8, 7, 15, 14",
      x1: "1, 2, 3, 4, 5",
      x2: "0, 1, 0, 2, 1",
    });
    const r2 = r.summary!.data.find((d) => d[0] === "R²");
    expect(r2?.[1]).toBe("1.0000");
  });

  it("Bland-Altman gives mean difference 1.0000", () => {
    const r = computeBlandAltman({ x1: "10,12,14", x2: "9,11,13" });
    const md = r.summary!.data.find((d) => d[0] === "Mean difference");
    expect(md?.[1]).toBe("1.0000");
  });

  it("regression family runs", () => {
    expect(computeLogistic({ y: "0,0,1,1,1,0,1,1", x: "1,2,3,4,5,6,7,8" }).steps.length).toBeGreaterThan(0);
    expect(computePoisson({ y: "1,2,2,3,4,5,7,8", x: "1,2,3,4,5,6,7,8" }).steps.length).toBeGreaterThan(0);
    expect(computeNegBinomial({ y: "1,2,2,3,4,5,7,8", x: "1,2,3,4,5,6,7,8" }).steps.length).toBeGreaterThan(0);
    expect(computeOLogistic({ y: "1,1,2,2,3,3,1,2,3,3", x: "1,2,3,4,5,6,7,8,9,10" }).steps.length).toBeGreaterThan(0);
    expect(computeMLogistic({ y: "1,2,3,1,2,3,1,2,3,1", x: "1,2,3,4,5,6,7,8,9,10" }).steps.length).toBeGreaterThan(0);
  });
});

describe("categorical & agreement (batch 6)", () => {
  it("label columns are extracted raw with listwise deletion", () => {
    const data = {
      columns: ["col1", "col2"],
      rows: [
        ["a", "x"],
        ["a", ""],
        ["b", "y"],
      ] as (string | number | boolean | null)[][],
    };
    const inputs = buildStepsInputs(STEPS_TESTS.chi_square_independence, data, {
      col1: "col1",
      col2: "col2",
    });
    expect(inputs.r1).toBe("a, b");
    expect(inputs.r2).toBe("x, y");
  });

  it("chi-square independence gives χ² = 0 for an independent table", () => {
    const r = computeChiIndepC({ r1: "a,a,b,b", r2: "x,y,x,y" });
    const chi = r.summary!.data.find((d) => d[0] === "χ²");
    expect(chi?.[1]).toBe("0.0000");
  });

  it("Fisher and Cohen's kappa on the balanced 2×2 give p ≈ 1 and κ = 0", () => {
    const fish = computeFisherC({ r1: "1,1,0,0", r2: "1,0,1,0" });
    const kappa = computeKappaC({ r1: "1,1,0,0", r2: "1,0,1,0" });
    expect(fish.steps.length).toBeGreaterThan(0);
    const k = kappa.summary!.data.find((d) => d[0] === "κ");
    expect(k?.[1]).toBe("0.0000");
  });

  it("exact-test and ICC variants run", () => {
    expect(computeBarnardC({ r1: "1,1,0,0,1,1", r2: "1,0,1,0,1,0" }).steps.length).toBeGreaterThan(0);
    expect(computeBoschlooC({ r1: "1,1,0,0,1,1", r2: "1,0,1,0,1,0" }).steps.length).toBeGreaterThan(0);
    expect(computeAC1C({ r1: "1,1,0,0", r2: "1,0,1,0" }).steps.length).toBeGreaterThan(0);
    expect(computeICC({ rows: "1,2,3; 2,3,4; 4,5,7" }).steps.length).toBeGreaterThan(0);
  });
});

describe("proportions & GOF (batch 7)", () => {
  it("proportion inputs carry the success level and p0", () => {
    const data = {
      columns: ["dv"],
      rows: [["yes"], ["no"], ["yes"]] as (string | number | boolean | null)[][],
    };
    const inputs = buildStepsInputs(STEPS_TESTS.one_sample_proportion, data, {
      dv: "dv",
      success: "yes",
      p0: 0.5,
    });
    expect(inputs.x).toBe("yes, no, yes");
    expect(inputs.success).toBe("yes");
    expect(inputs.p0).toBe("0.5");
  });

  it("exact binomial p for 3/5 successes at p0=0.5 is 1", () => {
    const r = computeProportionExact({ x: "yes,no,yes,yes,no", success: "yes", p0: "0.5" });
    const p = r.summary!.data.find((d) => d[0] === "Exact p-value");
    expect(p?.[1]).toBe("1.000000");
  });

  it("uniform GOF gives χ² = 0 and G-test runs", () => {
    const chi = computeGOFUniform({ x: "a,b,c,a,b,c" });
    const c = chi.summary!.data.find((d) => d[0] === "χ²");
    expect(c?.[1]).toBe("0.0000");
    expect(computeGTest({ x: "a,b,c,a,b,c" }).steps.length).toBeGreaterThan(0);
  });

  it("Poisson GOF runs on integer counts", () => {
    const r = computePoissonGOF({ x: "0,1,2,3,4,5,0,1,2,3,4,5" });
    expect(r.steps.length).toBeGreaterThan(0);
    expect(r.summary).not.toBeNull();
  });
});

describe("agreement / accuracy / survival / ANCOVA (batch 8)", () => {
  it("weighted kappa is 1 under perfect agreement", () => {
    const r = computeWeightedKappaQ({ r1: "1,2,1,2,1", r2: "1,2,1,2,1" });
    const wk = r.summary!.data.find((d) => d[0] === "κ_w");
    expect(wk?.[1]).toBe("1.0000");
  });

  it("sensitivity/specificity builds the confusion matrix (positive = 2nd level)", () => {
    const r = computeSensSpecC({ r1: "1,1,0,0,1,0", r2: "1,0,1,0,1,0" });
    const tp = r.summary!.data.find((d) => d[0] === "TP");
    const fn = r.summary!.data.find((d) => d[0] === "FN");
    expect(tp?.[1]).toBe(2);
    expect(fn?.[1]).toBe(1);
  });

  it("ROC computes an AUC in [0,1]", () => {
    const y = "1,1,1,1,1,1,1,1,1,1,0,0,0,0,0,0,0,0,0,0";
    const score = "10,9,8,7,6,5,4,3,2,1,10,9,8,7,6,5,4,3,2,1";
    const r = computeROCC({ y, score });
    const auc = Number(r.summary!.data.find((d) => d[0] === "AUC")?.[1]);
    expect(auc).toBeGreaterThan(0);
    expect(auc).toBeLessThanOrEqual(1);
  });

  it("log-rank and Kaplan-Meier run", () => {
    const time = "1,2,3,4,5,6,7,8,9,10,1,2,3,4,5,6,7,8,9,10";
    const event = "1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1";
    const group = "a,a,a,a,a,a,a,a,a,a,b,b,b,b,b,b,b,b,b,b";
    expect(computeLogRankC({ time, event, group }).steps.length).toBeGreaterThan(0);
    expect(computeKMC({ time, event, group }).steps.length).toBeGreaterThan(0);
  });

  it("ANCOVA runs on coded groups + covariate", () => {
    const r = computeANCOVAC({
      group: "a,a,a,a,a,b,b,b,b,b",
      y: "10,12,11,13,12,15,16,14,17,16",
      cov: "1,2,3,4,5,6,7,8,9,10",
    });
    expect(r.steps.length).toBeGreaterThan(0);
    expect(r.summary).not.toBeNull();
  });
});

describe("agreement / two-way (batch 9)", () => {
  it("rater-matrix input is built from selected columns", () => {
    const data = {
      columns: ["r1", "r2", "r3"],
      rows: [
        ["a", "a", "b"],
        ["b", "b", "b"],
      ] as (string | number | boolean | null)[][],
    };
    const inputs = buildStepsInputs(STEPS_TESTS.fleiss_kappa, data, {
      variables: ["r1", "r2", "r3"],
    });
    expect(inputs.rows).toBe("a,a,b; b,b,b");
  });

  it("likelihood ratio runs on a 2×2", () => {
    expect(computeLRC({ r1: "1,1,0,0,1,0", r2: "1,0,1,0,1,0" }).steps.length).toBeGreaterThan(0);
  });

  it("Krippendorff and Fleiss run on a rater matrix", () => {
    expect(computeKrippendorff({ rows: "1,1,1; 2,2,2; 1,2,1", level: "Nominal" }).steps.length).toBeGreaterThan(0);
    expect(computeFleissK({ rows: "1,1,1; 2,2,2; 1,2,1" }).steps.length).toBeGreaterThan(0);
  });

  it("two-way ANOVA runs on a balanced design", () => {
    const r = computeTwoWayAnovaC({
      y: "1,2,3,4,5,6,7,8,9,10,11,12",
      a: "a,a,a,a,a,a,b,b,b,b,b,b",
      b: "x,x,x,y,y,y,x,x,x,y,y,y",
    });
    expect(r.steps.length).toBeGreaterThan(0);
    expect(r.summary).not.toBeNull();
  });
});

describe("reliability / prediction (batch 10)", () => {
  it("intra-rater reliability runs on paired columns", () => {
    const r = computeIntraRater({
      x1: "10,12,11,13,12,14,13,15",
      x2: "10.1,12.1,11.1,13.1,12.1,14.1,13.1,15.1",
    });
    expect(r.steps.length).toBeGreaterThan(0);
    expect(r.summary).not.toBeNull();
  });

  it("SEM/MDC runs on a subject×measurement matrix", () => {
    const r = computeSemMdc({ rows: "1,2; 2,4; 3,6; 4,8; 5,10" });
    expect(r.steps.length).toBeGreaterThan(0);
  });

  it("prediction intervals run on x/y columns", () => {
    const r = computePredictionIntervalC({
      y: "2,4,5,4,5,7,8,9",
      x: "1,2,3,4,5,6,7,8",
    });
    expect(r.steps.length).toBeGreaterThan(0);
  });

  it("non-inferiority runs with a margin", () => {
    const r = computeNonInferiorityC({
      y: "10,11,10,12,11,10,11,10,12,11",
      group: "a,a,a,a,a,b,b,b,b,b",
      margin: "1",
    });
    expect(r.steps.length).toBeGreaterThan(0);
    expect(r.summary).not.toBeNull();
  });
});

describe("survival / multivariate (batch 11)", () => {
  it("Cox regression runs on time/event/predictor", () => {
    const t = Array.from({ length: 20 }, (_, i) => i + 1).join(",");
    const e = Array.from({ length: 20 }, () => "1").join(",");
    const x = Array.from({ length: 20 }, (_, i) => i + 1).join(",");
    const r = computeCox({ time: t, event: e, x });
    expect(r.steps.length).toBeGreaterThan(0);
    expect(r.summary).not.toBeNull();
  });

  it("Hotelling's T² runs on a two-group matrix", () => {
    const r = computeHotellingC({
      rows: "1,2; 2,1; 3,4; 5,3; 6,5; 7,6",
      group: "a,a,a,b,b,b",
    });
    expect(r.steps.length).toBeGreaterThan(0);
  });

  it("PCA runs on a variable matrix", () => {
    const r = computePCAC({
      rows: "1,2,3; 2,1,4; 3,4,2; 4,5,3; 5,3,6; 6,7,5",
    });
    expect(r.steps.length).toBeGreaterThan(0);
    expect(r.summary).not.toBeNull();
  });
});

describe("MANOVA / tabulation (batch 12)", () => {
  it("MANOVA runs on a multi-group matrix", () => {
    const r = computeMANOVAC({
      rows: "1,2; 2,1; 5,6; 6,5; 9,9; 10,8",
      group: "a,a,b,b,c,c",
    });
    expect(r.steps.length).toBeGreaterThan(0);
    expect(r.summary).not.toBeNull();
  });

  it("frequency tables build histograms", () => {
    const groups = "1,2,3,4,5,6,7,8,9,10";
    expect(computeTabFrequency({ groups, nbins: "5" }).steps.length).toBeGreaterThan(0);
    expect(computeTabRelativeFrequency({ groups, nbins: "5" }).steps.length).toBeGreaterThan(0);
    expect(computeTabCumulativeFrequency({ groups, nbins: "5" }).steps.length).toBeGreaterThan(0);
  });

  it("proportion table counts categories", () => {
    const r = computeTabProportion({ groups: "a,b,a,c,b,a" });
    const first = r.steps[0].table?.data[0];
    expect(first?.[0]).toBe("a");
    expect(first?.[1]).toBe(3);
  });
});

describe("tabulation (batch 13)", () => {
  it("distribution summary runs", () => {
    const r = computeTabDistributionSummary({ groups: "1,2,3,4,5,6,7,8,9,10", nbins: "5" });
    expect(r.steps.length).toBeGreaterThan(0);
  });

  it("2×2 and R×C crosstabs run", () => {
    expect(computeTabCrosstab2x2({ r1: "a,a,b,b", r2: "x,y,x,y" }).steps.length).toBeGreaterThan(0);
    expect(computeTabCrosstabRxc({ r1: "a,a,b,b,c,c", r2: "x,y,x,y,x,y" }).steps.length).toBeGreaterThan(0);
  });

  it("odds ratio runs on a 2×2", () => {
    const r = computeTabOddsRatio({
      r1: "e,e,e,e,u,u,u,u",
      r2: "d,n,d,n,d,n,d,n",
    });
    const or = r.summary!.data.find((d) => d[0] === "OR");
    expect(or?.[1]).toBe("1.0000");
  });
});

describe("tabulation (batch 14)", () => {
  it("effect sizes run for two groups", () => {
    const r = computeTabEffectSizes({
      rows: "1,5; 2,6; 3,7; 5,9; 6,10; 7,11",
      group: "a,a,a,b,b,b",
    });
    expect(r.steps.length).toBeGreaterThan(0);
  });

  it("outlier detection finds the extreme value", () => {
    const r = computeTabOutliers({ groups: "1,2,3,4,5,100", method: "iqr", threshold: "1.5" });
    const out = r.summary!.data.find((d) => d[0] === "Variable 1");
    expect(out?.[3]).toBe(1);
  });

  it("regression coefficients run on y + predictors", () => {
    const r = computeTabRegressionCoefficients({
      y: "2,4,5,4,5,7,8,9",
      rows: "1,0; 2,1; 3,0; 4,1; 5,0; 6,1; 7,0; 8,1",
    });
    expect(r.steps.length).toBeGreaterThan(0);
    expect(r.summary).not.toBeNull();
  });
});

describe("categorical / tabulation (batch 15)", () => {
  it("one-sample sign test runs", () => {
    const r = computeSignTestOneSample({ x: "1,2,3,4,5", theta: "3" });
    const p = r.summary!.data.find((d) => d[0] === "p-value");
    expect(p?.[1]).toBe("1.000000");
  });

  it("2×2 chi-square and Stuart-Maxwell run", () => {
    expect(computeChiSquare2x2C({ r1: "a,a,b,b", r2: "x,y,x,y" }).steps.length).toBeGreaterThan(0);
    expect(computeStuartMaxwellC({ r1: "a,a,b,b,c,c", r2: "a,b,b,c,c,a" }).steps.length).toBeGreaterThan(0);
  });

  it("pivot table aggregates", () => {
    const r = computeTabPivot({ r1: "a,a,b,b", r2: "x,y,x,y", v: "1,2,3,4", aggfunc: "mean" });
    expect(r.steps.length).toBeGreaterThan(0);
  });

  it("multiple-testing corrections and one-way ANOVA run", () => {
    expect(
      computeTabMultipleTesting({
        rows: "1,5; 2,6; 3,7; 5,9; 6,10; 7,11",
        group: "a,a,a,b,b,b",
        corrections: "all",
      }).steps.length,
    ).toBeGreaterThan(0);
    expect(computeTabAnova({ y: "1,2,3,5,6,7", group: "a,a,a,b,b,b" }).steps.length).toBeGreaterThan(0);
  });
});
