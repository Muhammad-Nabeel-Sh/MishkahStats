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
              "bayes_correlation", "bayes_proportion",
              "bayes_ttest_directional", "bayes_contingency",
              "bayes_regression_subsets", "bayes_general",
              "bayes_meta_ttest", "bayes_mixed"):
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


def test_bayes_ttest_directional(manager):
    env = _run(manager, "r_bayes_ttest_directional", "iris",
               {"x": "Sepal.Length", "direction": "greater", "iterations": 2000})
    assert env["ok"], env.get("error")
    assert env["blocks"]
    assert any(b.get("type") == "table" and "Bayes factor" in b["title"] for b in env["blocks"])
    assert any(b.get("type") == "table" and "Posterior" in b["title"] for b in env["blocks"])


def test_bayes_ttest_directional_two_sample(manager):
    env = _run(manager, "r_bayes_ttest_directional", "iris",
               {"x": "Sepal.Length", "y": "Sepal.Width",
                "direction": "less", "iterations": 2000})
    assert env["ok"], env.get("error")
    assert env["blocks"]


def test_bayes_contingency(manager):
    env = _run(manager, "r_bayes_contingency", "mtcars",
               {"row": "cyl", "col": "am", "sampling": "jointMulti",
                "iterations": 2000})
    assert env["ok"], env.get("error")
    assert env["blocks"]
    assert any(b.get("type") == "table" and "Bayes factor" in b["title"] for b in env["blocks"])


def test_bayes_regression_subsets(manager):
    env = _run(manager, "r_bayes_regression_subsets", "mtcars",
               {"dv": "mpg", "predictors": ["wt", "hp"], "iterations": 2000})
    assert env["ok"], env.get("error")
    assert env["blocks"]
    assert any(b.get("type") == "table" and "subsets" in b["title"].lower()
               for b in env["blocks"])


def test_bayes_general(manager):
    env = _run(manager, "r_bayes_general", "mtcars",
               {"dv": "mpg", "predictors": ["wt", "hp"], "iterations": 2000})
    assert env["ok"], env.get("error")
    assert env["blocks"]
    assert any(b.get("type") == "table" and "inclusion" in b["title"].lower()
               for b in env["blocks"])


def test_bayes_meta_ttest(manager):
    env = _run(manager, "r_bayes_meta_ttest", "iris",
               {"t": "2.1,1.8,3.2,0.5", "n": "20,25,30,15", "iterations": 2000})
    assert env["ok"], env.get("error")
    assert env["blocks"]
    assert any(b.get("type") == "table" and "Bayes factor" in b["title"] for b in env["blocks"])
    assert any(b.get("type") == "table" and "Posterior" in b["title"] for b in env["blocks"])


def test_bayes_mixed(manager):
    env = _run(manager, "r_bayes_mixed", "mtcars",
               {"dv": "mpg", "predictors": ["wt"], "random": "cyl", "iterations": 2000})
    assert env["ok"], env.get("error")
    assert env["blocks"]
    assert any(b.get("type") == "table" and "Posterior" in b["title"] for b in env["blocks"])


def test_bayes_registered_in_registry():
    from analyzer import TEST_REGISTRY

    for tid in ("r_bayes_ttest", "r_bayes_anova", "r_bayes_regression",
                "r_bayes_correlation", "r_bayes_proportion",
                "r_bayes_ttest_directional", "r_bayes_contingency",
                "r_bayes_regression_subsets", "r_bayes_general",
                "r_bayes_meta_ttest", "r_bayes_mixed"):
        assert tid in TEST_REGISTRY, tid
        assert TEST_REGISTRY[tid]["group"] == "Bayesian"
