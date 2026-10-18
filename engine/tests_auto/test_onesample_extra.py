"""Tests for the one-sample Hotelling T² + Kruskal–Wallis rank ε² domain."""

import pandas as pd
import pytest

import r_bridge
import recipes
from datasets import DatasetManager


def _hotelling_available() -> bool:
    try:
        return "Hotelling" in r_bridge.r_packages_installed()
    except Exception:
        return False


@pytest.fixture(scope="module")
def manager(tmp_path_factory):
    return DatasetManager(data_dir=str(tmp_path_factory.mktemp("onesample")))


def _run(manager, test_id, dataset_id, params):
    return recipes.run_recipe(
        {"kind": "analysis", "test_id": test_id, "dataset_id": dataset_id, "params": params},
        manager, record=False,
    )


def test_registered():
    from analyzer import TEST_REGISTRY

    for tid in ("r_one_sample_hotelling", "rank_epsilon_squared"):
        assert tid in TEST_REGISTRY, tid
    assert TEST_REGISTRY["r_one_sample_hotelling"]["group"] == "Compare Groups"
    assert TEST_REGISTRY["rank_epsilon_squared"]["group"] == "Compare Groups"


def test_rank_epsilon_squared_runs():
    from onesample_methods import _rank_epsilon_squared_run

    # Interleaved (non-contiguous) groups so mean-rank slicing is exercised.
    df = pd.DataFrame({
        "y": [1, 10, 30, 2, 11, 31, 3, 12, 32, 4, 13, 33],
        "g": ["a", "b", "c"] * 4,
    })
    res = _rank_epsilon_squared_run(df, dataset_id="x", dv="y", group="g")
    assert res["test_id"] == "rank_epsilon_squared"
    assert res["blocks"]
    assert res["steps"]
    # ε² = H·(n+1)/(n²−1) is reported and bounded in [0, 1].
    eps_rows = [r for b in res["blocks"] if b.get("type") == "table"
                for r in b["data"] if r and str(r[0]).startswith("ε²")]
    assert eps_rows
    eps = float(eps_rows[0][1])
    assert 0.0 <= eps <= 1.0
    # Mean ranks must be computed per group, not by contiguous position.
    group_table = res["blocks"][0]
    mean_ranks = {str(r[0]): float(r[3]) for r in group_table["data"]}
    assert mean_ranks == {"a": 2.5, "b": 6.5, "c": 10.5}


def test_rank_epsilon_squared_iris(manager):
    env = _run(manager, "rank_epsilon_squared", "iris",
               {"dv": "Sepal.Length", "group": "Species"})
    assert env["ok"], env.get("error")
    assert env["blocks"]
    assert env["steps"]


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
@pytest.mark.skipif(not _hotelling_available(), reason="Hotelling not installed")
def test_one_sample_hotelling(manager):
    env = _run(manager, "r_one_sample_hotelling", "iris",
               {"variables": ["Sepal.Length", "Sepal.Width"], "mu": "0,0"})
    assert env["ok"], env.get("error")
    assert env["blocks"]
    assert env["steps"]
