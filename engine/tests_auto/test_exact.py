"""Tests for the exact/trend categorical analyses (P1 quick wins)."""

import numpy as np
import pandas as pd
from scipy import stats as sps

from tests.exact import (
    _enumerate_tables,
    bowker_test,
    breslow_day,
    cochran_armitage,
    fisher_freeman_halton,
    mcnemar_exact_test,
)


def _cells(res, title_fragment):
    t = next(b for b in res["blocks"]
             if b.get("type") == "table" and title_fragment in b["title"])
    return {row[0]: row[1:] for row in t["data"]}


def _ca_df():
    rows = []
    for d, p in enumerate([0.2, 0.4, 0.6, 0.8]):
        n, succ = 50, int(round(0.2 + 0.2 * d) * 50)
        rows += [{"dose": d, "outcome": "yes"}] * succ
        rows += [{"dose": d, "outcome": "no"}] * (n - succ)
    return pd.DataFrame(rows)


def test_cochran_armitage_detects_trend():
    res = cochran_armitage(_ca_df(), "ds", "dose", "outcome", success="yes")
    assert res["blocks"] and res["steps"]
    cells = _cells(res, "Cochran")
    z = float(cells["Trend statistic (z)"][0])
    assert z > 3  # strong increasing trend


def test_breslow_day_heterogeneity():
    rows = []
    # stratum s1: OR = 1
    rows += [{"e": "exp", "o": "case", "s": "s1"}] * 10
    rows += [{"e": "exp", "o": "ctrl", "s": "s1"}] * 10
    rows += [{"e": "unexp", "o": "case", "s": "s1"}] * 10
    rows += [{"e": "unexp", "o": "ctrl", "s": "s1"}] * 10
    # stratum s2: strong OR
    rows += [{"e": "exp", "o": "case", "s": "s2"}] * 20
    rows += [{"e": "exp", "o": "ctrl", "s": "s2"}] * 5
    rows += [{"e": "unexp", "o": "case", "s": "s2"}] * 5
    rows += [{"e": "unexp", "o": "ctrl", "s": "s2"}] * 20
    df = pd.DataFrame(rows)
    res = breslow_day(df, "ds", "e", "o", "s")
    cells = _cells(res, "Breslow")
    bd = float(cells["Breslow–Day χ²"][0])
    assert bd > 0
    assert "df" in cells


def test_bowker_detects_asymmetry():
    rows = []
    rows += [{"a": "x", "b": "x"}] * 10
    rows += [{"a": "x", "b": "y"}] * 8
    rows += [{"a": "y", "b": "x"}] * 1
    rows += [{"a": "y", "b": "y"}] * 10
    df = pd.DataFrame(rows)
    res = bowker_test(df, "ds", "a", "b")
    cells = _cells(res, "Bowker")
    chi2 = float(cells["χ²"][0])
    assert chi2 > 0


def test_mcnemar_exact_matches_binom():
    rows = [{"before": "no", "after": "yes"}] * 10 + [{"before": "yes", "after": "no"}] * 2
    rows += [{"before": "no", "after": "no"}] * 5 + [{"before": "yes", "after": "yes"}] * 3
    df = pd.DataFrame(rows)
    res = mcnemar_exact_test(df, "ds", "before", "after")
    assert res["blocks"]
    expected = sps.binomtest(10, 12, 0.5).pvalue
    from results import format_p_value

    cells = _cells(res, "Exact McNemar")
    assert cells["Exact p-value (binomial)"][0] == format_p_value(expected)


def test_ffh_enumerates_and_runs():
    # margins [4,4] x [4,4] admit exactly 5 tables
    assert len(_enumerate_tables([4, 4], [4, 4])) == 5

    rows = []
    table = [[3, 1], [1, 3]]
    labels = ["r0", "r1"]
    cols = ["c0", "c1"]
    for i in range(2):
        for j in range(2):
            rows += [{"row": labels[i], "col": cols[j]}] * table[i][j]
    df = pd.DataFrame(rows)
    res = fisher_freeman_halton(df, "ds", "row", "col")
    assert res["blocks"]
    cells = _cells(res, "Fisher–Freeman–Halton")
    assert cells["Min expected count"][0] == "2.00"
    expected = sps.fisher_exact(np.array(table)).pvalue
    from results import format_p_value

    assert cells["Exact p-value"][0] == format_p_value(expected)


def test_exact_tests_registered():
    from analyzer import TEST_REGISTRY

    for tid in ("cochran_armitage", "breslow_day", "bowker_test",
                "mcnemar_exact_test", "fisher_freeman_halton"):
        assert tid in TEST_REGISTRY, tid
        spec = TEST_REGISTRY[tid]["spec"]
        assert isinstance(spec.get("roles"), list)
        assert isinstance(spec.get("levels"), list)
        assert isinstance(spec.get("options"), list)
