"""Tests for the multivariate (MANCOVA / RM-MANOVA) + Cox martingale domain."""

import pytest

import r_bridge
import recipes
from datasets import DatasetManager


def _pkgs_available(*names: str) -> bool:
    try:
        installed = r_bridge.r_packages_installed()
    except Exception:
        return False
    return all(name in installed for name in names)


_HAS_CAR = _pkgs_available("car")
_HAS_SURVIVAL = _pkgs_available("survival")


@pytest.fixture(scope="module")
def manager(tmp_path_factory):
    return DatasetManager(data_dir=str(tmp_path_factory.mktemp("multivar")))


def _run(manager, test_id, dataset_id, params):
    return recipes.run_recipe(
        {"kind": "analysis", "test_id": test_id, "dataset_id": dataset_id, "params": params},
        manager, record=False,
    )


def test_registered():
    from analyzer import TEST_REGISTRY

    for tid in ("r_mancova", "r_rm_manova", "r_martingale_residuals"):
        assert tid in TEST_REGISTRY, tid
    assert TEST_REGISTRY["r_mancova"]["group"] == "Compare Groups"
    assert TEST_REGISTRY["r_rm_manova"]["category"] == "Parametric"
    assert TEST_REGISTRY["r_martingale_residuals"]["group"] == "Advanced / Specialized"


def test_details_present():
    from registry_details import REGISTRY_DETAILS

    for tid in ("r_mancova", "r_rm_manova", "r_martingale_residuals"):
        assert tid in REGISTRY_DETAILS, tid
        assert REGISTRY_DETAILS[tid].get("objective")


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
@pytest.mark.skipif(not _HAS_CAR, reason="car not installed")
def test_mancova(manager):
    env = _run(manager, "r_mancova", "iris", {
        "dvs": ["Sepal.Length", "Petal.Length"],
        "group": "Species",
        "covariates": ["Sepal.Width"],
    })
    assert env["ok"], env.get("error")
    assert env["blocks"]
    assert env["steps"]


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
@pytest.mark.skipif(not _HAS_CAR, reason="car not installed")
def test_rm_manova(manager):
    env = _run(manager, "r_rm_manova", "iris", {
        "measures": ["Sepal.Length", "Petal.Length", "Sepal.Width"],
        "group": "Species",
    })
    assert env["ok"], env.get("error")
    assert env["blocks"]
    assert env["steps"]


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
@pytest.mark.skipif(not _HAS_SURVIVAL, reason="survival not installed")
def test_martingale_residuals(manager):
    env = _run(manager, "r_martingale_residuals", "lung", {
        "time": "time",
        "status": "status",
        "predictors": ["age", "sex"],
    })
    assert env["ok"], env.get("error")
    assert env["blocks"]
    assert env["steps"]
