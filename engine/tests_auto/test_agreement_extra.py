"""Tests for the agreement / reliability extras domain."""

import numpy as np
import pandas as pd
import pytest

import r_bridge
import recipes
from datasets import DatasetManager


def _pkg_available(name: str) -> bool:
    try:
        return name in r_bridge.r_packages_installed()
    except Exception:
        return False


def _r_ready() -> bool:
    return r_bridge.r_available() and _pkg_available("irrCAC") and _pkg_available("irr")


@pytest.fixture(scope="module")
def manager(tmp_path_factory):
    return DatasetManager(data_dir=str(tmp_path_factory.mktemp("agree")))


def _run(manager, test_id, dataset_id, params):
    return recipes.run_recipe(
        {"kind": "analysis", "test_id": test_id, "dataset_id": dataset_id, "params": params},
        manager, record=False,
    )


RATERS = ["rater1", "rater2", "rater3"]


def _ordinal_df(seed: int = 20240517) -> pd.DataFrame:
    """A small 3-rater / 20-subject ordinal (1-5) rating design."""
    rng = np.random.default_rng(seed)
    base = rng.integers(1, 6, size=20)

    def jitter(x):
        return np.clip(x + rng.integers(-1, 2, size=20), 1, 5)

    return pd.DataFrame({
        "rater1": base,
        "rater2": jitter(base),
        "rater3": jitter(base),
    })


def _run_r(test_id, df, **params):
    from analyzer import TEST_REGISTRY
    return TEST_REGISTRY[test_id]["run"](df, dataset_id="agree_ds", **params)


# ── registry / catalog wiring ───────────────────────────────────────────────

def test_registered():
    from analyzer import TEST_REGISTRY

    for tid in ("r_brennan_prediger", "r_bangdiwala_b", "r_gwet_ac2",
                "r_icc_average", "loa_trend"):
        assert tid in TEST_REGISTRY, tid
    assert TEST_REGISTRY["r_brennan_prediger"]["group"] == "Reliability & Agreement"
    assert TEST_REGISTRY["r_brennan_prediger"]["category"] == "Agreement"
    assert TEST_REGISTRY["r_icc_average"]["category"] == "Reliability"
    assert TEST_REGISTRY["loa_trend"]["group"] == "Reliability & Agreement"


def test_detail_pages_present():
    from registry_details import REGISTRY_DETAILS

    for tid in ("r_brennan_prediger", "r_bangdiwala_b", "r_gwet_ac2",
                "r_icc_average", "loa_trend"):
        assert tid in REGISTRY_DETAILS, tid
        detail = REGISTRY_DETAILS[tid]
        assert detail["objective"] == "Agreement / Reliability"
        assert detail["formula"]
        assert detail["decision_rules"]


# ── Python-only: Bland-Altman LoA with proportional bias ────────────────────

def test_loa_trend_runs(manager):
    env = _run(manager, "loa_trend", "mtcars", {"method1": "mpg", "method2": "wt"})
    assert env["ok"], env.get("error")
    assert env["blocks"]
    assert env["steps"]


def test_loa_trend_detects_proportional_bias():
    from agreement_methods import _loa_trend_run

    x = np.arange(1, 21, dtype=float)
    rng = np.random.default_rng(1)
    m1 = x
    m2 = 0.6 * x + rng.normal(0, 0.2, size=x.size)  # difference grows with level
    df = pd.DataFrame({"a": m1, "b": m2})
    res = _loa_trend_run(df, dataset_id="x", method1="a", method2="b")
    assert res["test_id"] == "loa_trend"
    assert res["steps"]
    text = " ".join(str(b.get("content", "")) for b in res["blocks"])
    assert "Proportional bias present" in text


# ── R-backed coefficients ───────────────────────────────────────────────────

@pytest.mark.skipif(not _r_ready(), reason="R runtime / irrCAC / irr unavailable")
def test_brennan_prediger():
    res = _run_r("r_brennan_prediger", _ordinal_df(), raters=RATERS,
                 weights="quadratic", conflev=0.95)
    assert res["test_id"] == "r_brennan_prediger"
    assert res["blocks"]
    assert res["steps"]
    assert not (res["blocks"] and res["blocks"][0].get("type") == "error")


@pytest.mark.skipif(not _r_ready(), reason="R runtime / irrCAC / irr unavailable")
def test_bangdiwala_multi_rater():
    res = _run_r("r_bangdiwala_b", _ordinal_df(), raters=RATERS, conflev=0.95)
    assert res["test_id"] == "r_bangdiwala_b"
    assert res["blocks"]
    assert res["steps"]
    assert not (res["blocks"] and res["blocks"][0].get("type") == "error")


@pytest.mark.skipif(not _r_ready(), reason="R runtime / irrCAC / irr unavailable")
def test_bangdiwala_two_raters_uses_library():
    df = _ordinal_df()
    res = _run_r("r_bangdiwala_b", df, raters=["rater1", "rater2"], conflev=0.95)
    assert res["test_id"] == "r_bangdiwala_b"
    assert res["blocks"]
    assert res["steps"]


@pytest.mark.skipif(not _r_ready(), reason="R runtime / irrCAC / irr unavailable")
def test_gwet_ac2():
    res = _run_r("r_gwet_ac2", _ordinal_df(), raters=RATERS,
                 weights="quadratic", conflev=0.95, n_boot=300)
    assert res["test_id"] == "r_gwet_ac2"
    assert res["blocks"]
    assert res["steps"]
    assert not (res["blocks"] and res["blocks"][0].get("type") == "error")


@pytest.mark.skipif(not _r_ready(), reason="R runtime / irrCAC / irr unavailable")
def test_icc_average():
    res = _run_r("r_icc_average", _ordinal_df(), raters=RATERS, conflev=0.95)
    assert res["test_id"] == "r_icc_average"
    assert res["blocks"]
    assert res["steps"]
    assert not (res["blocks"] and res["blocks"][0].get("type") == "error")


@pytest.mark.skipif(not _r_ready(), reason="R runtime / irrCAC / irr unavailable")
def test_icc_average_via_recipe(manager):
    # Builtin dataset columns used as three "raters" (continuous design).
    env = _run(manager, "r_icc_average", "iris",
               {"raters": ["Sepal.Length", "Petal.Length", "Petal.Width"],
                "conflev": 0.95})
    assert env["ok"], env.get("error")
    assert env["blocks"]
    assert env["steps"]
