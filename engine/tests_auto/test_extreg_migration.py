"""Cross-validation for the extended-regression Python->R migrations.

For each migrated test we run BOTH the original Python implementation (or the
equivalent statsmodels/scikit-learn estimator) and the R action on the same data
and assert the key statistics agree.  This is the safety net that lets the
migration be trusted: the UI contract stays, and the numbers are verified
against the implementation being replaced.
"""

import numpy as np
import pandas as pd
import pytest

import r_bridge
import recipes
from datasets import DatasetManager, EMBEDDED_DATASETS_DIR

MIGRATED = (
    "penalized_regression",
    "robust_regression",
    "quantile_regression",
    "tobit_regression",
    "beta_regression",
    "zero_inflated_regression",
)


def _r_packages() -> dict:
    """Probe which R packages the extreg handlers need are installed."""
    if not r_bridge.r_available():
        return {}
    try:
        return r_bridge.run_r("extreg_packages", {}).get("installed", {})
    except Exception:  # pragma: no cover — probe must never break collection
        return {}


R_AVAILABLE = r_bridge.r_available()
_PKGS = _r_packages()


def _has(pkg: str) -> bool:
    return bool(_PKGS.get(pkg))


def _skip(pkg: str):
    return pytest.mark.skipif(
        not R_AVAILABLE or not _has(pkg),
        reason=f"R runtime or R package '{pkg}' unavailable",
    )


@pytest.fixture(scope="module")
def manager(tmp_path_factory):
    return DatasetManager(data_dir=str(tmp_path_factory.mktemp("extreg")))


def _payload(data: dict, roles: dict, **opts) -> dict:
    payload = {"data": {k: list(v) for k, v in data.items()}, "roles": roles}
    payload.update(opts)
    return payload


def _cells(res: dict, title_fragment: str) -> dict:
    t = next(b for b in res["blocks"]
             if b.get("type") == "table" and title_fragment in b["title"])
    return {row[0]: row[1:] for row in t["data"]}


def test_extreg_entries_are_flagged():
    from analyzer import TEST_REGISTRY

    for tid in MIGRATED:
        assert TEST_REGISTRY[tid].get("r_migrated") is True, tid
        assert callable(TEST_REGISTRY[tid]["run"])


# ── penalised regression (glmnet) ───────────────────────────────────────────

@_skip("glmnet")
def test_penalized_r_matches_sklearn():
    from sklearn.linear_model import Lasso, Ridge

    rng = np.random.default_rng(1)
    n = 200
    x1 = rng.normal(0, 1, n)
    x2 = rng.normal(0, 1, n)
    y = 1 + 2 * x1 + 0.0 * x2 + rng.normal(0, 1, n)
    X = np.column_stack([x1, x2])
    mean = X.mean(0)
    sd = X.std(0)  # ddof=0, mirroring the Python implementation
    Xs = (X - mean) / sd

    for model, est, alpha in (("ridge", Ridge(alpha=0.5), 0.5),
                              ("lasso", Lasso(alpha=0.05, max_iter=50000), 0.05)):
        est.fit(Xs, y)
        ref = est.coef_ / sd
        r = r_bridge.run_r(
            "penalized_regression",
            _payload({"x1": x1, "x2": x2, "y": y},
                     {"dv": ["y"], "predictors": ["x1", "x2"]},
                     model=model, alpha=alpha, l1_ratio=0.5, standardize=True),
        )
        assert np.allclose(np.array(r["coefs"]), ref, atol=2e-3)

    # Lasso shrinks the irrelevant predictor to (near) zero.
    r = r_bridge.run_r(
        "penalized_regression",
        _payload({"x1": x1, "x2": x2, "y": y},
                 {"dv": ["y"], "predictors": ["x1", "x2"]},
                 model="lasso", alpha=0.05, l1_ratio=0.5, standardize=True),
    )
    got = dict(zip(r["preds"], r["coefs"]))
    assert abs(got["x1"] - 2.0) < 0.3
    assert abs(got["x2"]) < 0.2
    assert len(r["alphas"]) == 30 and len(r["path"]) == 30


# ── robust regression (MASS::rlm) ───────────────────────────────────────────

