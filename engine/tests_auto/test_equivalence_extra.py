"""Tests for the equivalence (TOST) + FDR q-value domain."""

import pandas as pd
import pytest

import r_bridge
import recipes
from datasets import DatasetManager


def _toster_available() -> bool:
    try:
        return "TOSTER" in r_bridge.r_packages_installed()
    except Exception:
        return False


@pytest.fixture(scope="module")
def manager(tmp_path_factory):
    return DatasetManager(data_dir=str(tmp_path_factory.mktemp("equiv")))


def _run(manager, test_id, dataset_id, params):
    return recipes.run_recipe(
        {"kind": "analysis", "test_id": test_id, "dataset_id": dataset_id, "params": params},
        manager, record=False,
    )


def test_registered():
    from analyzer import TEST_REGISTRY

    for tid in ("r_tost_paired", "r_tost_one", "r_tost_prop", "q_values"):
        assert tid in TEST_REGISTRY, tid
    assert TEST_REGISTRY["r_tost_paired"]["group"] == "Advanced / Specialized"


def test_q_values_runs():
    from equivalence_methods import _q_values_run

    df = pd.DataFrame({"p": [0.001, 0.008, 0.02, 0.04, 0.2, 0.5, 0.9]})
    res = _q_values_run(df, dataset_id="x", p_values="p", alpha=0.05)
    assert res["test_id"] == "q_values"
    assert res["blocks"]
    assert res["steps"]


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
@pytest.mark.skipif(not _toster_available(), reason="TOSTER not installed")
def test_tost_one(manager):
    env = _run(manager, "r_tost_one", "iris", {"x": "Sepal.Length", "low": -1.0, "high": 1.0})
    assert env["ok"], env.get("error")
    assert env["blocks"]


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
@pytest.mark.skipif(not _toster_available(), reason="TOSTER not installed")
def test_tost_paired(manager):
    env = _run(manager, "r_tost_paired", "iris",
               {"x": "Sepal.Length", "y": "Petal.Length", "low": -1.0, "high": 1.0})
    assert env["ok"], env.get("error")
    assert env["blocks"]


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
@pytest.mark.skipif(not _toster_available(), reason="TOSTER not installed")
def test_tost_prop(manager):
    env = _run(manager, "r_tost_prop", "iris",
               {"prop1": 0.4, "prop2": 0.45, "n1": 100, "n2": 120,
                "low": -0.1, "high": 0.1})
    assert env["ok"], env.get("error")
    assert env["blocks"]
