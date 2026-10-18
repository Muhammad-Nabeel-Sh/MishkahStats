"""Tests for the ordinal association / stratified categorical (R) domain."""

import pytest

import r_bridge
import recipes
from datasets import DatasetManager

_TEST_IDS = (
    "r_goodman_kruskal_gamma",
    "r_somers_d",
    "r_kendall_tau_c",
    "r_yule_q",
    "r_yule_y",
    "r_bhapkar",
    "r_lehmacher",
    "r_woolf",
    "r_exact_rxc",
    "r_zelen_test",
    "r_tarone_breslow_day",
)


def _pkg_available(name: str) -> bool:
    try:
        return name in r_bridge.r_packages_installed()
    except Exception:
        return False


def _desctools_available() -> bool:
    return _pkg_available("DescTools")


def _exact_available() -> bool:
    return _pkg_available("Exact")


def _nsm3_available() -> bool:
    return _pkg_available("NSM3")


@pytest.fixture(scope="module")
def manager(tmp_path_factory):
    return DatasetManager(data_dir=str(tmp_path_factory.mktemp("assoc")))


def _run(manager, test_id, dataset_id, params):
    return recipes.run_recipe(
        {"kind": "analysis", "test_id": test_id, "dataset_id": dataset_id, "params": params},
        manager, record=False,
    )


def _run_strata(test_id):
    """Synthetic 2x2x2 stratified table with all cells non-zero."""
    import pandas as pd
    from analyzer import TEST_REGISTRY

    data = [
        (0, 0, 0, 10), (0, 1, 0, 20), (1, 0, 0, 15), (1, 1, 0, 8),
        (0, 0, 1, 12), (0, 1, 1, 18), (1, 0, 1, 22), (1, 1, 1, 6),
    ]
    rows = []
    for r, c, s, n in data:
        rows += [{"row": r, "col": c, "strata": s}] * n
    df = pd.DataFrame(rows)
    return TEST_REGISTRY[test_id]["run"](
        df=df, dataset_id=None, row="row", col="col", strata="strata"
    )


def test_registered():
    from analyzer import TEST_REGISTRY

    for tid in _TEST_IDS:
        assert tid in TEST_REGISTRY, tid
    assert TEST_REGISTRY["r_goodman_kruskal_gamma"]["group"] == "Association & Regression"
    assert TEST_REGISTRY["r_bhapkar"]["group"] == "Compare Groups"


def test_details_present():
    from registry_details import REGISTRY_DETAILS

    for tid in _TEST_IDS:
        detail = REGISTRY_DETAILS.get(tid)
        assert detail, f"missing catalog page: {tid}"
        for key in ("name", "objective", "explanation", "formula",
                    "decision_rules", "core_assumptions", "interpretation",
                    "example", "realworld_apps"):
            assert detail.get(key), (tid, key)


# ── ordinal association coefficients ────────────────────────────────────────

@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
@pytest.mark.skipif(not _desctools_available(), reason="DescTools not installed")
def test_goodman_kruskal_gamma(manager):
    env = _run(manager, "r_goodman_kruskal_gamma", "mtcars", {"x": "cyl", "y": "gear"})
    assert env["ok"], env.get("error")
    assert env["blocks"]
    assert env["steps"]


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
@pytest.mark.skipif(not _desctools_available(), reason="DescTools not installed")
def test_somers_d(manager):
    env = _run(manager, "r_somers_d", "mtcars",
               {"x": "cyl", "y": "gear", "direction": "column"})
    assert env["ok"], env.get("error")
    assert env["blocks"]
    assert env["steps"]


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
@pytest.mark.skipif(not _desctools_available(), reason="DescTools not installed")
def test_kendall_tau_c(manager):
    env = _run(manager, "r_kendall_tau_c", "mtcars", {"x": "cyl", "y": "gear"})
    assert env["ok"], env.get("error")
    assert env["blocks"]


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
@pytest.mark.skipif(not _desctools_available(), reason="DescTools not installed")
def test_yule_q(manager):
    env = _run(manager, "r_yule_q", "mtcars", {"row": "am", "col": "vs"})
    assert env["ok"], env.get("error")
    assert env["blocks"]


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
@pytest.mark.skipif(not _desctools_available(), reason="DescTools not installed")
def test_yule_y(manager):
    env = _run(manager, "r_yule_y", "mtcars", {"row": "am", "col": "vs"})
    assert env["ok"], env.get("error")
    assert env["blocks"]


# ── paired / stratified categorical tests ───────────────────────────────────

@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
@pytest.mark.skipif(not _desctools_available(), reason="DescTools not installed")
def test_bhapkar(manager):
    env = _run(manager, "r_bhapkar", "mtcars", {"row": "cyl", "col": "gear"})
    assert env["ok"], env.get("error")
    assert env["blocks"]
    assert env["steps"]


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
@pytest.mark.skipif(not _desctools_available(), reason="DescTools not installed")
def test_lehmacher(manager):
    env = _run(manager, "r_lehmacher", "mtcars", {"row": "cyl", "col": "gear"})
    assert env["ok"], env.get("error")
    assert env["blocks"]


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
@pytest.mark.skipif(not _desctools_available(), reason="DescTools not installed")
def test_woolf(manager):
    env = _run(manager, "r_woolf", "mtcars",
               {"row": "am", "col": "vs", "strata": "cyl"})
    assert env["ok"], env.get("error")
    assert env["blocks"]


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
@pytest.mark.skipif(not _exact_available(), reason="Exact not installed")
def test_exact_rxc(manager):
    env = _run(manager, "r_exact_rxc", "mtcars", {"row": "am", "col": "vs"})
    assert env["ok"], env.get("error")
    assert env["blocks"]
    assert env["steps"]


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
@pytest.mark.skipif(not _nsm3_available(), reason="NSM3 not installed")
def test_zelen_test():
    res = _run_strata("r_zelen_test")
    assert any(b.get("type") == "table" for b in res["blocks"])


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
@pytest.mark.skipif(not _desctools_available(), reason="DescTools not installed")
def test_tarone_breslow_day():
    res = _run_strata("r_tarone_breslow_day")
    assert any(b.get("type") == "table" for b in res["blocks"])
