"""Tests for the R-backed Bayesian analyses (BayesFactor)."""

import pytest

import r_bridge
import recipes
from datasets import DatasetManager

pytestmark = pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")


def _bf_available() -> bool:
    try:
        return "BayesFactor" in r_bridge.r_packages_installed()
    except Exception:
        return False


@pytest.fixture(scope="module")
def manager(tmp_path_factory):
    return DatasetManager(data_dir=str(tmp_path_factory.mktemp("bayes")))


@pytest.fixture(scope="module", autouse=True)
def _require_bf():
    if not _bf_available():
        pytest.skip("BayesFactor not installed in the R bundle")


def _run(manager, test_id, dataset_id, params):
    return recipes.run_recipe(
        {"kind": "analysis", "test_id": test_id, "dataset_id": dataset_id, "params": params},
        manager,
        record=False,
    )


def test_bayes_actions_registered():
    actions = r_bridge.run_r("actions", {}).get("actions", [])
    for a in ("bayes_ttest", "bayes_anova", "bayes_regression",
              "bayes_correlation", "bayes_proportion"):
        assert a in actions, a


def test_bayes_ttest(manager):
    env = _run(manager, "r_bayes_ttest", "iris", {"x": "Sepal.Length", "iterations": 3000})
    assert env["ok"], env.get("error")
    assert env["blocks"]
    assert any(b.get("type") == "table" and "Bayes factor" in b["title"] for b in env["blocks"])


def test_bayes_anova(manager):
    env = _run(manager, "r_bayes_anova", "iris",
               {"dv": "Sepal.Length", "group": "Species", "iterations": 3000})
    assert env["ok"], env.get("error")
    assert env["blocks"]


def test_bayes_regression(manager):
    env = _run(manager, "r_bayes_regression", "mtcars",
               {"dv": "mpg", "predictors": ["wt", "hp"], "iterations": 3000})
    assert env["ok"], env.get("error")
    assert env["blocks"]


def test_bayes_correlation(manager):
    env = _run(manager, "r_bayes_correlation", "mtcars",
               {"x": "mpg", "y": "wt", "iterations": 3000})
    assert env["ok"], env.get("error")
    assert env["blocks"]


def test_bayes_proportion(manager):
    env = _run(manager, "r_bayes_proportion", "iris",
               {"successes": 8, "n": 10, "p": 0.5, "iterations": 3000})
    assert env["ok"], env.get("error")
    assert any(b.get("type") == "table" and "Bayes factor" in b["title"] for b in env["blocks"])


def test_bayes_registered_in_registry():
    from analyzer import TEST_REGISTRY

    for tid in ("r_bayes_ttest", "r_bayes_anova", "r_bayes_regression",
                "r_bayes_correlation", "r_bayes_proportion"):
        assert tid in TEST_REGISTRY, tid
        assert TEST_REGISTRY[tid]["group"] == "Bayesian"
