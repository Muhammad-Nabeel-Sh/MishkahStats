"""Random-effects meta-analysis reports a prediction interval.

metafor 5.x no longer stores ``pi.lb``/``pi.ub`` on the fit, so the interval
must come from ``predict()``. Reference: metafor 5.2-1
``predict(rma(yi, vi, method = "REML"), transf = exp)`` on the BCG data
(escalc OR): pred 0.4746, PI 0.1435 to 1.5696; with test = "knha"
PI 0.1255 to 1.7947. The log-scale interval is also checked against the
closed form mu +/- z * sqrt(SE^2 + tau^2) (Higgins, Thompson & Spiegelhalter
2009; metafor uses the normal quantile when test = "z").
"""

import math
from pathlib import Path

import pandas as pd
import pytest

import r_bridge
from meta_methods import assemble

BCG = Path(__file__).resolve().parents[1] / "data" / "datasets" / "bcg_meta.csv"

pytestmark = pytest.mark.skipif(not r_bridge.r_health().get("r_available"),
                                reason="R runtime not available")


def _params(**extra):
    d = pd.read_csv(BCG)
    data = {"label": d["study"].tolist()}
    for c in ("ai", "bi", "ci", "di"):
        data[c] = d[c].astype(float).tolist()
    return {"measure": "OR", "model": "random", "method": "REML", "data": data, **extra}


def _row(res, title, name):
    t = next(b for b in res["blocks"] if b.get("type") == "table" and b["title"] == title)
    return next(r for r in t["data"] if r[0] == name)


def test_pool_random_effects_prediction_interval_matches_metafor_predict():
    r = r_bridge.run_r("pool", _params())
    assert r["display_pi_low"] == pytest.approx(0.1435, abs=1e-4)
    assert r["display_pi_high"] == pytest.approx(1.5696, abs=1e-4)
    half = 1.959964 * math.sqrt(r["se"] ** 2 + r["tau2"])
    assert r["pi_low"] == pytest.approx(r["estimate"] - half, abs=1e-6)
    assert r["pi_high"] == pytest.approx(r["estimate"] + half, abs=1e-6)
    res = assemble("pool", r, _params())
    assert _row(res, "Overall effect", "Prediction interval")[1].endswith(", 1.570]")


def test_pool_knha_prediction_interval():
    r = r_bridge.run_r("pool", _params(knha=True))
    assert r["display_pi_low"] == pytest.approx(0.1255, abs=1e-4)
    assert r["display_pi_high"] == pytest.approx(1.7947, abs=1e-4)


def test_fixed_effect_has_no_prediction_interval():
    r = r_bridge.run_r("pool", _params(model="fixed"))
    res = assemble("pool", r, _params(model="fixed"))
    t = next(b for b in res["blocks"] if b.get("title") == "Overall effect")
    assert not any(row[0] == "Prediction interval" for row in t["data"])


def test_heterogeneity_shows_pooled_estimate_and_prediction_interval():
    r = r_bridge.run_r("heterogeneity", _params())
    res = assemble("heterogeneity", r, _params())
    assert _row(res, "Overall effect", "Pooled Odds ratio")[1] == "0.475"
    assert _row(res, "Overall effect", "Prediction interval")[1].endswith(", 1.570]")
    model = _row(res, "Overall effect", "Model")[1]
    assert "REML" in model and "()" not in model
