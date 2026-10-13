"""Tests for the effect-size analyses (P1 quick wins)."""

import numpy as np
import pandas as pd

from tests.effects import effect_size_generalized_eta, effect_sizes_two_group


def _two_group_df():
    rng = np.random.default_rng(0)
    return pd.DataFrame({
        "g": ["a"] * 40 + ["b"] * 40,
        "v": list(rng.normal(10, 2, 40)) + list(rng.normal(8, 2, 40)),
    })


def _k_group_df():
    rng = np.random.default_rng(1)
    return pd.DataFrame({
        "g": ["a"] * 30 + ["b"] * 30 + ["c"] * 30,
        "v": list(rng.normal(0, 1, 30)) + list(rng.normal(0.5, 1, 30)) + list(rng.normal(1.0, 1, 30)),
    })


def _cells(res, title_fragment):
    t = next(b for b in res["blocks"]
             if b.get("type") == "table" and title_fragment in b["title"])
    return {row[0]: row[1:] for row in t["data"]}


def test_two_group_effect_sizes():
    res = effect_sizes_two_group(_two_group_df(), "ds", "v", "g")
    assert res["blocks"] and res["steps"]
    std = _cells(res, "Standardised")
    d = float(std["Cohen's d"][0])
    assert 0.5 < d < 1.6  # true difference ≈ (10 − 8)/2 = 1.0
    # Hedges' g is a slight shrink of d
    assert abs(float(std["Hedges' g (small-sample)"][0])) < abs(d)
    nonpar = _cells(res, "Non-parametric")
    delta = float(nonpar["Cliff's δ"][0])
    assert abs(delta) <= 1.0
    # group order: positive d means group "a" > group "b"
    assert d > 0 and delta > 0


def test_k_group_effect_sizes():
    res = effect_size_generalized_eta(_k_group_df(), "ds", "v", "g")
    omni = _cells(res, "Omnibus")
    eta2 = float(omni["Eta squared (η²)"][0])
    assert 0.0 <= eta2 <= 1.0
    assert eta2 > 0  # groups genuinely differ


def test_effect_sizes_registered():
    from analyzer import TEST_REGISTRY
    from finder import categorize_registry  # noqa: F401  (ensures categorization works)

    assert "effect_sizes_two_group" in TEST_REGISTRY
    assert "effect_size_generalized_eta" in TEST_REGISTRY
    for tid in ("effect_sizes_two_group", "effect_size_generalized_eta"):
        entry = TEST_REGISTRY[tid]
        assert entry["group"] == "Association & Regression"
        roles = [r["name"] for r in entry["spec"]["roles"]]
        assert roles == ["dv", "group"]


def test_two_group_requires_two_levels():
    df = _two_group_df()
    import pytest

    with pytest.raises(ValueError):
        effect_sizes_two_group(pd.DataFrame({"g": ["a", "a"], "v": [1.0, 2.0]}), "ds", "v", "g")
    # a valid 3-level frame uses the first two levels by default
    res = effect_sizes_two_group(_k_group_df(), "ds", "v", "g")
    assert res["blocks"]
    assert df is not None
