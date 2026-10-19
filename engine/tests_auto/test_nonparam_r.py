"""Tests for the extended non-parametric (R-backed) domain."""

import pytest

import r_bridge
import recipes
from datasets import DatasetManager


NONPARAM_TEST_IDS = [
    "r_bws_test",
    "r_siegel_tukey",
    "r_moses_test",
    "r_conover_squared_ranks",
    "r_fligner_policello",
    "r_exact_wilcoxon",
    "r_cox_stuart",
    "r_pitman_morgan",
    "r_brown_forsythe_anova",
    "r_alexander_govern",
    "r_van_der_waerden",
    "r_k_sample_ad",
    "r_quade",
    "r_durbin",
    "r_skillings_mack",
    "r_cvm_two_sample",
    "r_epps_singleton",
    "r_zhang_two_sample",
]

# test_id -> CRAN packages the handler needs.
_PACKAGES = {
    "r_bws_test": ("BWStest",),
    "r_siegel_tukey": ("DescTools",),
    "r_moses_test": ("DescTools",),
    "r_conover_squared_ranks": ("coin",),
    "r_fligner_policello": (),
    "r_exact_wilcoxon": ("coin",),
    "r_cox_stuart": ("randtests",),
    "r_pitman_morgan": (),
    "r_brown_forsythe_anova": ("onewaytests",),
    "r_alexander_govern": ("onewaytests",),
    "r_van_der_waerden": ("PMCMRplus",),
    "r_k_sample_ad": ("kSamples",),
    "r_quade": ("coin",),
    "r_durbin": ("PMCMRplus",),
    "r_skillings_mack": ("PMCMRplus",),
    "r_cvm_two_sample": ("twosamples",),
    "r_epps_singleton": ("MASS",),
    "r_zhang_two_sample": (),
}


def _packages_available(*pkgs) -> bool:
    if not pkgs:
        return True
    try:
        installed = r_bridge.r_packages_installed()
    except Exception:
        return False
    return all(p in installed for p in pkgs)


def _gate(test_id: str):
    pkgs = _PACKAGES[test_id]
    return [
        pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable"),
        pytest.mark.skipif(not _packages_available(*pkgs),
                           reason="missing R package(s): " + ", ".join(pkgs)),
    ]


@pytest.fixture(scope="module")
def manager(tmp_path_factory):
    return DatasetManager(data_dir=str(tmp_path_factory.mktemp("nonparam")))


def _run(manager, test_id, dataset_id, params):
    return recipes.run_recipe(
        {"kind": "analysis", "test_id": test_id, "dataset_id": dataset_id,
         "params": params},
        manager, record=False,
    )


def test_registered():
    from analyzer import TEST_REGISTRY

    for tid in NONPARAM_TEST_IDS:
        assert tid in TEST_REGISTRY, tid
        assert TEST_REGISTRY[tid]["group"] == "Compare Groups", tid
        assert TEST_REGISTRY[tid]["kind"] == "r", tid


def test_details_present():
    from registry_details import REGISTRY_DETAILS

    for tid in NONPARAM_TEST_IDS:
        detail = REGISTRY_DETAILS.get(tid)
        assert detail, f"missing detail page for {tid}"
        for key in ("objective", "dependent_var", "independent_var", "groups",
                    "relation", "distribution", "explanation", "formula"):
            assert key in detail, (tid, key)


# ── two-sample location / scale ─────────────────────────────────────────────

@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
@pytest.mark.skipif(not _packages_available("BWStest"), reason="BWStest not installed")
def test_bws_test(manager):
    env = _run(manager, "r_bws_test", "iris",
               {"x": "Sepal.Length", "y": "Petal.Length"})
    assert env["ok"], env.get("error")
    assert env["blocks"]


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
@pytest.mark.skipif(not _packages_available("DescTools"), reason="DescTools not installed")
def test_siegel_tukey(manager):
    env = _run(manager, "r_siegel_tukey", "iris",
               {"x": "Sepal.Length", "y": "Petal.Length"})
    assert env["ok"], env.get("error")
    assert env["blocks"]


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
@pytest.mark.skipif(not _packages_available("DescTools"), reason="DescTools not installed")
def test_moses_test(manager):
    env = _run(manager, "r_moses_test", "iris",
               {"x": "Sepal.Length", "y": "Petal.Length"})
    assert env["ok"], env.get("error")
    assert env["blocks"]


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
@pytest.mark.skipif(not _packages_available("coin"), reason="coin not installed")
def test_conover_squared_ranks(manager):
    env = _run(manager, "r_conover_squared_ranks", "iris",
               {"x": "Sepal.Length", "y": "Petal.Length"})
    assert env["ok"], env.get("error")
    assert env["blocks"]


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
@pytest.mark.skipif(not _packages_available("coin"), reason="coin not installed")
def test_exact_wilcoxon(manager):
    env = _run(manager, "r_exact_wilcoxon", "mtcars",
               {"x": "mpg", "g": "am"})
    assert env["ok"], env.get("error")
    assert env["blocks"]


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
@pytest.mark.skipif(not _packages_available("randtests"), reason="randtests not installed")
def test_cox_stuart(manager):
    env = _run(manager, "r_cox_stuart", "mtcars", {"x": "mpg"})
    assert env["ok"], env.get("error")
    assert env["blocks"]


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_pitman_morgan(manager):
    env = _run(manager, "r_pitman_morgan", "iris",
               {"x": "Sepal.Length", "y": "Petal.Length"})
    assert env["ok"], env.get("error")
    assert env["blocks"]


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_fligner_policello(manager):
    env = _run(manager, "r_fligner_policello", "iris",
               {"x": "Sepal.Length", "y": "Petal.Length"})
    assert env["ok"], env.get("error")
    assert env["blocks"]


