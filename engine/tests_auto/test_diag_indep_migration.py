"""Cross-validation + smoke tests for the diagnostics independence /
autocorrelation / collinearity Python->R migration.

Mirrors ``test_r_migration.py`` and ``test_glm_migration.py``: for each migrated
test we run the R action and an independent reference implementation
(statsmodels / scipy / a numpy re-implementation of the original Python
algorithm) on the *same* data and assert the key statistics agree, then
smoke-test the migrated registry runners end-to-end through
``recipes.run_recipe``.

R-only packages (``lmtest``, ``tseries``, ``trend``, ``car``, ``DescTools``) are
skip-gated so a partial R bundle never breaks the suite.
"""

from pathlib import Path

import numpy as np
import pytest
import scipy.stats as sps

import r_bridge
import recipes
from datasets import DatasetManager


# ── fixtures / gating ────────────────────────────────────────────────────────
@pytest.fixture(scope="module")
def manager(tmp_path_factory):
    return DatasetManager(data_dir=str(tmp_path_factory.mktemp("diag_indep")))


def _bundled_library() -> Path | None:
    try:
        lib = Path(r_bridge.ENGINE_DIR) / "r" / r_bridge.platform_key() / "library"
    except Exception:  # pragma: no cover — defensive
        return None
    return lib if lib.is_dir() else None


def _pkg_available(name: str) -> bool:
    if not r_bridge.r_available():
        return False
    lib = _bundled_library()
    if lib is not None:
        return (lib / name).is_dir()
    return name in (r_bridge.r_packages_installed() or {})


R_OK = r_bridge.r_available()
LMTEST_OK = _pkg_available("lmtest")
TSERIES_OK = _pkg_available("tseries")
TREND_OK = _pkg_available("trend")
CAR_OK = _pkg_available("car")
DESC_OK = _pkg_available("DescTools")

requires_r = pytest.mark.skipif(not R_OK, reason="R runtime unavailable")

MIGRATED_IDS = (
    "durbin_watson", "ljung_box", "breusch_godfrey", "von_neumann",
    "rainbow_test", "reset_test", "chow_test", "kpss", "adf", "pettitt",
    "vif", "tolerance", "condition_index",
)


def test_migrated_entries_are_flagged():
    from analyzer import TEST_REGISTRY

    for tid in MIGRATED_IDS:
        assert TEST_REGISTRY[tid].get("r_migrated") is True, tid
        assert callable(TEST_REGISTRY[tid]["run"])


# ── payload helpers ──────────────────────────────────────────────────────────
def _reg_payload(dv, predictor, **extra):
    """Single-role response + one predictor (real column name ``x``)."""
    return {
        "data": {"dv": list(dv), "predictor": list(predictor), "x": list(predictor)},
        "roles": {"dv": ["y"], "predictor": ["x"]},
        "alpha": 0.05,
        **extra,
    }


def _multi_payload(dv, predictors, **extra):
    """Response + several predictor columns keyed by their real names."""
    data = {"dv": list(dv)}
    roles = {"dv": ["dv"], "predictors": list(predictors)}
    for name, col in predictors.items():
        data[name] = list(col)
    return {"data": data, "roles": roles, "alpha": 0.05, **extra}


def _ols_rss(X, y):
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    return float(np.sum((y - X @ beta) ** 2))


# ── cross-checks ─────────────────────────────────────────────────────────────
@requires_r
@pytest.mark.skipif(not LMTEST_OK, reason="lmtest not installed")
def test_durbin_watson_r_matches_statsmodels():
    import statsmodels.api as sm
    from statsmodels.stats.stattools import durbin_watson as dw_fn

    rng = np.random.default_rng(1)
    x = rng.normal(0, 1, 60)
    y = 0.5 * x + rng.normal(0, 1, 60)
    resid = sm.OLS(y, sm.add_constant(x)).fit().resid
    ref = float(dw_fn(resid))

    r = r_bridge.run_r("durbin_watson", _reg_payload(y, x))
    assert r["n"] == len(x)
    assert r["d"] == pytest.approx(ref, rel=1e-9, abs=1e-12)


