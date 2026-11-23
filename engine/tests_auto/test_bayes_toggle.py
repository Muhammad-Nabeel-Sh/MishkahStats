"""The Bayesian option on core tests (bayes_toggle.py) gives the Bayesian analysis's numbers."""

import numpy as np
import pandas as pd
import pytest

import r_bridge
from analyzer import TEST_REGISTRY, analyze
from datasets import DatasetManager

pytestmark = pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime not available")


def _bf(res):
    for b in res["blocks"]:
        for row in b.get("data") or []:
            if isinstance(row[0], str) and row[0].startswith("BF₁₀"):
                return float(row[1])
    raise AssertionError("no BF10 row")


def test_two_group_t_test_toggle_equals_the_bayesian_t_test(tmp_path):
    rng = np.random.default_rng(3)
    df = pd.DataFrame({"y": np.r_[rng.normal(0, 1, 25), rng.normal(0.8, 1, 30)], "g": ["a"] * 25 + ["b"] * 30})
    m = DatasetManager(data_dir=str(tmp_path / "d"))
    ds = m.register_dataframe(df, "t", {})
    res = analyze("independent_ttest", ds, {"dv": "y", "group": "g", "bayesian": True}, m)
    direct = TEST_REGISTRY["r_bayes_ttest"]["run"](
        df=pd.DataFrame({"x": df.y[df.g == "a"].reset_index(drop=True), "y": df.y[df.g == "b"].reset_index(drop=True)}),
        dataset_id=None, x="x", y="y")
    assert _bf(res) == pytest.approx(_bf(direct), rel=1e-9)
    assert any("Bayesian analysis" in str(b.get("content", "")) for b in res["blocks"])


def test_option_is_offered_and_off_by_default(tmp_path):
    names = [o["name"] for o in TEST_REGISTRY["pearson_correlation"]["spec"]["options"]]
    assert "bayesian" in names
    m = DatasetManager(data_dir=str(tmp_path / "d"))
    ds = m.register_dataframe(pd.DataFrame({"a": np.arange(20.0), "b": np.arange(20.0) ** 1.5}), "c", {})
    res = analyze("pearson_correlation", ds, {"x_col": "a", "y_col": "b"}, m)
    assert not any("Bayesian analysis" in str(b.get("content", "")) for b in res["blocks"])