@_skip("MASS")
def test_robust_r_matches_statsmodels():
    from statsmodels.robust import norms
    from statsmodels.robust.robust_linear_model import RLM

    rng = np.random.default_rng(2)
    n = 200
    x1 = rng.normal(0, 1, n)
    x2 = rng.normal(0, 1, n)
    y = 1 + 2 * x1 + 0.5 * x2 + rng.normal(0, 1, n)
    y[:20] += 25.0  # outliers
    Xc = np.column_stack([np.ones(n), x1, x2])

    norms_map = {
        "huber": norms.HuberT(),
        "tukey": norms.TukeyBiweight(),
        "andrew": norms.AndrewWave(),
        "ramsay": norms.RamsayE(),
        "trimmed": norms.TrimmedMean(),
    }
    for norm, M in norms_map.items():
        res = RLM(y, Xc, M=M).fit()
        r = r_bridge.run_r(
            "robust_regression",
            _payload({"x1": x1, "x2": x2, "y": y},
                     {"dv": ["y"], "predictors": ["x1", "x2"]}, norm=norm),
        )
        assert np.allclose(np.array(r["coefs"]), res.params, atol=1e-3), norm
        assert np.allclose(np.array(r["se"]), res.bse, atol=1e-3), norm
        assert len(r["weights"]) == n


# ── quantile regression (quantreg::rq) ──────────────────────────────────────

def _check_loss(resid: np.ndarray, tau: float) -> float:
    return float(np.sum(resid * (tau - (resid < 0))))


@_skip("quantreg")
def test_quantile_r_matches_statsmodels():
    from statsmodels.regression.quantile_regression import QuantReg

    rng = np.random.default_rng(3)
    n = 250
    x = rng.normal(0, 1, n)
    y = 1 + 2 * x + rng.normal(0, 1, n)
    X = np.column_stack([np.ones(n), x])

    for tau in (0.25, 0.5, 0.75):
        res = QuantReg(y, X).fit(q=tau)
        r = r_bridge.run_r(
            "quantile_regression",
            _payload({"x": x, "y": y}, {"dv": ["y"], "predictors": ["x"]},
                     quantile=tau, alpha=0.05),
        )
        # Quantile-regression optima are not always unique, so compare the
        # minimised check loss (and require R to be at least as good).
        sm_obj = _check_loss(y - X @ res.params, tau)
        r_obj = _check_loss(y - X @ np.array(r["coefs"]), tau)
        assert r_obj <= sm_obj + 1e-6
        assert r_obj == pytest.approx(sm_obj, rel=1e-4, abs=1e-3)
        assert r["pseudo_r2"] == pytest.approx(float(res.prsquared), abs=1e-4)

    # At the median the solution is interior/unique for this data.
    res = QuantReg(y, X).fit(q=0.5)
    r = r_bridge.run_r(
        "quantile_regression",
        _payload({"x": x, "y": y}, {"dv": ["y"], "predictors": ["x"]},
                 quantile=0.5, alpha=0.05),
    )
    assert np.allclose(np.array(r["coefs"]), res.params, atol=1e-3)


# ── Tobit regression (AER::tobit) ───────────────────────────────────────────

@_skip("AER")
def test_tobit_r_matches_python():
    from tests.extended_reg import tobit_regression

    rng = np.random.default_rng(4)
    n = 400
    x = rng.normal(0, 1, n)
    ystar = 1 + 2 * x + rng.normal(0, 1, n)
    y = np.maximum(0.0, ystar)  # left-censored at 0
    df = pd.DataFrame({"x": x, "y": y})

    py = _cells(tobit_regression(df, "ds", "y", ["x"], lower=0.0), "Tobit")
    r = r_bridge.run_r(
        "tobit_regression",
        _payload({"x": x, "y": y}, {"dv": ["y"], "predictors": ["x"]}, lower=0.0),
    )
    got = dict(zip(r["terms"], r["coefs"]))
    for term in ("const", "x", "sigma"):
        assert got[term] == pytest.approx(float(py[term][0]), rel=1e-3, abs=1e-4)
    assert r["n_left"] == int((y <= 0.0).sum())


# ── beta regression (betareg::betareg) ──────────────────────────────────────

@_skip("betareg")
def test_beta_r_matches_python():
    from tests.extended_reg import beta_regression

    rng = np.random.default_rng(5)
    n = 250
    x = rng.normal(0, 1, n)
    mu = 1 / (1 + np.exp(-(0.3 + 0.8 * x)))
    y = np.clip(rng.beta(mu * 5, (1 - mu) * 5), 1e-4, 1 - 1e-4)
    df = pd.DataFrame({"x": x, "y": y})

    py = _cells(beta_regression(df, "ds", "y", ["x"]), "Beta")
    r = r_bridge.run_r(
        "beta_regression",
        _payload({"x": x, "y": y}, {"dv": ["y"], "predictors": ["x"]}),
    )
    got = dict(zip(r["terms"], r["coefs"]))
    for term in ("const", "x"):
        assert got[term] == pytest.approx(float(py[term][0]), rel=1e-3, abs=1e-4)
    assert np.isfinite(r["phi"]) and r["phi"] > 0


