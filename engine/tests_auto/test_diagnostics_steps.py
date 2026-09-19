"""Engine-authored step coverage for the assumptions-diagnostics family
(`engine/tests/diagnostics.py`). Mirrors `test_steps_families.py`.
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

jsonschema = pytest.importorskip("jsonschema")

SCHEMA_PATH = Path(__file__).resolve().parents[2] / "shared" / "result.schema.json"
RNG = np.random.default_rng(23)
_N = 120

_DF = pd.DataFrame({
    "dv": RNG.normal(0.0, 1.0, _N) + np.arange(_N) * 0.05,
    "group": ["a"] * 60 + ["b"] * 60,
    "x1": RNG.normal(0.0, 1.0, _N),
    "x2": RNG.normal(0.0, 1.0, _N),
})
_ONE = {"dv": "dv"}
_PRED = {"dv": "dv", "predictor": "x1"}
_TWO_PRED = {"predictors": ["x1", "x2"]}
_TWO_VAR = {"variables": ["x1", "x2"]}

CASES = {
    # normality
    "shapiro_wilk": _ONE,
    "ks_normality": _ONE,
    "anderson_darling": _ONE,
    "jarque_bera": _ONE,
    "dagostino": _ONE,
    # homogeneity of variance
    "levene_test": {"dv": "dv", "group": "group"},
    "bartlett_test": {"dv": "dv", "group": "group"},
    "fligner_killeen": {"dv": "dv", "group": "group"},
    "brown_forsythe": {"dv": "dv", "group": "group"},
    "cochran_c": {"dv": "dv", "group": "group"},
    # regression residuals
    "rainbow_test": _PRED,
    "durbin_watson": _PRED,
    "chow_test": {"dv": "dv", "predictor": "x1", "break_frac": 0.5},
    # outliers
    "grubbs": _ONE,
    "rosner": {"dv": "dv", "max_outliers": 3},
    "iqr_outliers": _ONE,
    # multicollinearity
    "vif": _TWO_PRED,
    "condition_index": _TWO_PRED,
    "tolerance": _TWO_PRED,
    # variance & sphericity
    "mahalanobis": _TWO_VAR,
    "mardia": _TWO_VAR,
    "bartlett_sphericity": _TWO_VAR,
    "chi2_variance": {"dv": "dv", "sigma0": 1.0},
    # time series / randomness
    "ljung_box": {"dv": "dv", "lags": 5},
    "von_neumann": _ONE,
    "kpss": _ONE,
    "adf": _ONE,
    "pettitt": _ONE,
    "transformation_explorer": _ONE,
}


@pytest.fixture(scope="module")
def validator():
    return jsonschema.Draft7Validator(json.loads(SCHEMA_PATH.read_text(encoding="utf-8")))


@pytest.mark.parametrize("test_id", sorted(CASES))
def test_diagnostics_results_carry_steps(test_id, validator):
    from analyzer import TEST_REGISTRY

    result = TEST_REGISTRY[test_id]["run"](df=_DF, dataset_id="contract", **CASES[test_id])
    assert result["steps"], f"{test_id} should carry engine-authored steps"
    for i, s in enumerate(result["steps"], start=1):
        assert s["num"] == i
        assert s["title"]
    errors = sorted(validator.iter_errors(result), key=str)
    assert not errors, f"{test_id}: " + " | ".join(e.message for e in errors)