@requires_r
def test_ljung_box_r_matches_statsmodels():
    from statsmodels.stats.diagnostic import acorr_ljungbox

    x = np.random.default_rng(2).normal(0, 1, 80)
    lb = acorr_ljungbox(x, lags=[5], return_df=True)
    r = r_bridge.run_r("ljung_box",
                       {"data": {"dv": list(x)}, "roles": {"dv": ["dv"]},
                        "lags": 5, "alpha": 0.05})
    assert r["lags"] == 5 and r["n"] == len(x)
    assert r["q"] == pytest.approx(float(lb["lb_stat"].iloc[0]), rel=1e-9)
    assert r["p_value"] == pytest.approx(float(lb["lb_pvalue"].iloc[0]), rel=1e-9, abs=1e-12)


@requires_r
@pytest.mark.skipif(not LMTEST_OK, reason="lmtest not installed")
def test_breusch_godfrey_r_matches_statsmodels():
    import statsmodels.api as sm
    from statsmodels.stats.diagnostic import acorr_breusch_godfrey

    rng = np.random.default_rng(3)
    x1 = rng.normal(0, 1, 70)
    x2 = rng.normal(0, 1, 70)
    y = 0.4 * x1 - 0.3 * x2 + rng.normal(0, 1, 70)
    model = sm.OLS(y, sm.add_constant(np.column_stack([x1, x2]))).fit()
    lm, lm_p, fv, fv_p = acorr_breusch_godfrey(model, nlags=2)

    r = r_bridge.run_r("breusch_godfrey",
                       _multi_payload(y, {"x1": x1, "x2": x2}, lags=2))
    assert r["lags"] == 2
    assert r["lm"] == pytest.approx(lm, rel=1e-9)
    assert r["f"] == pytest.approx(fv, rel=1e-9)
    assert r["lm_p"] == pytest.approx(lm_p, rel=1e-6, abs=1e-9)
    assert r["f_p"] == pytest.approx(fv_p, rel=1e-6, abs=1e-9)


@requires_r
@pytest.mark.skipif(not DESC_OK, reason="DescTools not installed")
def test_von_neumann_r_matches_formula():
    x = np.random.default_rng(4).normal(0, 1, 50)
    n = len(x)
    v = float(np.sum(np.diff(x) ** 2) / np.sum((x - x.mean()) ** 2))
    var_v = 4 * (n - 2) / (n ** 2 - 1)
    z = (v - 2) / np.sqrt(var_v)
    p = 2 * (1 - sps.norm.cdf(abs(z)))

    r = r_bridge.run_r("von_neumann",
                       {"data": {"dv": list(x)}, "roles": {"dv": ["dv"]}, "alpha": 0.05})
    assert r["n"] == n
    assert r["v"] == pytest.approx(v, rel=1e-9)
    assert r["z"] == pytest.approx(z, rel=1e-9)
    assert r["p_value"] == pytest.approx(p, rel=1e-9, abs=1e-12)


