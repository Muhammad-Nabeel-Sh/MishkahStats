import { describe, it, expect } from "vitest";
import { readFileSync } from "node:fs";
import { SUMMARY_TESTS, summarySpecFor } from "../comp/summarySpecs";

const ALL_IDS = [
  "one_sample_ttest",
  "one_sample_z_test",
  "independent_ttest",
  "welch_ttest",
  "paired_ttest",
  "f_test_variances",
  "tost_equivalence",
  "non_inferiority",
  "one_way_anova",
  "welch_anova",
  "pearson_correlation",
  "one_sample_proportion",
  "binomial_test",
  "two_sample_proportion",
  "chi_square_gof",
  "multinomial_test",
  "sign_test_one_sample",
  "sign_test_paired",
  "chi2_variance",
  "chi_square_2x2",
  "chi_square_independence",
  "fisher_exact_test",
  "barnard_exact_test",
  "boschloo_exact_test",
  "likelihood_ratio",
  "mcnemar_test",
  "cohens_kappa",
  "weighted_kappa",
  "gwets_ac1",
  "sensitivity_specificity",
  "tab_crosstab_2x2",
  "tab_crosstab_rxc",
  "tab_odds_ratio",
  "tab_agreement",
  "bartlett_test",
  "cochran_c",
  "point_biserial",
  "bland_altman",
  "g_test_gof",
  "stuart_maxwell",
  "tab_diagnostic_accuracy",
  "cmh_test",
  "cochrans_q",
  "poisson_gof",
  "tab_anova",
  "tab_effect_sizes",
  "simple_linear_regression",
  "two_way_anova",
];

describe("summarySpecs", () => {
  it("matches the shared summary-tests manifest (engine capability)", () => {
    const manifest = JSON.parse(
      readFileSync(new URL("../../../../../shared/summary_tests.json", import.meta.url), "utf-8"),
    ) as string[];
    expect(Object.keys(SUMMARY_TESTS).sort()).toEqual(manifest.slice().sort());
  });

  it("exposes exactly the summary-capable tests", () => {
    expect(Object.keys(SUMMARY_TESTS).sort()).toEqual(ALL_IDS.slice().sort());
    for (const id of ALL_IDS) expect(summarySpecFor(id), id).toBeDefined();
    for (const id of ["kruskal_wallis", "wilcoxon_paired", "one_sample_wilcoxon", "mann_whitney"]) {
      expect(summarySpecFor(id), id).toBeUndefined();
    }
  });

  it("maps dialog fields to the engine's parameter names", () => {
    expect(summarySpecFor("one_sample_ttest")!.toEngineParams({ xbar: 10, s: 2, n: 25, mu: 9 })).toEqual({
      xbar: 10, s: 2, n: 25, mu0: 9,
    });
    expect(summarySpecFor("independent_ttest")!.toEngineParams({ n1: 20, m1: 5, s1: 1.5, n2: 22, m2: 6, s2: 1.8 })).toEqual({
      n1: 20, mean1: 5, s1: 1.5, n2: 22, mean2: 6, s2: 1.8,
    });
    expect(summarySpecFor("paired_ttest")!.toEngineParams({ dbar: 1, sd: 2, n: 25 })).toEqual({
      mean_diff: 1, sd_diff: 2, n: 25,
    });
    expect(summarySpecFor("one_sample_proportion")!.toEngineParams({ n: 40, k: 12, p0: 0.5 })).toEqual({
      n: 40, k: 12, p0: 0.5,
    });

    const gof = summarySpecFor("chi_square_gof")!;
    expect(gof.fields[0].kind).toBe("counts");
    expect(gof.toEngineParams({ counts: "10, 12, 8" })).toEqual({ counts: "10, 12, 8" });

    const table = summarySpecFor("fisher_exact_test")!;
    expect(table.fields[0].kind).toBe("table");
    expect(table.toEngineParams({ table: "20, 10; 15, 25" })).toEqual({ table: "20, 10; 15, 25" });

    const anova = summarySpecFor("one_way_anova")!;
    expect(anova.fields[0].kind).toBe("groups");
    expect(anova.toEngineParams({ groups: "20, 5, 1; 22, 6, 1.8" })).toEqual({ groups: "20, 5, 1; 22, 6, 1.8" });

    expect(summarySpecFor("pearson_correlation")!.toEngineParams({ r: 0.5, n: 40 })).toEqual({ r: 0.5, n: 40 });
    expect(summarySpecFor("sign_test_paired")!.toEngineParams({ n_pos: 20, n_neg: 12 })).toEqual({
      n_pos: 20, n_neg: 12,
    });
  });

  it("validates obvious bad inputs and flags synthetic notes", () => {
    const gof = summarySpecFor("chi_square_gof")!;
    expect(gof.validate?.({ counts: "10, 12, 8" })).toBeNull();
    expect(gof.validate?.({ counts: "10" })).toMatch(/at least 2/);
    expect(summarySpecFor("multinomial_test")!.validate?.({ counts: "1, 2" })).toMatch(/at least 3/);
    const prop = summarySpecFor("one_sample_proportion")!;
    expect(prop.validate?.({ n: 40, k: 12, p0: 0.5 })).toBeNull();
    expect(prop.validate?.({ n: 3, k: 1, p0: 0.5 })).toMatch(/at least 5/);
    expect(summarySpecFor("paired_ttest")!.note).toBeTruthy();
  });

  it("every summary variant maps its defaults to a valid engine payload", () => {
    for (const [id, def] of Object.entries(SUMMARY_TESTS)) {
      const values: Record<string, number | string> = {};
      for (const f of def.fields) values[f.key] = f.default;
      const payload = def.toEngineParams(values);
      expect(Object.keys(payload).length, id).toBeGreaterThan(0);
      for (const v of Object.values(payload)) {
        if (typeof v === "number") expect(Number.isFinite(v), id).toBe(true);
        else expect(typeof v, id).toBe("string");
      }
    }
  });
});
