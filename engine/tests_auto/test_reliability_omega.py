"""Reliability: omega hierarchical is reported only when it means something.

With one factor psych::omega warns "Omega_h for 1 factor is not meaningful,
just omega_t", yet the app printed it (.766 above omega_t .753 on the 25
big5 items). It is now shown as not applicable with one factor, with a note,
and given for two or more factors. Reference values from psych 2.x
psych::omega(items, nfactors = k) on the complete cases.
"""

import pytest

import analyzer
import r_bridge
from analyzer import analyze
from datasets import DatasetManager

pytestmark = pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime not available")


@pytest.fixture(scope="module")
def dm(tmp_path_factory):
    return DatasetManager(data_dir=str(tmp_path_factory.mktemp("rel") / "data"))


def _items(dm):
    df = dm.get_df("big5_personality")
    return [c for c in df.columns if c != "gender"][:25]


def _rows(res):
    t = next(b for b in res["blocks"] if b.get("type") == "table")
    return t, {r[0]: r[1] for r in t["data"]}


def test_one_factor_has_no_omega_h(dm):
    analyzer._RESULT_CACHE.clear()
    t, rows = _rows(analyze("r_reliability", "big5_personality", {"variables": _items(dm), "nfactors": 1}, dm))
    assert rows["McDonald's ω (total)"] == "0.753"
    assert rows["McDonald's ω (hierarchical)"] == "—"
    assert "two or more factors" in t["footnote"]


def test_three_factors_give_omega_h(dm):
    analyzer._RESULT_CACHE.clear()
    t, rows = _rows(analyze("r_reliability", "big5_personality", {"variables": _items(dm), "nfactors": 3}, dm))
    assert rows["McDonald's ω (hierarchical)"] != "—"
    # psych::omega(items, nfactors = 3): omega_h 0.1488, omega_t 0.8395.
    assert rows["McDonald's ω (hierarchical)"] == "0.149"
    assert rows["McDonald's ω (total)"] == "0.840"
