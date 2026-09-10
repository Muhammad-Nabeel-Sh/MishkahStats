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