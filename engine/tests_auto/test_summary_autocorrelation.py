"""Opt-in lag-1 autocorrelation in Summary Statistics.

The NIST StRD univariate suite certifies r(1) for every dataset (see
validation/strd.py); these tests pin the option's behaviour around it: off by
default, the textbook definition on complete series, and gaps never bridged.
"""

import numpy as np
import pandas as pd
import pytest
from statsmodels.tsa.stattools import acf

from tests.explore import explore_summary


def _lag1_table(res):
    return next((b for b in res["blocks"] if b.get("title") == "Lag-1 Autocorrelation"), None)


def test_off_by_default():
    df = pd.DataFrame({"y": np.arange(10.0)})
    assert _lag1_table(explore_summary(df, "d", variables=["y"])) is None


def test_complete_series_matches_the_textbook_acf():
    y = np.cumsum(np.random.default_rng(3).normal(size=200))  # strongly autocorrelated
    res = explore_summary(pd.DataFrame({"y": y}), "d", variables=["y"], lag1_autocorrelation=True)
    t = _lag1_table(res)
    cols = [c["name"] for c in t["columns"]]
    row = t["data"][0]
    assert row[cols.index("Lag-1 r")] == pytest.approx(acf(y, nlags=1, fft=False)[1], rel=1e-12)
    assert row[cols.index("Adjacent pairs")] == 199
    assert row[cols.index("±1.96/√N")] == pytest.approx(1.96 / np.sqrt(200))
    assert any(s["title"] == "Lag-1 autocorrelation — y" for s in res["steps"])


def test_missing_values_are_not_bridged():
    y = pd.Series([1.0, 3.0, np.nan, 2.0, 5.0, 4.0, np.nan, np.nan, 6.0, 7.0])
    res = explore_summary(pd.DataFrame({"y": y}), "d", variables=["y"], lag1_autocorrelation=True)
    row = _lag1_table(res)["data"][0]
    d = y - y.mean()
    pairs = [(0, 1), (3, 4), (4, 5), (8, 9)]  # both members present
    expected = sum(d[a] * d[b] for a, b in pairs) / np.nansum(d ** 2)
    assert row[2] == len(pairs)
    assert row[3] == pytest.approx(expected, rel=1e-12)


def test_constant_or_tiny_series_give_no_value():
    df = pd.DataFrame({"flat": [2.0] * 6, "tiny": [1.0, 2.0] + [np.nan] * 4})
    rows = _lag1_table(explore_summary(df, "d", variables=["flat", "tiny"],
                                       lag1_autocorrelation=True))["data"]
    assert all(np.isnan(r[3]) for r in rows)
