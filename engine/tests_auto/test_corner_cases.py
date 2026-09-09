"""Corner-case regression tests for the statistical engine.

These guard the production blockers in docs/audit_report.md §3.3: zero-variance
data (single-valued columns / groups) must never crash an analysis or leak
NaN/Inf into the JSON response. The same tests anchor upcoming statistical
correctness fixes (§2.x) so numeric changes stay regression-protected.
"""

import json

import numpy as np
import pandas as pd
import pytest

from results import _sanitize_nan
from tests.parametric import independent_ttest, one_sample_ttest
from tests.regression import point_biserial, simple_linear_regression
from tests.tabulation import tab_frequency


def _assert_json_safe(result: dict) -> None:
    """The analyze boundary sanitizes each result before JSON serialization."""
    json.dumps(_sanitize_nan(result))


def _assert_result(result: dict) -> dict:
    assert isinstance(result, dict)
    assert "blocks" in result and isinstance(result["blocks"], list)
    assert result["blocks"], "expected at least one output block"
    return result


# ── normal (sanity) cases ──────────────────────────────────────────────────


def test_independent_ttest_normal():
    rng = np.random.default_rng(7)
    df = pd.DataFrame({
        "dv": np.r_[rng.normal(0, 1, 50), rng.normal(1, 1, 50)],
        "group": ["A"] * 50 + ["B"] * 50,
    })
    res = _assert_result(independent_ttest(df, "test", "dv", "group", "A", "B"))
    _assert_json_safe(res)


@pytest.mark.parametrize("fn,kwargs", [
    (simple_linear_regression, dict(dv="y", predictor="x")),
    (tab_frequency, dict(variables=["dv"], nbins=10)),
])
def test_normal_smoke(fn, kwargs):
    rng = np.random.default_rng(3)
    n = 60
    df = pd.DataFrame({
        "x": rng.normal(0, 1, n),
        "y": 2 * rng.normal(0, 1, n) + rng.normal(0, 1, n),
        "dv": rng.normal(5, 2, n),
    })
    _assert_json_safe(_assert_result(fn(df.copy(), "test", **kwargs)))


# ── zero-variance corner cases ─────────────────────────────────────────────


def test_point_biserial_constant_dv():
    df = pd.DataFrame({
        "dv": [5.0] * 40,
        "group": ["A"] * 20 + ["B"] * 20,
    })
    res = _assert_result(point_biserial(df, "test", "dv", "group"))
    _assert_json_safe(res)
    assert any(b.get("type") == "warning" for b in res["blocks"])


def test_independent_ttest_constant_group():
    """One completely flat group must not crash ttest_ind / effect sizes."""
    df = pd.DataFrame({
        "dv": [0.0] * 20 + list(np.linspace(1, 10, 20)),
        "group": ["A"] * 20 + ["B"] * 20,
    })
    res = _assert_result(independent_ttest(df, "test", "dv", "group", "A", "B"))
    _assert_json_safe(res)


def test_one_sample_ttest_constant_data():
    df = pd.DataFrame({"dv": [3.0] * 25})
    res = _assert_result(one_sample_ttest(df, "test", "dv", mu=0.0))
    _assert_json_safe(res)


def test_simple_linear_constant_predictor():
    """Constant predictor makes OLS SS_x = 0; must not crash."""
    df = pd.DataFrame({
        "x": [1.0] * 30,
        "y": np.linspace(0, 9, 30),
    })
    res = _assert_result(simple_linear_regression(df, "test", "y", "x"))
    _assert_json_safe(res)


def test_simple_linear_constant_outcome():
    df = pd.DataFrame({
        "x": np.linspace(0, 9, 30),
        "y": [4.0] * 30,
    })
    res = _assert_result(simple_linear_regression(df, "test", "y", "x"))
    _assert_json_safe(res)


def test_sanitizer_removes_nan_inf():
    nasty = {
        "blocks": [
            {"type": "table", "data": [[float("nan"), float("inf"), -float("inf")]]},
            {"type": "figure", "plotly": {"a": {"b": np.array([np.nan, 1.0])}}},
        ]
    }
    cleaned = _sanitize_nan(nasty)
    assert cleaned["blocks"][0]["data"][0] == [None, None, None]
    assert cleaned["blocks"][1]["plotly"]["a"]["b"] == [None, 1.0]
    json.dumps(cleaned)  # must serialize