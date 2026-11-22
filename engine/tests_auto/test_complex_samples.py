"""Complex Samples (r_scripts/complex_samples.R): design-based estimates by hand.

The weighted mean, total and their linearised SEs, the finite population
correction, weighted crosstab counts and a design-based regression (weighted
least squares with the stratified cluster sandwich) are all recomputed here.
"""

import numpy as np
import pandas as pd
import pytest

import r_bridge
from analyzer import TEST_REGISTRY

pytestmark = pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime not available")


def _run(df, **params):
    return TEST_REGISTRY["r_complex_samples"]["run"](df=df, dataset_id="d", **params)


def _table(res, title):
    return next(b for b in res["blocks"] if str(b.get("title", "")).startswith(title))


def _survey(seed=3):
    rng = np.random.default_rng(seed)
    rows = []
    for h in range(4):
        for c in range(5):  # 5 clusters per stratum
            u = rng.normal(0, 1)
            for _ in range(int(rng.integers(4, 9))):
                x = rng.normal(0, 1)
                rows.append((f"s{h}", f"s{h}c{c}", float(rng.uniform(5, 40)), x, 10 + 2 * h + u + 1.5 * x + rng.normal(0, 1),
                             rng.choice(["yes", "no"]), rng.choice(["a", "b"])))
    return pd.DataFrame(rows, columns=["stratum", "psu", "w", "x", "y", "smoker", "sex"])


def _linearised_var(z, strata, psu, f=None):
    total = 0.0
    for h in np.unique(strata):
        in_h = strata == h
        tot = pd.Series(z[in_h]).groupby(psu[in_h]).sum().to_numpy()
        n_h = len(tot)
        fh = 0.0 if f is None else f[h]
        total += (1 - fh) * n_h / (n_h - 1) * ((tot - tot.mean()) ** 2).sum()
    return total


def test_weighted_mean_and_total_with_linearised_ses():
    df = _survey()
    res = _run(df, weight="w", strata="stratum", psu="psu", variables=["y"])
    row = _table(res, "Weighted Means and Totals")["data"][0]
    w, y = df.w.to_numpy(), df.y.to_numpy()
    mean = (w * y).sum() / w.sum()
    z_mean = w * (y - mean) / w.sum()
    z_total = w * y
    s, p = df.stratum.to_numpy(), df.psu.to_numpy()
    assert row[1] == pytest.approx(mean, rel=1e-12)
    assert row[2] == pytest.approx(np.sqrt(_linearised_var(z_mean, s, p)), rel=1e-10)
    assert row[5] == pytest.approx((w * y).sum(), rel=1e-12)
    assert row[6] == pytest.approx(np.sqrt(_linearised_var(z_total, s, p)), rel=1e-10)
    assert "20 clusters" in res["blocks"][0]["content"] and "16 design degrees" in res["blocks"][0]["content"]


def test_finite_population_correction_without_clusters():
    df = _survey()
    sizes = df.groupby("stratum").size()
    df["N"] = df.stratum.map(sizes * 3)  # a third of each stratum was sampled
    df["w"] = 3.0
    res = _run(df, weight="w", strata="stratum", fpc="N", variables=["y"])
    se = _table(res, "Weighted Means and Totals")["data"][0][2]
    y = df.y.to_numpy()
    mean = y.mean()
    z = 3.0 * (y - mean) / (3.0 * len(y))
    s = df.stratum.to_numpy()
    expect = np.sqrt(_linearised_var(z, s, np.arange(len(df)), f={h: 1 / 3 for h in np.unique(s)}))
    assert se == pytest.approx(expect, rel=1e-10)


def test_weighted_crosstab_counts_and_a_rao_scott_test():
    df = _survey()
    res = _run(df, weight="w", strata="stratum", psu="psu", categorical=["smoker"], by="sex")
    block = _table(res, "Weighted Crosstab: smoker by sex")
    cell = next(r for r in block["data"] if r[0] == "yes")[1]
    expect = df.w[(df.smoker == "yes") & (df.sex == "a")].sum()
    assert cell.startswith(f"{expect:,.1f}")
    assert "Rao–Scott" in block["footnote"]


def test_design_based_regression_matches_the_cluster_sandwich():
    df = _survey()
    res = _run(df, weight="w", strata="stratum", psu="psu", dv="y", predictors=["x"])
    rows = {r[0]: r for r in _table(res, "Design-Based Regression")["data"]}
    X = np.column_stack([np.ones(len(df)), df.x])
    w, y = df.w.to_numpy(), df.y.to_numpy()
    bread = np.linalg.inv(X.T @ (w[:, None] * X))
    b = bread @ X.T @ (w * y)
    e = y - X @ b
    u = w[:, None] * X * e[:, None]
    meat = np.zeros((2, 2))
    for h in df.stratum.unique():
        in_h = (df.stratum == h).to_numpy()
        tot = pd.DataFrame(u[in_h]).groupby(df.psu.to_numpy()[in_h]).sum().to_numpy()
        n_h = len(tot)
        d = tot - tot.mean(axis=0)
        meat += n_h / (n_h - 1) * d.T @ d
    se = np.sqrt(np.diag(bread @ meat @ bread))
    assert rows["x"][1] == pytest.approx(b[1], rel=1e-10)
    assert rows["x"][2] == pytest.approx(se[1], rel=1e-8)


def test_a_design_needs_weights_or_clusters():
    res = _run(_survey(), strata="stratum", variables=["y"])
    assert "weights" in res["blocks"][0]["content"]
