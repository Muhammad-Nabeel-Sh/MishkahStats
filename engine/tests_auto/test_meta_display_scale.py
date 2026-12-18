"""Trim-and-fill, subgroup and network estimates are shown on the ratio scale.

They used to be printed as log odds ratios, unlabelled, beside pooled tables
that are exponentiated. References (metafor 5.2-1 / netmeta, computed in R
separately and exponentiated): BCG trim-and-fill (REML) k0 = 0, OR 0.4747
(0.3296 to 0.6835); latitude >= 34 subgroup OR 0.2835 (0.2119 to 0.3793),
< 34 OR 0.7669 (0.5893 to 0.9980); the page's NMA example DrugB vs DrugA OR
1.1183, P-scores with small values bad DrugB .963, with small values good
Placebo .990.
"""

from pathlib import Path

import pandas as pd
import pytest

import r_bridge
from meta_methods import assemble

BCG = Path(__file__).resolve().parents[1] / "data" / "datasets" / "bcg_meta.csv"

pytestmark = pytest.mark.skipif(not r_bridge.r_health().get("r_available"),
                                reason="R runtime not available")


def _bcg(group=False):
    d = pd.read_csv(BCG)
    data = {"label": d["study"].tolist()}
    for c in ("ai", "bi", "ci", "di"):
        data[c] = d[c].astype(float).tolist()
    if group:
        data["group"] = ["high" if x >= 34 else "low" for x in d["latitude"]]
    return {"measure": "OR", "model": "random", "method": "REML", "data": data}


def _table(res, title):
    return next(b for b in res["blocks"] if b.get("type") == "table" and b["title"] == title)


def test_trimfill_is_exponentiated():
    p = {**_bcg(), "analysis": "bias"}
    t = _table(assemble("bias", r_bridge.run_r("bias", p), p), "Trim-and-fill")
    rows = {r[0]: r[1] for r in t["data"]}
    assert rows["Adjusted Odds ratio"] == "0.475"
    assert rows["95% CI"] == "[0.330, 0.683]"


def test_subgroup_is_exponentiated_and_labelled():
    p = {**_bcg(True), "analysis": "subgroup"}
    t = _table(assemble("subgroup", r_bridge.run_r("subgroup", p), p), "Subgroup results")
    assert t["columns"][2]["name"] == "Odds ratio"
    rows = {r[0]: r for r in t["data"]}
    assert rows["high"][2] == "0.283" and rows["high"][3] == "[0.212, 0.379]"
    assert rows["low"][2] == "0.767" and rows["low"][3] == "[0.589, 0.998]"


NMA = {"label": ["Trial A", "Trial B", "Trial C", "Trial D", "Trial E"],
       "treat1": ["Placebo", "Placebo", "DrugA", "Placebo", "DrugA"],
       "treat2": ["DrugA", "DrugB", "DrugB", "DrugC", "DrugC"],
       "TE": [-0.22, -0.35, -0.10, -0.15, 0.05], "seTE": [0.08, 0.10, 0.09, 0.11, 0.12]}


@pytest.mark.parametrize("small, best, score", [("bad", "DrugB", "0.963"), ("good", "Placebo", "0.990")])
def test_nma_ratio_scale_and_direction(small, best, score):
    p = {"measure": "OR", "data": NMA, "analysis": "nma", "small_values": small}
    res = assemble("nma", r_bridge.run_r("nma", p), p)
    est = _table(res, "Network estimates")
    assert est["columns"][2]["name"] == "Odds ratio"
    rows = {(r[0], r[1]): r for r in est["data"]}
    assert rows[("DrugA", "DrugB")][2] == "0.894"
    ps = next(b for b in res["blocks"] if b.get("type") == "table" and b["title"].startswith("P-scores"))
    top = max(ps["data"], key=lambda r: float(r[1]))
    assert top[0] == best and top[1] == score
    assert ("smaller" if small == "good" else "larger") in ps["footnote"]


def test_schema_accepts_small_values():
    from schemas import MetaComputeRequest
    assert MetaComputeRequest(measure="OR", data={}, small_values="good").small_values == "good"
