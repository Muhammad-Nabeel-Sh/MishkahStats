"""Wire-contract conformance tests (audit finding S2).

`shared/result.schema.json` is the single source of truth for the result
payload the engine sends to the frontend.  These tests run a battery of real
analyses through the same registry the API dispatches to, then validate every
returned payload against the JSON Schema with `jsonschema`.  If either side
drifts, the test fails loudly instead of the drift going unnoticed.
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

jsonschema = pytest.importorskip("jsonschema")

ENGINE_DIR = Path(__file__).resolve().parents[1]
SCHEMA_PATH = Path(__file__).resolve().parents[2] / "shared" / "result.schema.json"

RNG = np.random.default_rng(42)


def _categorical(n=120, p=0.5):
    return np.where(RNG.random(n) < p, "a", "b")


def _num(n=120, loc=0.0, scale=1.0):
    return RNG.normal(loc, scale, n)


CASES = {
    "one_sample_ttest": {
        "df": pd.DataFrame({"dv": _num()}),
        "params": {"dv": "dv", "mu": 0.0, "alpha": 0.05, "tails": "two"},
    },
    "independent_ttest": {
        "df": pd.DataFrame({
            "dv": np.r_[_num(60, 0.2), _num(60, 0.8)],
            "group": ["g1"] * 60 + ["g2"] * 60,
        }),
        "params": {"dv": "dv", "group": "group", "group1": "g1",
                   "group2": "g2", "alpha": 0.05, "tails": "two"},
    },
    "one_way_anova": {
        "df": pd.DataFrame({
            "dv": np.r_[_num(40, 0), _num(40, 0.5), _num(40, 1.0)],
            "group": ["g1"] * 40 + ["g2"] * 40 + ["g3"] * 40,
        }),
        "params": {"dv": "dv", "group": "group", "alpha": 0.05},
    },
    "kruskal_wallis": {
        "df": pd.DataFrame({
            "dv": np.r_[_num(40, 0), _num(40, 0.5), _num(40, 1.0)],
            "group": ["g1"] * 40 + ["g2"] * 40 + ["g3"] * 40,
        }),
        "params": {"dv": "dv", "group": "group", "alpha": 0.05},
    },
    "mann_whitney": {
        "df": pd.DataFrame({
            "dv": np.r_[_num(60, 0.2), _num(60, 0.8)],
            "group": ["g1"] * 60 + ["g2"] * 60,
        }),
        "params": {"dv": "dv", "group": "group", "group1": "g1",
                   "group2": "g2", "alpha": 0.05, "tails": "two"},
    },
    "pearson_correlation": {
        "df": pd.DataFrame({"x": _num(), "y": _num(scale=2)}),
        "params": {"x_col": "x", "y_col": "y", "alpha": 0.05},
    },
    "simple_linear_regression": {
        "df": pd.DataFrame({"y": _num(scale=2), "x": _num()}),
        "params": {"dv": "y", "predictor": "x", "alpha": 0.05},
    },
    "logistic_regression": {
        "df": pd.DataFrame({"y": _categorical(), "x": _num()}),
        "params": {"dv": "y", "predictor": "x", "alpha": 0.05},
    },
    "chi_square_2x2": {
        "df": pd.DataFrame({"a": _categorical(), "b": _categorical()}),
        "params": {"col1": "a", "col2": "b", "alpha": 0.05},
    },
    "cohens_kappa": {
        "df": pd.DataFrame({"a": _categorical(), "b": _categorical()}),
        "params": {"col1": "a", "col2": "b", "alpha": 0.05},
    },
    "shapiro_wilk": {
        "df": pd.DataFrame({"dv": _num()}),
        "params": {"dv": "dv", "alpha": 0.05},
    },
}


@pytest.fixture(scope="module")
def schema():
    raw = SCHEMA_PATH.read_text(encoding="utf-8")
    return json.loads(raw)


@pytest.fixture(scope="module")
def validator(schema):
    return jsonschema.Draft7Validator(schema)


def test_schema_file_is_reachable(schema):
    assert schema["title"] == "AnalysisResult"


@pytest.mark.parametrize("test_id", sorted(CASES))
def test_results_conform_to_wire_schema(test_id, validator):
    from analyzer import TEST_REGISTRY

    case = CASES[test_id]
    entry = TEST_REGISTRY[test_id]
    assert entry is not None, f"{test_id} not in TEST_REGISTRY"
    result = entry["run"](df=case["df"], dataset_id="contract", **case["params"])
    errors = sorted(validator.iter_errors(result), key=str)
    assert not errors, f"{test_id}: " + " | ".join(e.message for e in errors)


def test_error_results_also_conform(validator):
    # error_result() is the soft-fail path the API returns for bad inputs.
    from results import error_result

    for message in ("boom", "Unknown test id: nope", ""):
        errors = sorted(validator.iter_errors(error_result("x", message)), key=str)
        assert not errors, message or "<empty>"


# ── engine-authored step-by-step (frontend migration) ───────────────────────

_TWO_GROUP = pd.DataFrame({
    "dv": np.r_[_num(60, 0.2), _num(60, 0.8)],
    "group": ["g1"] * 60 + ["g2"] * 60,
})
_ANOVA = pd.DataFrame({
    "dv": np.r_[_num(40, 0.0), _num(40, 0.5), _num(40, 1.0)],
    "group": ["g1"] * 40 + ["g2"] * 40 + ["g3"] * 40,
})
_WIDE = pd.DataFrame({c: _num() for c in ("t1", "t2", "t3")})
_TWO_WAY = pd.DataFrame({
    "dv": _num(),
    "fa": ["x"] * 60 + ["y"] * 60,
    "fb": ["p", "q"] * 60,
})

STEPS_CASES = {
    # parametric (t-test family)
    "one_sample_ttest": (pd.DataFrame({"dv": _num()}), {"dv": "dv", "mu": 0.0}),
    "one_sample_z_test": (pd.DataFrame({"dv": _num()}), {"dv": "dv", "mu": 0.0, "sigma": 1.0}),
    "independent_ttest": (_TWO_GROUP, {"dv": "dv", "group": "group", "group1": "g1", "group2": "g2"}),
    "welch_ttest": (_TWO_GROUP, {"dv": "dv", "group": "group", "group1": "g1", "group2": "g2"}),
    "f_test_variances": (_TWO_GROUP, {"dv": "dv", "group": "group", "group1": "g1", "group2": "g2"}),
    "paired_ttest": (pd.DataFrame({"a": _num(), "b": _num()}), {"dv1": "a", "dv2": "b"}),
    # anova family
    "one_way_anova": (_ANOVA, {"dv": "dv", "group": "group"}),
    "welch_anova": (_ANOVA, {"dv": "dv", "group": "group"}),
    "kruskal_wallis": (_ANOVA, {"dv": "dv", "group": "group"}),
    "moods_median": (_ANOVA, {"dv": "dv", "group": "group"}),
    "jonckheere_terpstra": (_ANOVA, {"dv": "dv", "group": "group"}),
    "friedman": (_WIDE, {"variables": ["t1", "t2", "t3"]}),
    "repeated_measures_anova": (_WIDE, {"variables": ["t1", "t2", "t3"]}),
    "page_test": (_WIDE, {"variables": ["t1", "t2", "t3"]}),
    "two_way_anova": (_TWO_WAY, {"dv": "dv", "factor_a": "fa", "factor_b": "fb"}),
}

_BINARY2 = pd.DataFrame({
    "a": (RNG.random(80) < 0.5).astype(int),
    "b": (RNG.random(80) < 0.5).astype(int),
})
_BINARY3 = pd.DataFrame({
    "q1": (RNG.random(90) < 0.5).astype(int),
    "q2": (RNG.random(90) < 0.5).astype(int),
    "q3": (RNG.random(90) < 0.5).astype(int),
})
_STRATA = pd.DataFrame({
    "outcome": (RNG.random(120) < 0.4).astype(int),
    "exposure": (RNG.random(120) < 0.5).astype(int),
    "strata": np.repeat(["s1", "s2", "s3"], 40),
})

# nonparametric family
STEPS_CASES.update({
    "mann_whitney": (_TWO_GROUP, {"dv": "dv", "group": "group", "group1": "g1", "group2": "g2"}),
    "one_sample_wilcoxon": (pd.DataFrame({"dv": _num()}), {"dv": "dv", "mu": 0.0}),
    "sign_test_one_sample": (pd.DataFrame({"dv": _num()}), {"dv": "dv", "theta": 0.0}),
    "wilcoxon_paired": (pd.DataFrame({"a": _num(), "b": _num()}), {"dv1": "a", "dv2": "b"}),
    "sign_test_paired": (pd.DataFrame({"a": _num(), "b": _num()}), {"dv1": "a", "dv2": "b"}),
    "brunner_munzel": (_TWO_GROUP, {"dv": "dv", "group": "group", "group1": "g1", "group2": "g2"}),
    "two_sample_ks": (_TWO_GROUP, {"dv": "dv", "group": "group", "group1": "g1", "group2": "g2"}),
    "mann_kendall": (pd.DataFrame({"dv": _num()}), {"dv": "dv"}),
    "permutation_test": (_TWO_GROUP, {"dv": "dv", "group": "group", "group1": "g1",
                                      "group2": "g2", "n_perm": 199}),
    "runs_test": (pd.DataFrame({"dv": _num()}), {"dv": "dv"}),
    "mcnemar_test": (_BINARY2, {"col1": "a", "col2": "b"}),
    "cochrans_q": (_BINARY3, {"variables": ["q1", "q2", "q3"]}),
    "cmh_test": (_STRATA, {"outcome": "outcome", "exposure": "exposure", "strata": "strata"}),
})

# regression family
_x = _num()
_REG_NUM = pd.DataFrame({"x": _x, "x2": _num(), "y": _num(scale=2)})
_REG_LOGIT = pd.DataFrame({
    "x": _x,
    "y": (RNG.random(len(_x)) < 1 / (1 + np.exp(-_x))).astype(int),
})
_REG_COUNT = pd.DataFrame({
    "x": _x,
    "y": RNG.poisson(np.exp(0.5 + 0.4 * (_x - _x.mean()))).astype(float),
})
_REG_ORD = pd.DataFrame({
    "x": _x,
    "y": np.clip(np.digitize(_x + RNG.normal(0, 1, len(_x)), [-0.5, 0.5]), 0, 2),
})

STEPS_CASES.update({
    "pearson_correlation": (_REG_NUM, {"x_col": "x", "y_col": "y"}),
    "spearman_correlation": (_REG_NUM, {"x_col": "x", "y_col": "y"}),
    "kendall_tau_b": (_REG_NUM, {"x_col": "x", "y_col": "y"}),
    "point_biserial": (_TWO_GROUP, {"dv": "dv", "group": "group"}),
    "logistic_regression": (_REG_LOGIT, {"dv": "y", "predictor": "x"}),
    "simple_linear_regression": (_REG_NUM, {"dv": "y", "predictor": "x"}),
    "multiple_linear_regression": (_REG_NUM, {"dv": "y", "predictors": ["x", "x2"]}),
    "multinomial_logistic": (_REG_ORD, {"dv": "y", "predictor": "x"}),
    "ordinal_logistic": (_REG_ORD, {"dv": "y", "predictor": "x"}),
    "poisson_regression": (_REG_COUNT, {"dv": "y", "predictor": "x"}),
    "negative_binomial_regression": (_REG_COUNT, {"dv": "y", "predictor": "x"}),
})

# categorical family
_BIN1 = pd.DataFrame({"y": (RNG.random(120) < 0.4).astype(int).astype(str)})
_CAT2 = pd.DataFrame({
    "a": (RNG.random(120) < 0.5).astype(int).astype(str),
    "b": (RNG.random(120) < 0.5).astype(int).astype(str),
})
_CAT3 = pd.DataFrame({
    "r": RNG.choice(["a", "b", "c"], 150),
    "c": RNG.choice(["x", "y", "z"], 150),
})
_GOF = pd.DataFrame({"g": RNG.choice(["a", "b", "c"], 150)})
_POIS = pd.DataFrame({"k": RNG.poisson(3.0, 150)})
_PROP = pd.DataFrame({
    "y": (RNG.random(120) < 0.5).astype(int).astype(str),
    "grp": ["g1"] * 60 + ["g2"] * 60,
})

STEPS_CASES.update({
    "one_sample_proportion": (_BIN1, {"dv": "y", "success": "1", "p0": 0.5}),
    "binomial_test": (_BIN1, {"dv": "y", "success": "1", "p0": 0.5}),
    "chi_square_gof": (_GOF, {"dv": "g"}),
    "multinomial_test": (_GOF, {"dv": "g"}),
    "poisson_gof": (_POIS, {"dv": "k"}),
    "chi_square_2x2": (_CAT2, {"col1": "a", "col2": "b"}),
    "chi_square_independence": (_CAT3, {"col1": "r", "col2": "c"}),
    "fisher_exact_test": (_CAT2, {"col1": "a", "col2": "b"}),
    "barnard_exact_test": (_CAT2, {"col1": "a", "col2": "b"}),
    "boschloo_exact_test": (_CAT2, {"col1": "a", "col2": "b"}),
    "two_sample_proportion": (_PROP, {"dv": "y", "group": "grp", "success": "1",
                                      "group1": "g1", "group2": "g2"}),
    "g_test_gof": (_GOF, {"dv": "g"}),
    "stuart_maxwell": (_CAT3, {"col1": "r", "col2": "c"}),
    "likelihood_ratio": (_CAT2, {"col1": "a", "col2": "b"}),
})


@pytest.mark.parametrize("test_id", sorted(STEPS_CASES))
def test_results_carry_engine_steps(test_id, validator):
    from analyzer import TEST_REGISTRY

    df, params = STEPS_CASES[test_id]
    result = TEST_REGISTRY[test_id]["run"](df=df, dataset_id="contract", **params)
    assert result["steps"], f"{test_id} should carry engine-authored steps"
    for i, s in enumerate(result["steps"], start=1):
        assert s["num"] == i
        assert s["title"]
    errors = sorted(validator.iter_errors(result), key=str)
    assert not errors, f"{test_id}: " + " | ".join(e.message for e in errors)