# ── k-sample ────────────────────────────────────────────────────────────────

@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
@pytest.mark.skipif(not _packages_available("onewaytests"), reason="onewaytests not installed")
def test_brown_forsythe_anova(manager):
    env = _run(manager, "r_brown_forsythe_anova", "iris",
               {"dv": "Sepal.Length", "group": "Species"})
    assert env["ok"], env.get("error")
    assert env["blocks"]


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
@pytest.mark.skipif(not _packages_available("onewaytests"), reason="onewaytests not installed")
def test_alexander_govern(manager):
    env = _run(manager, "r_alexander_govern", "iris",
               {"dv": "Sepal.Length", "group": "Species"})
    assert env["ok"], env.get("error")
    assert env["blocks"]


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
@pytest.mark.skipif(not _packages_available("PMCMRplus"), reason="PMCMRplus not installed")
def test_van_der_waerden(manager):
    env = _run(manager, "r_van_der_waerden", "iris",
               {"dv": "Sepal.Length", "group": "Species"})
    assert env["ok"], env.get("error")
    assert env["blocks"]


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
@pytest.mark.skipif(not _packages_available("kSamples"), reason="kSamples not installed")
def test_k_sample_ad(manager):
    env = _run(manager, "r_k_sample_ad", "iris",
               {"dv": "Sepal.Length", "group": "Species"})
    assert env["ok"], env.get("error")
    assert env["blocks"]


def _blocks_df():
    """Synthetic complete-block data (keeps the tests self-contained)."""
    import pandas as pd

    rows = []
    for b in range(1, 9):
        for g, base in zip(("A", "B", "C"), (1.0, 2.0, 3.0)):
            rows.append({"dv": base + 0.1 * b, "group": g, "block": f"b{b}"})
    return pd.DataFrame(rows)


def _run_blocked(test_id):
    from analyzer import TEST_REGISTRY

    return TEST_REGISTRY[test_id]["run"](
        df=_blocks_df(), dataset_id=None, dv="dv", group="group", block="block"
    )


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
@pytest.mark.skipif(not _packages_available("coin"), reason="coin not installed")
def test_quade():
    res = _run_blocked("r_quade")
    assert any(b.get("type") == "table" for b in res["blocks"])


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
@pytest.mark.skipif(not _packages_available("PMCMRplus"), reason="PMCMRplus not installed")
def test_durbin():
    res = _run_blocked("r_durbin")
    assert any(b.get("type") == "table" for b in res["blocks"])


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
@pytest.mark.skipif(not _packages_available("PMCMRplus"), reason="PMCMRplus not installed")
def test_skillings_mack():
    res = _run_blocked("r_skillings_mack")
    assert any(b.get("type") == "table" for b in res["blocks"])


# ── omnibus two-sample distribution tests ───────────────────────────────────

@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
@pytest.mark.skipif(not _packages_available("twosamples"), reason="twosamples not installed")
def test_cvm_two_sample(manager):
    env = _run(manager, "r_cvm_two_sample", "iris",
               {"x": "Sepal.Length", "y": "Petal.Length", "nboot": 200})
    assert env["ok"], env.get("error")
    assert env["blocks"]


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_epps_singleton(manager):
    env = _run(manager, "r_epps_singleton", "iris",
               {"x": "Sepal.Length", "y": "Petal.Length", "nboot": 150})
    assert env["ok"], env.get("error")
    assert env["blocks"]


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_zhang_two_sample(manager):
    env = _run(manager, "r_zhang_two_sample", "iris",
               {"x": "Sepal.Length", "y": "Petal.Length", "nboot": 200})
    assert env["ok"], env.get("error")
    assert env["blocks"]

def test_hypothesis_callout_wraps_latex_in_math_delimiters():
    """Result callouts render through RichText, which does not auto-wrap math."""
    from nonparam_methods import assemble

    out = assemble(
        "bws_test",
        {"p_value": 0.01, "statistic": 1.23, "statistic_name": "B"},
        {"alpha": 0.05},
    )
    hyp = [
        b for b in out["blocks"]
        if b.get("type") == "info" and "H_0" in b.get("content", "")
    ]
    assert len(hyp) == 1
    assert hyp[0]["content"].startswith("$$")
    assert hyp[0]["content"].endswith("$$")
