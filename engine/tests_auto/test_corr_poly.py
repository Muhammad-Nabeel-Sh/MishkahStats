"""Tests for the latent-correlation (polychoric / tetrachoric / polyserial) domain."""

import pytest

import r_bridge
import recipes
from datasets import DatasetManager


def _polycor_available() -> bool:
    try:
        return "polycor" in r_bridge.r_packages_installed()
    except Exception:
        return False


@pytest.fixture(scope="module")
def manager(tmp_path_factory):
    return DatasetManager(data_dir=str(tmp_path_factory.mktemp("polycor")))


def _run(manager, test_id, dataset_id, params):
    return recipes.run_recipe(
        {"kind": "analysis", "test_id": test_id, "dataset_id": dataset_id, "params": params},
        manager, record=False,
    )


def test_registered():
    from analyzer import TEST_REGISTRY

    for tid in ("r_polychoric", "r_tetrachoric", "r_polyserial"):
        assert tid in TEST_REGISTRY, tid
    assert TEST_REGISTRY["r_polychoric"]["group"] == "Association & Regression"
    assert TEST_REGISTRY["r_polychoric"]["category"] == "Correlation"


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
@pytest.mark.skipif(not _polycor_available(), reason="polycor not installed")
def test_polychoric(manager):
    env = _run(manager, "r_polychoric", "mtcars",
               {"x": "cyl", "y": "gear", "ml": "yes"})
    assert env["ok"], env.get("error")
    assert env["blocks"]
    assert env["steps"]


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
@pytest.mark.skipif(not _polycor_available(), reason="polycor not installed")
def test_tetrachoric(manager):
    env = _run(manager, "r_tetrachoric", "mtcars",
               {"x": "am", "y": "vs", "ml": "yes"})
    assert env["ok"], env.get("error")
    assert env["blocks"]


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
@pytest.mark.skipif(not _polycor_available(), reason="polycor not installed")
def test_polyserial(manager):
    env = _run(manager, "r_polyserial", "mtcars",
               {"x": "mpg", "y": "cyl", "ml": "yes"})
    assert env["ok"], env.get("error")
    assert env["blocks"]
