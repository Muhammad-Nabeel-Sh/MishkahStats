"""Tests for the trend / time-series / circular domain (R-backed)."""

import pytest

import r_bridge
import recipes
from datasets import DatasetManager

_TREND_IDS = (
    "r_seasonal_mann_kendall",
    "r_theil_sen",
    "r_phillips_perron",
    "r_buishand",
    "r_snht",
    "r_rayleigh_test",
    "r_watson_u2",
)


def _packages_available(*names: str) -> bool:
    try:
        installed = r_bridge.r_packages_installed()
    except Exception:
        return False
    return all(name in installed for name in names)


@pytest.fixture(scope="module")
def manager(tmp_path_factory):
    return DatasetManager(data_dir=str(tmp_path_factory.mktemp("trend")))


def _run(manager, test_id, dataset_id, params):
    return recipes.run_recipe(
        {"kind": "analysis", "test_id": test_id, "dataset_id": dataset_id, "params": params},
        manager, record=False,
    )


def test_registered():
    from analyzer import TEST_REGISTRY

    for tid in _TREND_IDS:
        assert tid in TEST_REGISTRY, tid
        assert TEST_REGISTRY[tid]["group"] == "Advanced / Specialized", tid
        assert TEST_REGISTRY[tid]["sub"] == "Time Series", tid


def test_detail_pages_present():
    from registry_details import REGISTRY_DETAILS

    for tid in _TREND_IDS:
        assert tid in REGISTRY_DETAILS, tid
        assert REGISTRY_DETAILS[tid].get("objective") == "Trend / Time Series", tid


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
@pytest.mark.skipif(not _packages_available("trend"), reason="trend not installed")
def test_seasonal_mann_kendall(manager):
    env = _run(manager, "r_seasonal_mann_kendall", "iris",
               {"x": "Sepal.Length", "frequency": 5})
    assert env["ok"], env.get("error")
    assert env["blocks"]


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
@pytest.mark.skipif(not _packages_available("trend"), reason="trend not installed")
def test_theil_sen(manager):
    env = _run(manager, "r_theil_sen", "mtcars",
               {"x": "mpg", "conf_level": 0.95})
    assert env["ok"], env.get("error")
    assert env["blocks"]


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
@pytest.mark.skipif(not _packages_available("tseries"), reason="tseries not installed")
def test_phillips_perron(manager):
    env = _run(manager, "r_phillips_perron", "mtcars",
               {"x": "mpg", "type": "Z(alpha)"})
    assert env["ok"], env.get("error")
    assert env["blocks"]


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
@pytest.mark.skipif(not _packages_available("trend"), reason="trend not installed")
def test_buishand(manager):
    env = _run(manager, "r_buishand", "mtcars", {"x": "mpg", "n_boot": 200})
    assert env["ok"], env.get("error")
    assert env["blocks"]


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
@pytest.mark.skipif(not _packages_available("trend"), reason="trend not installed")
def test_snht(manager):
    env = _run(manager, "r_snht", "mtcars", {"x": "mpg", "n_boot": 200})
    assert env["ok"], env.get("error")
    assert env["blocks"]


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
@pytest.mark.skipif(not _packages_available("circular"), reason="circular not installed")
def test_rayleigh_test(manager):
    env = _run(manager, "r_rayleigh_test", "iris",
               {"x": "Sepal.Length", "units": "degrees"})
    assert env["ok"], env.get("error")
    assert env["blocks"]


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
@pytest.mark.skipif(not _packages_available("circular"), reason="circular not installed")
def test_rayleigh_test_radians(manager):
    env = _run(manager, "r_rayleigh_test", "iris",
               {"x": "Sepal.Length", "units": "radians"})
    assert env["ok"], env.get("error")
    assert env["blocks"]


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
@pytest.mark.skipif(not _packages_available("circular"), reason="circular not installed")
def test_watson_u2(manager):
    env = _run(manager, "r_watson_u2", "iris",
               {"x": "Sepal.Length", "units": "degrees"})
    assert env["ok"], env.get("error")
    assert env["blocks"]
