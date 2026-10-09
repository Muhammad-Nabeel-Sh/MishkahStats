"""Golden test for the four MANOVA multivariate statistics.

Verifies the values reported by ``manova`` (Wilks' Λ, Pillai's trace,
Hotelling-Lawley trace, Roy's largest root) against an independent
generalized-eigenvalue computation.
"""

import numpy as np
import pandas as pd
from scipy import linalg

from tests.parametric import manova


def _dataset():
    rng = np.random.default_rng(20261009)
    df = pd.DataFrame({"g": np.repeat(["a", "b", "c"], 30)})
    df["y1"] = rng.normal(0, 1, 90) + (df["g"] == "b") * 0.8 + (df["g"] == "c") * 1.9
    df["y2"] = rng.normal(0, 1, 90) + (df["g"] == "c") * 1.4
    return df


def _reference(df, variables, group):
    levels = df[group].unique().tolist()
    groups = [df[df[group] == l][variables].to_numpy(dtype=float) for l in levels]
    ns = [len(g) for g in groups]
    grand = np.vstack(groups).mean(axis=0)
    H = sum(n * np.outer(g.mean(axis=0) - grand, g.mean(axis=0) - grand)
            for n, g in zip(ns, groups))
    E = sum((n - 1) * np.cov(g, rowvar=False) for n, g in zip(ns, groups))
    lam = linalg.eigh(H, E)[0]
    lam = lam[lam > 1e-12]
    return {
        "Wilks": float(np.prod(1.0 / (1.0 + lam))),
        "Pillai": float(np.sum(lam / (1.0 + lam))),
        "Hotelling": float(np.sum(lam)),
        "Roy": float(np.max(lam)),
    }


def test_manova_reports_all_four_statistics():
    df = _dataset()
    res = manova(df, "ds", ["y1", "y2"], "g")
    table = next(b for b in res["blocks"]
                 if b.get("type") == "table" and "MANOVA" in b["title"])
    labels = [row[0] for row in table["data"]]
    assert len(table["data"]) == 4
    assert any("Wilks" in l for l in labels)
    assert any("Pillai" in l for l in labels)
    assert any("Hotelling" in l for l in labels)
    assert any("Roy" in l for l in labels)


def test_manova_statistics_match_generalized_eigenvalues():
    df = _dataset()
    ref = _reference(df, ["y1", "y2"], "g")
    res = manova(df, "ds", ["y1", "y2"], "g")
    table = next(b for b in res["blocks"]
                 if b.get("type") == "table" and "MANOVA" in b["title"])

    by_label = {row[0]: row[1] for row in table["data"]}
    assert abs(by_label["Wilks' Λ"] - ref["Wilks"]) < 1e-4
    assert abs(by_label["Pillai's trace (V)"] - ref["Pillai"]) < 1e-4
    assert abs(by_label["Hotelling-Lawley trace (U)"] - ref["Hotelling"]) < 1e-4
    assert abs(by_label["Roy's greatest root (θ)"] - ref["Roy"]) < 1e-4

    # Every statistic reports a finite F and a p-value string.
    for row in table["data"]:
        assert np.isfinite(row[2])
        assert row[4].startswith("p")


def test_manova_steps_include_all_statistics():
    df = _dataset()
    res = manova(df, "ds", ["y1", "y2"], "g")
    text = " ".join(str(s.get("title", "")) + str(s.get("formula", ""))
                    for s in res["steps"])
    assert "Pillai" in text or "Other multivariate" in text
