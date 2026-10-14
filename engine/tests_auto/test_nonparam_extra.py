"""Tests for the extra non-parametric tests (P1 quick wins)."""

import numpy as np
import pandas as pd

from tests.nonparam_extra import (
    ansari_bradley_test,
    cucconi_test,
    klotz_test,
    lepage_test,
    mood_scale_test,
)


def _cells(res, title_fragment):
    t = next(b for b in res["blocks"]
             if b.get("type") == "table" and title_fragment in b["title"])
    return {row[0]: row[1:] for row in t["data"]}


def _scale_df():
    rng = np.random.default_rng(0)
    a = rng.normal(0, 1, 40)
    b = rng.normal(0, 3, 40)  # same median, larger spread
    return pd.DataFrame({"g": ["a"] * 40 + ["b"] * 40, "v": list(a) + list(b)})


def _loc_df():
    rng = np.random.default_rng(1)
    a = rng.normal(0, 1, 40)
    b = rng.normal(1.5, 1, 40)  # location shift
    return pd.DataFrame({"g": ["a"] * 40 + ["b"] * 40, "v": list(a) + list(b)})


def test_ansari_bradley_detects_scale():
    res = ansari_bradley_test(_scale_df(), "ds", "v", "g")
    assert res["steps"]
    z = float(_cells(res, "Test statistic")["z"][0])
    assert abs(z) > 2


def test_mood_detects_scale():
    res = mood_scale_test(_scale_df(), "ds", "v", "g")
    z = float(_cells(res, "Test statistic")["z"][0])
    assert abs(z) > 2


def test_klotz_detects_scale():
    res = klotz_test(_scale_df(), "ds", "v", "g")
    z = float(_cells(res, "Test statistic")["z"][0])
    assert abs(z) > 2


def test_lepage_detects_shift():
    res = lepage_test(_loc_df(), "ds", "v", "g")
    cells = _cells(res, "Lepage test")
    L = float(cells["Lepage L (χ²)"][0])
    assert L > 4  # χ²₂ critical at .05 ≈ 5.99; a clear shift exceeds it
    loc = float(_cells(res, "Lepage decomposition")["Location (Wilcoxon)"][0])
    assert abs(loc) > 2


def test_cucconi_detects_shift():
    res = cucconi_test(_loc_df(), "ds", "v", "g", permutations=400)
    cells = _cells(res, "Cucconi location")
    c = float(cells["Cucconi statistic C (z_L² + z_M²)"][0])
    assert c > 0


def test_nonparam_extra_registered():
    from analyzer import TEST_REGISTRY
    from grouping import refined_group

    for tid in ("ansari_bradley_test", "mood_scale_test", "klotz_test",
                "lepage_test", "cucconi_test"):
        assert tid in TEST_REGISTRY, tid
        # The Analyze workflow / catalog place these under "Non-parametric".
        assert refined_group(tid, TEST_REGISTRY[tid]["group"]) == "Non-parametric"
