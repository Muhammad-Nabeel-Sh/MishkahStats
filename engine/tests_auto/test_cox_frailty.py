"""Cox frailty model (r_cox_frailty) against survival::coxph run with survival attached.

With 5 or fewer clusters survival fits the frailty as ordinary (non-sparse) columns,
and its summary()/print() then fail unless the package is attached. Reference values
come from R 4.6.1, survival 3.8.12, on the NCCTG lung data.
"""

from pathlib import Path

import pandas as pd
import pytest

import r_bridge
from analyzer import TEST_REGISTRY

pytestmark = pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime not available")

LUNG = Path(__file__).resolve().parents[1] / "data" / "datasets" / "lung.csv"


def _run(cluster):
    df = pd.read_csv(LUNG).dropna(subset=["time", "status", "age", cluster])
    res = TEST_REGISTRY["r_cox_frailty"]["run"](
        df=df, dataset_id="d", time="time", status="status", cluster=cluster, predictors=["age"])
    table = next(b for b in res["blocks"] if b.get("type") == "table")
    note = next(b for b in res["blocks"] if "Frailty variance" in str(b.get("text", b.get("content", ""))))
    return table, str(note.get("text", note.get("content")))


def test_many_clusters_matches_r():
    table, note = _run("inst")
    assert [r[0] for r in table["data"]] == ["age"]
    age = table["data"][0]
    assert float(age[1]) == pytest.approx(0.0186, abs=1e-4)
    assert float(age[2]) == pytest.approx(0.0092, abs=1e-4)
    assert age[4] == pytest.approx(0.04307, abs=1e-4)
    assert "18 clusters" in note


def test_few_clusters_no_longer_fails():
    table, note = _run("ph.ecog")
    # Only the fixed effect is reported, not the four cluster effects.
    assert [r[0] for r in table["data"]] == ["age"]
    age = table["data"][0]
    assert float(age[1]) == pytest.approx(0.0130, abs=1e-4)
    assert float(age[2]) == pytest.approx(0.0093, abs=1e-4)
    assert "0.0911" in note
    assert "4 clusters" in note