# ── zero-inflated regression (pscl::zeroinfl) ───────────────────────────────

@_skip("pscl")
def test_zero_inflated_r_matches_statsmodels():
    from statsmodels.discrete.count_model import ZeroInflatedPoisson

    rng = np.random.default_rng(6)
    n = 300
    x = rng.normal(0, 1, n)
    structural = rng.random(n) < 0.4
    counts = rng.poisson(np.exp(1 + 0.5 * x))
    y = np.where(structural, 0, counts).astype(float)
    X = np.column_stack([np.ones(n), x])
    Z = np.ones((n, 1))

    res = ZeroInflatedPoisson(y, X, exog_infl=Z, inflation="logit").fit(disp=False)
    k_infl = Z.shape[1]
    r = r_bridge.run_r(
        "zero_inflated_regression",
        _payload({"x": x, "y": y},
                 {"dv": ["y"], "predictors": ["x"], "inflate": []}, model="poisson"),
    )
    got = dict(zip(r["terms"], r["coefs"]))
    # statsmodels orders the parameters [inflate..., count...].
    assert got["const"] == pytest.approx(float(res.params[k_infl]), rel=1e-4)
    assert got["x"] == pytest.approx(float(res.params[k_infl + 1]), rel=1e-4)
    assert got["inflate_const"] == pytest.approx(float(res.params[0]), rel=1e-4)
    assert r["loglik"] == pytest.approx(float(res.llf), rel=1e-6)


# ── smoke tests through the recipe pipeline ─────────────────────────────────

SMOKE = [
    ("penalized_regression", "mtcars",
     {"dv": "mpg", "predictors": ["wt", "hp", "disp"], "model": "lasso", "alpha": 0.1},
     "glmnet"),
    ("penalized_regression", "mtcars",
     {"dv": "mpg", "predictors": ["wt", "hp", "disp"], "model": "elasticnet",
      "alpha": 0.1, "l1_ratio": 0.7}, "glmnet"),
    ("robust_regression", "mtcars",
     {"dv": "mpg", "predictors": ["wt", "hp"], "norm": "huber"}, "MASS"),
    ("quantile_regression", "mtcars",
     {"dv": "mpg", "predictors": ["wt"], "quantile": 0.5}, "quantreg"),
    ("tobit_regression", "pima_diabetes",
     {"dv": "insulin", "predictors": ["glucose"], "lower": 0.0}, "AER"),
    ("zero_inflated_regression", "pima_diabetes",
     {"dv": "pregnancies", "predictors": ["glucose"], "model": "poisson"}, "pscl"),
    ("zero_inflated_regression", "pima_diabetes",
     {"dv": "pregnancies", "predictors": ["glucose"], "model": "negbin"}, "pscl"),
]


@pytest.mark.parametrize("test_id,dataset_id,params,pkg", SMOKE)
def test_extreg_migrated_runs(manager, test_id, dataset_id, params, pkg):
    if not R_AVAILABLE:
        pytest.skip("R runtime unavailable")
    if not _has(pkg):
        pytest.skip(f"R package '{pkg}' not installed")
    env = recipes.run_recipe(
        {"kind": "analysis", "test_id": test_id, "dataset_id": dataset_id,
         "params": params},
        manager, record=False,
    )
    assert env["ok"], env.get("error")
    assert env["steps"]
    assert any(b.get("type") == "table" for b in env["blocks"])


def test_beta_migrated_run(manager):
    if not R_AVAILABLE:
        pytest.skip("R runtime unavailable")
    if not _has("betareg"):
        pytest.skip("R package 'betareg' not installed")
    # No builtin dataset has a column strictly inside (0, 1): derive a proportion
    # from the builtin pima_diabetes glucose values.
    base = pd.read_csv(EMBEDDED_DATASETS_DIR / "pima_diabetes.csv")
    prop = ((base["glucose"].astype(float) - 40.0) / 200.0).clip(0.001, 0.999)
    derived = pd.DataFrame({"prop": prop, "bmi": base["bmi"].astype(float)})
    dataset_id = manager.register_dataframe(derived, "beta_prop")

    env = recipes.run_recipe(
        {"kind": "analysis", "test_id": "beta_regression", "dataset_id": dataset_id,
         "params": {"dv": "prop", "predictors": ["bmi"]}},
        manager, record=False,
    )
    assert env["ok"], env.get("error")
    assert env["steps"]
    assert any(b.get("type") == "table" for b in env["blocks"])
