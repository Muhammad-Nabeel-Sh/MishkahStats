"""Tests for the survival extras (P1 quick wins)."""

import numpy as np
import pandas as pd

from tests.survival_extra import actuarial_life_table, nelson_aalen, weighted_logrank


def _cells(res, title_fragment):
    t = next(b for b in res["blocks"]
             if b.get("type") == "table" and title_fragment in b["title"])
    return {row[0]: row[1:] for row in t["data"]}


def _surv_df():
    rng = np.random.default_rng(0)
    ta = rng.exponential(20, 80)   # longer survival
    tb = rng.exponential(8, 80)    # shorter survival
    ca = rng.random(80) < 0.3
    cb = rng.random(80) < 0.3
    rows = [{"t": float(t), "e": 0 if c else 1, "g": "a"} for t, c in zip(ta, ca)]
    rows += [{"t": float(t), "e": 0 if c else 1, "g": "b"} for t, c in zip(tb, cb)]
    return pd.DataFrame(rows)


def test_weighted_logrank_detects_difference():
    res = weighted_logrank(_surv_df(), "ds", "t", "e", "g")
    assert res["steps"]
    cells = _cells(res, "Weighted log-rank test")
    chi2 = float(cells["χ² = Z²"][0])
    assert chi2 > 6  # clear survival difference


def test_weighted_logrank_variants_run():
    for w in ("logrank", "gehan", "tarone", "peto", "fleming"):
        res = weighted_logrank(_surv_df(), "ds", "t", "e", "g", weights=w)
        assert res["blocks"]
        cells = _cells(res, "Weighted log-rank test")
        assert float(cells["χ² = Z²"][0]) > 0


def test_nelson_aalen_runs():
    res = nelson_aalen(_surv_df(), "ds", "t", "e", "g")
    assert res["steps"]
    assert any(b.get("type") == "table" for b in res["blocks"])
    assert any(b.get("type") == "figure" for b in res["blocks"])


def test_actuarial_life_table_runs():
    res = actuarial_life_table(_surv_df(), "ds", "t", "e", intervals=8)
    table_block = next(b for b in res["blocks"] if b.get("type") == "table")
    assert len(table_block["data"]) == 8
    last_survival = float(table_block["data"][-1][6])
    assert 0.0 <= last_survival <= 1.0


def test_survival_extra_registered():
    from analyzer import TEST_REGISTRY

    for tid in ("weighted_logrank", "nelson_aalen", "actuarial_life_table"):
        assert tid in TEST_REGISTRY, tid
        assert TEST_REGISTRY[tid]["group"] == "Advanced / Specialized"