@requires_r
def test_rainbow_r_matches_central_subset_formula():
    rng = np.random.default_rng(5)
    x = rng.normal(0, 1, 60)
    y = 0.5 * x + rng.normal(0, 1, 60)

    order = np.argsort(x)
    xs, ys = x[order], y[order]
    n = len(xs)
    nc = max(n // 3, 3)
    ci = np.arange(nc, n - nc) if 2 * nc < n else np.arange(n)
    X = np.column_stack([np.ones(n), xs])
    rss_full = _ols_rss(X, ys)
    rss_center = _ols_rss(X[ci], ys[ci])
    df1 = n - len(ci)
    df2 = len(ci) - 2 * X.shape[1]
    f = ((rss_full - rss_center) / df1) / (rss_center / df2)
    p = float(1 - sps.f.cdf(f, df1, df2))

    r = r_bridge.run_r("rainbow_test", _reg_payload(y, x))
    assert r["n"] == n
    assert r["f"] == pytest.approx(f, rel=1e-9)
    assert r["p_value"] == pytest.approx(p, rel=1e-9, abs=1e-12)


@requires_r
@pytest.mark.skipif(not LMTEST_OK, reason="lmtest not installed")
def test_reset_r_matches_statsmodels():
    import statsmodels.api as sm
    from statsmodels.stats.diagnostic import linear_reset

    rng = np.random.default_rng(6)
    x = rng.normal(0, 1, 80)
    y = 0.5 * x + 0.6 * x ** 2 + rng.normal(0, 1, 80)
    ref = linear_reset(sm.OLS(y, sm.add_constant(x)).fit(), power=3, use_f=True)

    r = r_bridge.run_r("reset_test",
                       _multi_payload(y, {"x": x}))
    assert r["f"] == pytest.approx(float(ref.statistic), rel=1e-9)
    assert r["p_value"] == pytest.approx(float(ref.pvalue), rel=1e-6, abs=1e-9)


@requires_r
def test_chow_r_matches_pooled_segment_formula():
    rng = np.random.default_rng(7)
    x = rng.normal(0, 1, 64)
    y = np.where(np.arange(64) < 32, 1.0, 3.0) + 0.5 * x + rng.normal(0, 1, 64)
    frac = 0.5
    n = len(x)
    k = 2
    X = np.column_stack([np.ones(n), x])
    brk = int(n * frac)
    rss_p = _ols_rss(X, y)
    r1 = _ols_rss(X[:brk], y[:brk])
    r2 = _ols_rss(X[brk:], y[brk:])
    f = ((rss_p - (r1 + r2)) / k) / ((r1 + r2) / (n - 2 * k))
    p = float(1 - sps.f.cdf(f, k, n - 2 * k))

    r = r_bridge.run_r("chow_test", _reg_payload(y, x, break_frac=frac))
    assert r["brk"] == brk
    assert r["f"] == pytest.approx(f, rel=1e-9)
    assert r["p_value"] == pytest.approx(p, rel=1e-9, abs=1e-12)


@requires_r
@pytest.mark.skipif(not TSERIES_OK, reason="tseries not installed")
def test_kpss_r_matches_statsmodels():
    from statsmodels.tsa.stattools import kpss as kpss_fn

    x = np.random.default_rng(8).normal(0, 1, 80)
    n = len(x)
    lags = int(12 * (n / 100) ** 0.25)  # tseries "long" rule == statsmodels integer
    ref = kpss_fn(x, regression="c", nlags=lags)

    r = r_bridge.run_r("kpss",
                       {"data": {"dv": list(x)}, "roles": {"dv": ["dv"]}, "alpha": 0.05})
    assert r["n"] == n and r["lags"] == lags
    assert r["statistic"] == pytest.approx(float(ref[0]), rel=1e-9)


@requires_r
@pytest.mark.skipif(not TSERIES_OK, reason="tseries not installed")
def test_adf_r_matches_statsmodels():
    from statsmodels.tsa.stattools import adfuller

    x = np.random.default_rng(9).normal(0, 1, 80)
    n = len(x)
    k = int((n - 1) ** (1 / 3))  # tseries::adf.test lag rule
    # tseries::adf.test augments the regression with a deterministic trend.
    ref = adfuller(x, maxlag=k, regression="ct", autolag=None)

    r = r_bridge.run_r("adf",
                       {"data": {"dv": list(x)}, "roles": {"dv": ["dv"]}, "alpha": 0.05})
    assert r["lags"] == k
    assert r["n"] == int(ref[3])
    assert r["statistic"] == pytest.approx(float(ref[0]), rel=1e-9)


@requires_r
@pytest.mark.skipif(not TREND_OK, reason="trend not installed")
def test_pettitt_r_matches_rank_formula():
    x = np.concatenate([np.random.default_rng(10).normal(0, 1, 30),
                        np.random.default_rng(11).normal(2, 1, 30)])
    n = len(x)
    ranks = sps.rankdata(x)
    Uk = np.array([2 * np.sum(ranks[:t]) - t * (n + 1) for t in range(1, n + 1)])
    U = float(np.max(np.abs(Uk)))
    K = int(np.argmax(np.abs(Uk))) + 1
    p = min(1.0, 2 * np.exp(-6 * U ** 2 / (n ** 3 + n ** 2)))

    r = r_bridge.run_r("pettitt",
                       {"data": {"dv": list(x)}, "roles": {"dv": ["dv"]}, "alpha": 0.05})
    assert r["n"] == n
    assert r["k"] == pytest.approx(U, rel=1e-9)
    assert r["change_point"] == K
    assert r["p_value"] == pytest.approx(p, rel=1e-9, abs=1e-12)


@requires_r
@pytest.mark.skipif(not CAR_OK, reason="car not installed")
def test_vif_r_matches_statsmodels():
    from statsmodels.stats.outliers_influence import variance_inflation_factor

    rng = np.random.default_rng(12)
    x1 = rng.normal(0, 1, 60)
    x2 = 0.6 * x1 + rng.normal(0, 1, 60)
    x3 = rng.normal(0, 1, 60)
    X = np.column_stack([x1, x2, x3])
    Xd = np.column_stack([np.ones(len(X)), X])
    ref = [float(variance_inflation_factor(Xd, j)) for j in range(1, 4)]

    r = r_bridge.run_r("vif",
                       {"data": {n: list(c) for n, c in zip(("x1", "x2", "x3"), X.T)},
                        "roles": {"predictors": ["x1", "x2", "x3"]}, "alpha": 0.05})
    assert r["predictors"] == ["x1", "x2", "x3"]
    assert list(r["vif"]) == pytest.approx(ref, rel=1e-6)


@requires_r
@pytest.mark.skipif(not CAR_OK, reason="car not installed")
def test_tolerance_r_matches_inverse_vif():
    from statsmodels.stats.outliers_influence import variance_inflation_factor

    rng = np.random.default_rng(13)
    x1 = rng.normal(0, 1, 60)
    x2 = 0.6 * x1 + rng.normal(0, 1, 60)
    x3 = rng.normal(0, 1, 60)
    X = np.column_stack([x1, x2, x3])
    Xd = np.column_stack([np.ones(len(X)), X])
    ref = [1.0 / float(variance_inflation_factor(Xd, j)) for j in range(1, 4)]

    r = r_bridge.run_r("tolerance",
                       {"data": {n: list(c) for n, c in zip(("x1", "x2", "x3"), X.T)},
                        "roles": {"predictors": ["x1", "x2", "x3"]}, "alpha": 0.05})
    assert list(r["tolerance"]) == pytest.approx(ref, rel=1e-6)


@requires_r
def test_condition_index_r_matches_svd():
    rng = np.random.default_rng(14)
    X = np.column_stack([rng.normal(0, 1, 60), rng.normal(0, 1, 60),
                         rng.normal(0, 1, 60)])
    Xd = np.column_stack([np.ones(len(X)), X])
    s = np.linalg.svd(Xd, compute_uv=False)
    ref = s[0] / s

    r = r_bridge.run_r("condition_index",
                       {"data": {n: list(c) for n, c in zip(("x1", "x2", "x3"), X.T)},
                        "roles": {"predictors": ["x1", "x2", "x3"]}, "alpha": 0.05})
    assert list(r["indices"]) == pytest.approx(list(ref), rel=1e-9)
    assert r["condition_number"] == pytest.approx(float(ref[-1]), rel=1e-9)


# ── end-to-end smoke tests through the registry ──────────────────────────────
@requires_r
@pytest.mark.parametrize("test_id,dataset_id,params", [
    ("durbin_watson", "mtcars", {"dv": "mpg", "predictor": "wt"}),
    ("ljung_box", "mtcars", {"dv": "mpg", "lags": 5}),
    ("breusch_godfrey", "mtcars", {"dv": "mpg", "predictors": ["wt", "hp"], "lags": 2}),
    ("von_neumann", "mtcars", {"dv": "mpg"}),
    ("rainbow_test", "mtcars", {"dv": "mpg", "predictor": "wt"}),
    ("reset_test", "mtcars", {"dv": "mpg", "predictors": ["wt", "hp"]}),
    ("chow_test", "mtcars", {"dv": "mpg", "predictor": "wt", "break_frac": 0.5}),
    ("kpss", "mtcars", {"dv": "mpg"}),
    ("adf", "mtcars", {"dv": "mpg"}),
    ("pettitt", "mtcars", {"dv": "mpg"}),
    ("vif", "mtcars", {"predictors": ["wt", "hp", "disp"]}),
    ("tolerance", "mtcars", {"predictors": ["wt", "hp", "disp"]}),
    ("condition_index", "mtcars", {"predictors": ["wt", "hp", "disp"]}),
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
