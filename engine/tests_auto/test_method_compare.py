"""Tests for method-comparison tests (Passing-Bablok, Deming, Lin's CCC)."""

import numpy as np
import pandas as pd

from tests.method_compare import passing_bablok, deming_regression, lins_concordance


def _exact_line(a=2.0, b=0.5, n=40):
    rng = np.random.default_rng(20261009)
    x = rng.uniform(1, 20, n)
    y = a + b * x
    return pd.DataFrame({"ref": x, "test": y})


def _table(result, title_fragment):
    return next(b for b in result["blocks"]
                if b.get("type") == "table" and title_fragment in b["title"])


def test_passing_bablok_recovers_exact_line():
    df = _exact_line(a=2.0, b=0.5)
    res = passing_bablok(df, "ds", "ref", "test")
    tbl = _table(res, "Passing-Bablok")
    values = {row[0]: row[1] for row in tbl["data"]}
    assert abs(values["Slope"] - 0.5) < 1e-9
    assert abs(values["Intercept"] - 2.0) < 1e-9
    assert res["steps"]


def test_deming_recovers_exact_line():
    df = _exact_line(a=-1.0, b=1.7)
    res = deming_regression(df, "ds", "ref", "test", lambda_ratio=1.0)
    tbl = _table(res, "Deming")
    values = {row[0]: row[1] for row in tbl["data"]}
    assert abs(values["Slope"] - 1.7) < 1e-9
    assert abs(values["Intercept"] - (-1.0)) < 1e-9


def test_deming_requires_positive_lambda():
    df = _exact_line()
    try:
        deming_regression(df, "ds", "ref", "test", lambda_ratio=0.0)
    except ValueError:
        return
    raise AssertionError("expected ValueError for non-positive lambda")


def test_lins_perfect_and_scaled_concordance():
    rng = np.random.default_rng(7)
    x = rng.normal(0, 5, 50)
    x = x - x.mean()  # exact zero mean so a 2x scale shift has C_b = 0.8 exactly
    perfect = pd.DataFrame({"ref": x, "test": x})
    rc = {row[0]: row[1] for row in
          _table(lins_concordance(perfect, "ds", "ref", "test"),
                 "Concordance")["data"]}["Concordance r_c"]
    assert abs(rc - 1.0) < 1e-9

    scaled = pd.DataFrame({"ref": x, "test": 2.0 * x})
    rc2 = {row[0]: row[1] for row in
           _table(lins_concordance(scaled, "ds", "ref", "test"),
                  "Concordance")["data"]}["Concordance r_c"]
    assert abs(rc2 - 0.8) < 1e-9


def test_method_comparison_ids_registered():
    from analyzer import TEST_REGISTRY
    from registry_details import REGISTRY_DETAILS

    for tid in ("passing_bablok", "deming_regression", "lins_concordance"):
        assert tid in TEST_REGISTRY, tid
        assert tid in REGISTRY_DETAILS, tid
        assert REGISTRY_DETAILS[tid]["objective"] == "Agreement / Reliability"
