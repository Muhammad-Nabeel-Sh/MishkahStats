"""Engine-authored step coverage for the agreement / survival / multivariate /
tabulation families (plus the parametric extras). Mirrors the checks in
`test_result_contract.py::test_results_carry_engine_steps` and validates every
payload against `shared/result.schema.json`.
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

jsonschema = pytest.importorskip("jsonschema")

SCHEMA_PATH = Path(__file__).resolve().parents[2] / "shared" / "result.schema.json"
RNG = np.random.default_rng(11)


def _num(n=120, loc=0.0, scale=1.0):
    return RNG.normal(loc, scale, n)


_NUM = pd.DataFrame({"x": _num(), "y": _num(scale=2), "z": _num(loc=0.5)})
_WIDE = pd.DataFrame({"t1": _num(), "t2": _num(), "t3": _num()})
_RATERS = pd.DataFrame({
    "r1": RNG.integers(1, 4, 120),
    "r2": RNG.integers(1, 4, 120),
    "r3": RNG.integers(1, 4, 120),
})
_CAT2 = pd.DataFrame({"a": RNG.random(120) < 0.5, "b": RNG.random(120) < 0.5})
_CAT3 = pd.DataFrame({
    "a": RNG.choice(["lo", "mid", "hi"], 120),
    "b": RNG.choice(["lo", "mid", "hi"], 120),
})
_ROC = pd.DataFrame({"dv": (RNG.random(120) < 0.5).astype(int), "score": _num()})
_TWG = pd.DataFrame({
    "dv": np.r_[_num(60, 0.2), _num(60, 0.8)],
    "group": ["g1"] * 60 + ["g2"] * 60,
})
_ANC = pd.DataFrame({
    "dv": _num(),
    "group": ["g1"] * 60 + ["g2"] * 60,
    "cov": _num(),
})
_SURV = pd.DataFrame({
    "time": RNG.exponential(10.0, 120),
    "event": (RNG.random(120) < 0.6).astype(int),
    "group": ["g1"] * 60 + ["g2"] * 60,
    "x": _num(),
})
_MV2 = pd.DataFrame({"y1": _num(), "y2": _num(), "g": ["a"] * 60 + ["b"] * 60})
_MV3 = pd.DataFrame({
    "y1": _num(),
    "y2": _num(),
    "g": ["a"] * 40 + ["b"] * 40 + ["c"] * 40,
})
_PIV = pd.DataFrame({
    "row": RNG.choice(["a", "b"], 120),
    "col": RNG.choice(["x", "y"], 120),
    "val": _num(),
})
_CATV = pd.DataFrame({"c": RNG.choice(["a", "b", "c"], 120)})
_ANOVA = pd.DataFrame({"dv": _num(), "g": ["a"] * 40 + ["b"] * 40 + ["c"] * 40})
_MT = pd.DataFrame({"v1": _num(), "v2": _num(), "g": ["a"] * 60 + ["b"] * 60})

CASES = {
    # agreement
    "cohens_kappa": (_CAT3, {"col1": "a", "col2": "b"}),
    "gwets_ac1": (_CAT3, {"col1": "a", "col2": "b"}),
    "weighted_kappa": (_CAT3, {"col1": "a", "col2": "b"}),
    "sensitivity_specificity": (_CAT2, {"col1": "a", "col2": "b"}),
    "roc_curve": (_ROC, {"dv": "dv", "score": "score"}),
    "bland_altman": (_NUM, {"col1": "x", "col2": "y"}),
    "intra_rater_reliability": (_NUM, {"col1": "x", "col2": "y"}),
    "icc": (_WIDE, {"variables": ["t1", "t2", "t3"]}),
    "sem_mdc": (_WIDE, {"variables": ["t1", "t2", "t3"]}),
    "krippendorff_alpha": (_RATERS, {"variables": ["r1", "r2", "r3"], "level": "Nominal"}),
    "fleiss_kappa": (_RATERS, {"variables": ["r1", "r2", "r3"]}),
    # survival
    "kaplan_meier": (_SURV, {"time_col": "time", "event_col": "event", "group": "group",
                             "group1": "g1", "group2": "g2"}),
    "log_rank": (_SURV, {"time_col": "time", "event_col": "event", "group": "group",
                         "group1": "g1", "group2": "g2"}),
    "cox_regression": (_SURV, {"time_col": "time", "event_col": "event", "predictor": "x"}),
    # multivariate
    "pca": (_NUM, {"variables": ["x", "y", "z"]}),
    "hotelling_t2": (_MV2, {"variables": ["y1", "y2"], "group": "g",
                            "group1": "a", "group2": "b"}),
    "manova": (_MV3, {"variables": ["y1", "y2"], "group": "g"}),
    "permutation_manova": (_MV3, {"variables": ["y1", "y2"], "group": "g", "n_perms": 99}),
    "cluster_analysis": (_NUM, {"variables": ["x", "y"], "k": 3}),
    # parametric extras
    "yuen_ttest": (_TWG, {"dv": "dv", "group": "group", "group1": "g1", "group2": "g2"}),
    "tost_equivalence": (_TWG, {"dv": "dv", "group": "group", "group1": "g1",
                                "group2": "g2", "delta": 1.0}),
    "ancova": (_ANC, {"dv": "dv", "group": "group", "covariate": "cov"}),
    "prediction_interval": (_NUM, {"dv": "y", "predictor": "x"}),
    "non_inferiority": (_TWG, {"dv": "dv", "group": "group", "group1": "g1",
                               "group2": "g2", "margin": 1.0}),
    # tabulation
    "tab_frequency": (_NUM, {"variables": ["x"], "nbins": 8}),
    "tab_relative_frequency": (_NUM, {"variables": ["x"], "nbins": 8}),
    "tab_cumulative_frequency": (_NUM, {"variables": ["x"], "nbins": 8}),
    "tab_distribution_summary": (_NUM, {"variables": ["x"], "nbins": 8}),
    "tab_proportion": (_CATV, {"variables": ["c"]}),
    "tab_pivot": (_PIV, {"row": "row", "column": "col", "values": "val", "aggfunc": "mean"}),
    "tab_crosstab_2x2": (_PIV, {"row": "row", "column": "col"}),
    "tab_crosstab_rxc": (_CAT3, {"row": "a", "column": "b"}),
    "tab_regression_coefficients": (_NUM, {"dependent": "y", "predictors": ["x", "z"]}),
    "tab_anova": (_ANOVA, {"dependent": "dv", "factor": "g"}),
    "tab_effect_sizes": (_ANOVA, {"group": "g", "variables": ["dv"]}),
    "tab_odds_ratio": (_CAT2, {"exposure": "a", "outcome": "b"}),
    "tab_outliers": (_NUM, {"variables": ["x"], "method": "iqr", "threshold": 1.5}),
    "tab_multiple_testing": (_MT, {"variables": ["v1", "v2"], "group": "g"}),
    # descriptive (Explore) tests now carry step-by-step too
    "explore_summary": (_NUM, {"variables": ["x", "y"]}),
    "explore_summary_by_group": (_TWG, {"variables": ["dv"], "group": "group"}),
}


@pytest.fixture(scope="module")
def validator():
    return jsonschema.Draft7Validator(json.loads(SCHEMA_PATH.read_text(encoding="utf-8")))


@pytest.mark.parametrize("test_id", sorted(CASES))
def test_remaining_family_results_carry_steps(test_id, validator):
    from analyzer import TEST_REGISTRY

    df, params = CASES[test_id]
    result = TEST_REGISTRY[test_id]["run"](df=df, dataset_id="contract", **params)
    assert result["steps"], f"{test_id} should carry engine-authored steps"
    for i, s in enumerate(result["steps"], start=1):
        assert s["num"] == i
        assert s["title"]
    errors = sorted(validator.iter_errors(result), key=str)
    assert not errors, f"{test_id}: " + " | ".join(e.message for e in errors)
