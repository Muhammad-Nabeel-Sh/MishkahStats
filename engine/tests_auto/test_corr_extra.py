"""Tests for the correlation extensions (P1 quick wins)."""

import numpy as np
import pandas as pd

from tests.corr_extra import (
    canonical_correlation,
    distance_correlation,
    partial_correlation,
    semipartial_correlation,
)


def _cells(res, title_fragment):
    t = next(b for b in res["blocks"]
             if b.get("type") == "table" and title_fragment in b["title"])
    return {row[0]: row[1:] for row in t["data"]}


def test_partial_correlation_removes_confounder():
    rng = np.random.default_rng(0)
    z = rng.normal(0, 1, 200)
    x = z + rng.normal(0, 1, 200)
    y = z + rng.normal(0, 1, 200)
    df = pd.DataFrame({"x": x, "y": y, "z": z})
    res = partial_correlation(df, "ds", "x", "y", ["z"])
    assert res["blocks"] and res["steps"]
    cells = _cells(res, "Partial correlation")
    zero = float(cells["Zero-order r"][0])
    part = float(cells["Partial r"][0])
    assert zero > 0.3          # correlated through the shared confounder
    assert abs(part) < 0.25    # adjustment removes it


def test_semipartial_runs():
    rng = np.random.default_rng(1)
    z = rng.normal(0, 1, 150)
    x = z + rng.normal(0, 1, 150)
    y = 0.8 * x + z + rng.normal(0, 1, 150)
    df = pd.DataFrame({"x": x, "y": y, "z": z})
    res = semipartial_correlation(df, "ds", "x", "y", ["z"])
    cells = _cells(res, "Semi-partial")
    part = float(cells["Part r  (x cleaned)"][0])
    assert -1.0 <= part <= 1.0


def test_distance_correlation_detects_nonlinear():
    rng = np.random.default_rng(2)
    x = np.linspace(-3, 3, 160)
    y = x**2 + rng.normal(0, 0.3, 160)
    df = pd.DataFrame({"x": x, "y": y})
    res = distance_correlation(df, "ds", "x", "y", permutations=500)
    cells = _cells(res, "Distance correlation")
    dcor = float(cells["Distance correlation (dCor)"][0])
    pearson = float(cells["Pearson r (linear only)"][0])
    assert dcor > 0.4          # strong non-linear dependence
    assert abs(pearson) < 0.3  # but weak linear correlation


def test_canonical_correlation():
    rng = np.random.default_rng(3)
    n = 250
    f = rng.normal(0, 1, n)
    s1 = [f + rng.normal(0, 0.5, n) for _ in range(3)]
    s2 = [0.8 * f + rng.normal(0, 0.6, n) for _ in range(3)]
    df = pd.DataFrame({**{f"a{i}": s1[i] for i in range(3)},
                       **{f"b{i}": s2[i] for i in range(3)}})
    res = canonical_correlation(df, "ds", [f"a{i}" for i in range(3)],
                                [f"b{i}" for i in range(3)])
    cells = _cells(res, "Canonical correlations")
    first = float(cells["1"][0])
    assert first > 0.6


def test_corr_extra_registered():
    from analyzer import TEST_REGISTRY

    for tid in ("partial_correlation", "semipartial_correlation",
                "distance_correlation", "canonical_correlation"):
        assert tid in TEST_REGISTRY, tid
        spec = TEST_REGISTRY[tid]["spec"]
        assert isinstance(spec.get("roles"), list)
        assert isinstance(spec.get("levels"), list)
