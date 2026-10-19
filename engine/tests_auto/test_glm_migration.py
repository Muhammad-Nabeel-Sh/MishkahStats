"""Cross-validation for the GLM Python->R migrations.

Mirrors ``test_r_migration.py``: for each migrated generalized linear model we
run the R action and a statsmodels reference implementation on the *same* data
and assert the key statistics agree, then smoke-test the migrated registry
runners end-to-end through ``recipes.run_recipe``.

R-only packages (``nnet`` for multinomial, ``MASS`` for ordinal / negative
binomial) are skip-gated so a partial R bundle never breaks the suite.
"""

from pathlib import Path

import numpy as np
import pytest

import r_bridge
import recipes
from datasets import DatasetManager


# ── fixtures / gating ────────────────────────────────────────────────────────
@pytest.fixture(scope="module")
def manager(tmp_path_factory):
    return DatasetManager(data_dir=str(tmp_path_factory.mktemp("glm_migrate")))


def _bundled_library() -> Path | None:
    try:
        lib = Path(r_bridge.ENGINE_DIR) / "r" / r_bridge.platform_key() / "library"
    except Exception:  # pragma: no cover — defensive
        return None
    return lib if lib.is_dir() else None


def _pkg_available(name: str) -> bool:
    """True when ``name`` is installed in the active R runtime.

    The bridge only reports a curated set of packages via
    ``r_packages_installed``, so prefer a direct look in the bundled library
    (which is where base/recommended packages such as MASS also live).
    """
    if not r_bridge.r_available():
        return False
    lib = _bundled_library()
    if lib is not None:
        return (lib / name).is_dir()
    return name in (r_bridge.r_packages_installed() or {})


R_OK = r_bridge.r_available()
NNET_OK = _pkg_available("nnet")
MASS_OK = _pkg_available("MASS")

requires_r = pytest.mark.skipif(not R_OK, reason="R runtime unavailable")


def _first(v):
    """jsonlite unboxes length-1 vectors to scalars; normalise both shapes."""
    if isinstance(v, (list, tuple)):
        return v[0] if v else None
    return v


def _payload(x, y, **extra):
    """Build the role-keyed payload the R bridge hands to an action."""
    xl = np.asarray(x).tolist()
    yl = np.asarray(y).tolist()
    return {
        "data": {"dv": yl, "predictor": xl, "y": yl, "x": xl},
        "roles": {"dv": ["y"], "predictor": ["x"]},
        "alpha": 0.05,
        **extra,
    }


GLM_IDS = ("logistic_regression", "multinomial_logistic", "ordinal_logistic",
           "poisson_regression", "negative_binomial_regression")


def test_migrated_entries_are_flagged():
    from analyzer import TEST_REGISTRY

    for tid in GLM_IDS:
        assert TEST_REGISTRY[tid].get("r_migrated") is True, tid
        assert callable(TEST_REGISTRY[tid]["run"])


# ── cross-checks against statsmodels ─────────────────────────────────────────
@requires_r
def test_logistic_r_matches_statsmodels():
    import statsmodels.api as sm

    rng = np.random.default_rng(101)
    x = rng.normal(0, 1, 250)
    p = 1 / (1 + np.exp(-(0.35 + 0.85 * x)))
    y = (rng.random(250) < p).astype(int)
    ref = sm.Logit(y, sm.add_constant(x)).fit(disp=False)

    r = r_bridge.run_r("logistic_regression", _payload(x, y))
    assert r["n"] == len(x)
    assert r["estimate"][0] == pytest.approx(ref.params[0], rel=1e-6)
    assert r["estimate"][1] == pytest.approx(ref.params[1], rel=1e-6)
    assert r["se"][1] == pytest.approx(ref.bse[1], rel=1e-6)
    assert r["z"][1] == pytest.approx(ref.tvalues[1], rel=1e-6)
    assert r["p"][1] == pytest.approx(ref.pvalues[1], rel=1e-4)
    assert r["or"][1] == pytest.approx(np.exp(ref.params[1]), rel=1e-6)
    assert r["aic"] == pytest.approx(ref.aic, rel=1e-6)
    assert r["mcfadden"] == pytest.approx(1 - ref.llf / ref.llnull, rel=1e-6)


@requires_r
def test_poisson_r_matches_statsmodels():
    import statsmodels.api as sm

    rng = np.random.default_rng(102)
    x = rng.normal(0, 1, 250)
    y = rng.poisson(np.exp(0.4 + 0.45 * x)).astype(float)
    ref = sm.GLM(y, sm.add_constant(x), family=sm.families.Poisson()).fit()

    r = r_bridge.run_r("poisson_regression", _payload(x, y))
    assert r["estimate"][0] == pytest.approx(ref.params[0], rel=1e-6)
    assert r["estimate"][1] == pytest.approx(ref.params[1], rel=1e-6)
    assert r["se"][1] == pytest.approx(ref.bse[1], rel=1e-6)
    assert r["z"][1] == pytest.approx(ref.tvalues[1], rel=1e-6)
    assert r["p"][1] == pytest.approx(ref.pvalues[1], rel=1e-6)
    assert r["irr"][1] == pytest.approx(np.exp(ref.params[1]), rel=1e-6)
    assert r["aic"] == pytest.approx(ref.aic, rel=1e-6)
    assert r["deviance"] == pytest.approx(ref.deviance, rel=1e-6)
    assert r["pearson"] == pytest.approx(ref.pearson_chi2, rel=1e-6)


@requires_r
@pytest.mark.skipif(not NNET_OK, reason="nnet not installed")
def test_multinomial_r_matches_statsmodels():
    import pandas as pd
    import statsmodels.api as sm

    rng = np.random.default_rng(103)
    x = rng.normal(0, 1, 300)
    y = np.array(["a", "b", "c"])[np.digitize(x + rng.normal(0, 1, 300), [-0.5, 0.5])]
    ycat = pd.Categorical(y, categories=["a", "b", "c"])
    ref = sm.MNLogit(ycat, sm.add_constant(x)).fit(disp=False, maxiter=200)

    r = r_bridge.run_r("multinomial_logistic", _payload(x, y))
    rows = r["rows"]
    assert [row["category"] for row in rows] == ["b", "c"]
    assert len(rows) == ref.params.shape[1]  # J-1 non-reference categories
    for i, row in enumerate(rows):
        # statsmodels MNLogit.params is (K regressors, J-1 categories).
        assert row["estimate"][0] == pytest.approx(ref.params[0, i], rel=1e-6)
        assert row["estimate"][1] == pytest.approx(ref.params[1, i], rel=1e-6)
        assert row["se"][1] == pytest.approx(ref.bse[1, i], rel=1e-6)
        assert row["p"][1] == pytest.approx(ref.pvalues[1, i], rel=1e-6)
    assert r["aic"] == pytest.approx(ref.aic, rel=1e-6)
    assert r["n"] == len(x)


@requires_r
@pytest.mark.skipif(not MASS_OK, reason="MASS not installed")
def test_ordinal_r_matches_statsmodels():
    from statsmodels.miscmodels.ordinal_model import OrderedModel

    rng = np.random.default_rng(104)
    x = rng.normal(0, 1, 400)
    y = np.clip(np.digitize(x + rng.normal(0, 1, 400), [-0.5, 0.5]), 0, 2)
    ref = OrderedModel(y, x.reshape(-1, 1), distr="logit").fit(method="bfgs", disp=False)

    r = r_bridge.run_r("ordinal_logistic", _payload(x, y))
    # statsmodels reports the first cut point directly but subsequent ones as
    # log-increments, so only the slope is directly comparable.
    assert _first(r["estimate"]) == pytest.approx(ref.params[0], rel=1e-4)
    assert _first(r["se"]) == pytest.approx(ref.bse[0], rel=1e-4)
    assert _first(r["p"]) == pytest.approx(ref.pvalues[0], rel=1e-3)
    assert r["loglik"] == pytest.approx(ref.llf, rel=1e-5)
    assert r["aic"] == pytest.approx(ref.aic, rel=1e-5)


@requires_r
@pytest.mark.skipif(not MASS_OK, reason="MASS not installed")
def test_negbin_r_matches_statsmodels():
    import statsmodels.api as sm

    rng = np.random.default_rng(105)
    x = rng.normal(0, 1, 400)
    mu = np.exp(0.5 + 0.5 * x)
    y = rng.negative_binomial(1 / 0.6, 1 / (1 + 0.6 * mu)).astype(float)
    ref = sm.NegativeBinomial(y, sm.add_constant(x)).fit(disp=False)

    r = r_bridge.run_r("negative_binomial_regression", _payload(x, y))
    assert r["estimate"][0] == pytest.approx(ref.params[0], rel=1e-4)
    assert r["estimate"][1] == pytest.approx(ref.params[1], rel=1e-4)
    # MASS::glm.nb conditions its SEs on the estimated theta, so they differ
    # from statsmodels by ~2%; the coefficients/dispersion agree tightly.
    assert r["dispersion"] == pytest.approx(ref.params[2], rel=1e-4)
    assert r["theta"] == pytest.approx(1 / ref.params[2], rel=1e-4)
    assert r["aic"] == pytest.approx(ref.aic, rel=1e-4)
    assert r["ll"] == pytest.approx(ref.llf, rel=1e-4)


# ── end-to-end smoke tests through the registry ──────────────────────────────
@requires_r
@pytest.mark.parametrize("test_id,dataset_id,params", [
    ("logistic_regression", "pima_diabetes",
     {"dv": "outcome", "predictor": "glucose"}),
    pytest.param("multinomial_logistic", "iris",
                 {"dv": "Species", "predictor": "Sepal.Length"},
                 marks=pytest.mark.skipif(not NNET_OK, reason="nnet not installed")),
    pytest.param("ordinal_logistic", "iris",
                 {"dv": "Species", "predictor": "Sepal.Length"},
                 marks=pytest.mark.skipif(not MASS_OK, reason="MASS not installed")),
    ("poisson_regression", "mtcars", {"dv": "carb", "predictor": "wt"}),
    pytest.param("negative_binomial_regression", "mtcars",
                 {"dv": "carb", "predictor": "wt"},
                 marks=pytest.mark.skipif(not MASS_OK, reason="MASS not installed")),
])
def test_migrated_runs(manager, test_id, dataset_id, params):
    env = recipes.run_recipe(
        {"kind": "analysis", "test_id": test_id, "dataset_id": dataset_id,
         "params": params},
        manager, record=False,
    )
    assert env["ok"], env.get("error")
    assert env["steps"]
    assert any(b.get("type") == "table" for b in env["blocks"])
