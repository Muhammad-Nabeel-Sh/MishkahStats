"""Cross-validation for the outlier / influence / sphericity diagnostics migrated
from Python to R (``engine/diag_outlier_methods.py`` + ``engine/r_scripts/diag_outlier.R``).

Mirrors ``test_r_migration.py``: for each migrated test we run the R action and
compare its statistics/p-values to scipy / statsmodels (or to the original Python
formula) on the same data — tight for statistics, looser for p-values where R's
canonical implementation differs by design.  Each test is then run through
``recipes.run_recipe`` and asserted to return the unchanged UI envelope
(``ok`` + ``steps`` + a table block).  Everything is gated on the R runtime and
on the presence of the required R package.
"""

import numpy as np
import pytest

import r_bridge
import recipes
from datasets import DatasetManager

MIGRATED = (
    "grubbs", "rosner", "mahalanobis", "iqr_outliers", "robust_outliers_mcd",
    "cooks_distance", "dffits", "leverage", "dfbetas",
    "chi2_variance", "bartlett_sphericity", "mauchly_sphericity",
)


@pytest.fixture(scope="module")
def manager(tmp_path_factory):
    return DatasetManager(data_dir=str(tmp_path_factory.mktemp("diag_outlier")))


def _r_call(action, payload):
    """Run an R action, skipping the test if R or a required package is absent."""
    if not r_bridge.r_available():
        pytest.skip("R runtime unavailable")
    try:
        return r_bridge.run_r(action, payload)
    except r_bridge.RComputationError as exc:
        if any("is not installed" in e for e in exc.errors):
            pytest.skip(f"R package missing for '{action}': {exc.errors[0]}")
        raise


def _run_recipe_or_skip(manager, test_id, dataset_id, params):
    env = recipes.run_recipe(
        {"kind": "analysis", "test_id": test_id, "dataset_id": dataset_id,
         "params": params},
        manager, record=False,
    )
    if not env.get("ok") and "is not installed" in (env.get("error") or ""):
        pytest.skip(f"R package missing for '{test_id}': {env.get('error')}")
    return env


def test_migrated_entries_are_flagged():
    from analyzer import TEST_REGISTRY

    for tid in MIGRATED:
        assert TEST_REGISTRY[tid].get("r_migrated") is True, tid
        assert callable(TEST_REGISTRY[tid]["run"])


# ── payload helpers ─────────────────────────────────────────────────────────

def _one(x, **extra):
    return {"data": {"dv": list(map(float, x))}, "roles": {"dv": ["dv"]}, **extra}


def _multi(cols: dict, **extra):
    return {
        "data": {k: list(map(float, v)) for k, v in cols.items()},
        "roles": {"variables": list(cols.keys())},
        **extra,
    }


def _influence(y, preds: dict, **extra):
    data = {"dv": list(map(float, y))}
    data.update({k: list(map(float, v)) for k, v in preds.items()})
    return {"data": data, "roles": {"dv": ["dv"], "predictors": list(preds.keys())},
            **extra}


# ── cross-checks: R vs scipy / statsmodels / Python formula ─────────────────

def test_grubbs_r_matches_python_formula():
    import scipy.stats as sps

    rng = np.random.default_rng(0)
    x = np.concatenate([rng.normal(5, 1, 30), [15.0]])
    n = len(x)
    g = float(np.max(np.abs(x - x.mean())) / np.std(x, ddof=1))
    t_crit = float(sps.t.ppf(1 - 0.05 / (2 * n), n - 2))
    g_crit = (n - 1) / np.sqrt(n) * np.sqrt(t_crit ** 2 / (n - 2 + t_crit ** 2))
    p_py = 2 * (1 - float(sps.t.cdf(np.sqrt((n - 2) * g ** 2 / (n - 1 - g ** 2)), n - 2)))

    r = _r_call("grubbs", _one(x, alpha=0.05))
    assert r["n"] == n
    assert r["g"] == pytest.approx(g, rel=1e-9)
    assert r["suspect"] == pytest.approx(15.0)
    assert r["g_crit"] == pytest.approx(g_crit, rel=1e-9)
    # R's outliers::grubbs.test reports the exact p; the Python implementation
    # used the t-approximation.  Both flag this obvious outlier.
    assert r["p_value"] < 0.05
    assert p_py < 0.05
    assert bool(r["is_outlier"]) is True


def test_rosner_r_matches_python_formula():
    import scipy.stats as sps

    rng = np.random.default_rng(1)
    x = np.concatenate([rng.normal(0, 1, 30), [9.0, 8.5]])
    n = len(x)

    # Python generalized ESD: R_i matches R exactly.
    work = x.copy()
    n_work = n
    r_i_py, lam_py, sus_py, sig_py = [], [], [], []
    for i in range(3):
        xbar = work.mean(); s = work.std(ddof=1)
        devs = np.abs(work - xbar); mi = int(np.argmax(devs))
        ri = devs[mi] / s
        ni = float(n_work)
        t = float(sps.t.ppf(1 - 0.05 / (ni - i), ni - i - 1))
        lam = (ni - i - 1) * t / np.sqrt((ni - i - 1 + t ** 2) * (ni - i))
        r_i_py.append(ri); lam_py.append(lam); sus_py.append(work[mi])
        sig_py.append(ri > lam)
        work = np.delete(work, mi); n_work -= 1

    # EnvStats uses its own lambda (alpha/2, df = n - l - 2) — verify R's lambda
    # against that canonical formula.
    lam_r = []
    for k in range(1, 4):
        l = k - 1
        p = 1 - (0.05 / 2) / (n - l)
        t = float(sps.t.ppf(p, n - l - 2))
        lam_r.append(t * (n - l - 1) / np.sqrt((n - l - 2 + t ** 2) * (n - l)))

    r = _r_call("rosner", _one(x, max_outliers=3, alpha=0.05))
    assert list(r["r_i"]) == pytest.approx(r_i_py, rel=1e-9)
    assert list(r["suspect"]) == pytest.approx(sus_py, rel=1e-9)
    assert r["n_sig"] == sum(sig_py)
    if "EnvStats" in (r.get("method") or ""):
        # EnvStats::rosnerTest uses its own lambda (alpha/2, df = n - l - 2).
        assert list(r["lambda_i"]) == pytest.approx(lam_r, rel=1e-9)
    else:
        # Pure-R mirror of the Python generalized ESD.
        assert list(r["lambda_i"]) == pytest.approx(lam_py, rel=1e-9)


def test_mahalanobis_r_matches_numpy():
    import scipy.stats as sps

    rng = np.random.default_rng(2)
    data = rng.normal(size=(60, 3))
    data[:2] += 8.0
    cent = data.mean(axis=0)
    cov = np.cov(data, rowvar=False)
    cen = data - cent
    md2 = np.sum(cen @ np.linalg.inv(cov) * cen, axis=1)
    p_md = 1.0 - sps.chi2.cdf(md2, 3)

    r = _r_call("mahalanobis", _multi({"v1": data[:, 0], "v2": data[:, 1],
                                       "v3": data[:, 2]}, alpha=0.05))
    assert r["n"] == 60 and r["p"] == 3
    assert np.asarray(r["md2"]) == pytest.approx(md2, rel=1e-9, abs=1e-9)
    assert np.asarray(r["p_md"]) == pytest.approx(p_md, rel=1e-9, abs=1e-12)
    assert r["chi2_crit"] == pytest.approx(float(sps.chi2.ppf(1 - 0.05 / 60, 3)), rel=1e-9)


def test_iqr_r_matches_numpy():
    rng = np.random.default_rng(3)
    x = rng.normal(0, 1, 50)
    x[0] = 12.0
    q1, q3 = np.percentile(x, [25, 75])
    iqr = q3 - q1
    lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    n_mild = int(np.sum((x < lo) | (x > hi)))

    r = _r_call("iqr_outliers", _one(x, alpha=0.05))
    assert r["q1"] == pytest.approx(float(q1), rel=1e-12)
    assert r["q3"] == pytest.approx(float(q3), rel=1e-12)
    assert r["iqr"] == pytest.approx(float(iqr), rel=1e-12)
    assert r["lo"] == pytest.approx(float(lo), rel=1e-12)
    assert r["hi"] == pytest.approx(float(hi), rel=1e-12)
    assert r["n_mild"] == n_mild


def test_mcd_r_matches_sklearn_and_threshold():
    import scipy.stats as sps
    from sklearn.covariance import MinCovDet

    rng = np.random.default_rng(3)
    data = rng.normal(size=(60, 3))
    data[:2] += 8.0
    mcd = MinCovDet(support_fraction=0.75, random_state=42).fit(data)
    md_py = mcd.mahalanobis(data)
    thr = float(sps.chi2.ppf(0.95, df=3))

    r = _r_call("robust_outliers_mcd", _multi({"v1": data[:, 0], "v2": data[:, 1],
                                               "v3": data[:, 2]}, alpha=0.05))
    assert r["n"] == 60 and r["p"] == 3
    assert r["threshold"] == pytest.approx(thr, rel=1e-9)
    # robustbase::covMcd and sklearn's MinCovDet are different MCD algorithms,
    # so distances differ slightly; the robust center and the flag count agree.
    assert np.asarray(r["center"]) == pytest.approx(mcd.location_, rel=0.1, abs=0.1)
    py_flagged = int(np.sum(md_py > thr))
    assert abs(int(r["n_outliers"]) - py_flagged) <= 2


def _statsmodels_influence(y, preds):
    import statsmodels.api as sm

    X = sm.add_constant(np.column_stack(preds))
    model = sm.OLS(y, X).fit()
    return model, model.get_influence()


def test_cooks_r_matches_statsmodels():
    rng = np.random.default_rng(4)
    x1 = rng.normal(size=50); x2 = rng.normal(size=50)
    y = 1 + 0.5 * x1 - 0.3 * x2 + rng.normal(size=50)
    model, infl = _statsmodels_influence(y, [x1, x2])
    cooks = infl.cooks_distance[0]

    r = _r_call("cooks_distance", _influence(y, {"x1": x1, "x2": x2}, alpha=0.05))
    assert r["n"] == 50
    assert np.asarray(r["cooks"]) == pytest.approx(cooks, rel=1e-9, abs=1e-12)
    assert r["threshold"] == pytest.approx(4.0 / 50, rel=1e-12)


def test_dffits_r_matches_statsmodels():
    rng = np.random.default_rng(5)
    x1 = rng.normal(size=50); x2 = rng.normal(size=50)
    y = 2 + 0.4 * x1 + 0.2 * x2 + rng.normal(size=50)
    model, infl = _statsmodels_influence(y, [x1, x2])
    dff = infl.dffits[0]

    r = _r_call("dffits", _influence(y, {"x1": x1, "x2": x2}, alpha=0.05))
    assert np.asarray(r["dff"]) == pytest.approx(dff, rel=1e-9, abs=1e-12)


def test_leverage_r_matches_statsmodels():
    rng = np.random.default_rng(6)
    x1 = rng.normal(size=50); x2 = rng.normal(size=50)
    y = 1 + x1 - 0.5 * x2 + rng.normal(size=50)
    model, infl = _statsmodels_influence(y, [x1, x2])
    h = infl.hat_matrix_diag

    r = _r_call("leverage", _influence(y, {"x1": x1, "x2": x2}, alpha=0.05))
    assert np.asarray(r["h"]) == pytest.approx(h, rel=1e-9, abs=1e-12)
    assert r["threshold"] == pytest.approx(2 * 3 / 50, rel=1e-12)


def test_dfbetas_r_matches_statsmodels():
    rng = np.random.default_rng(7)
    x1 = rng.normal(size=50); x2 = rng.normal(size=50)
    y = 1 + 0.5 * x1 - 0.3 * x2 + rng.normal(size=50)
    model, infl = _statsmodels_influence(y, [x1, x2])
    dfb = infl.dfbetas  # (n, 3)

    r = _r_call("dfbetas", _influence(y, {"x1": x1, "x2": x2}, alpha=0.05))
    rows = np.asarray(r["dfb"], dtype=float)
    assert rows.shape == dfb.shape
    assert rows == pytest.approx(dfb, rel=1e-9, abs=1e-12)
    assert r["predictor_names"] == ["(Intercept)", "x1", "x2"]


def test_chi2_variance_r_matches_scipy():
    import scipy.stats as sps

    rng = np.random.default_rng(8)
    x = rng.normal(2.0, 1.5, 40)
    n = len(x)
    s2 = float(np.var(x, ddof=1))
    stat = (n - 1) * s2 / 1.0
    p = 2 * min(float(sps.chi2.cdf(stat, n - 1)), 1 - float(sps.chi2.cdf(stat, n - 1)))
    ci_lo = (n - 1) * s2 / float(sps.chi2.ppf(0.975, n - 1))
    ci_hi = (n - 1) * s2 / float(sps.chi2.ppf(0.025, n - 1))

    r = _r_call("chi2_variance", _one(x, sigma0=1.0, alpha=0.05))
    assert r["n"] == n
    assert r["s2"] == pytest.approx(s2, rel=1e-12)
    assert r["stat"] == pytest.approx(stat, rel=1e-9)
    assert r["p_value"] == pytest.approx(p, rel=1e-9, abs=1e-12)
    assert r["ci_low"] == pytest.approx(ci_lo, rel=1e-9)
    assert r["ci_high"] == pytest.approx(ci_hi, rel=1e-9)


def test_bartlett_sphericity_r_matches_numpy():
    import scipy.stats as sps

    rng = np.random.default_rng(9)
    data = rng.normal(size=(80, 4))
    R = np.corrcoef(data, rowvar=False)
    sign, logdet = np.linalg.slogdet(R)
    n, p = data.shape
    stat = -(n - 1 - (2 * p + 5) / 6) * logdet
    df_b = p * (p - 1) / 2
    p_val = 1 - sps.chi2.cdf(stat, df_b)

    r = _r_call("bartlett_sphericity", _multi(
        {f"v{i}": data[:, i] for i in range(4)}, alpha=0.05))
    assert r["n"] == n and r["p"] == p
    assert r["stat"] == pytest.approx(float(stat), rel=1e-9)
    assert r["df"] == pytest.approx(df_b, rel=1e-12)
    assert r["p_value"] == pytest.approx(float(p_val), rel=1e-9, abs=1e-12)


@pytest.mark.parametrize("seed,sds", [(10, (1, 1, 1, 1)), (1, (1, 5, 1)), (4, (1, 2, 3, 4))])
def test_mauchly_sphericity_python_matches_r_mauchly_test(seed, sds):
    """Python's contrast-based Mauchly test against R's own stats::mauchly.test."""
    from tests.diagnostics import mauchly_core

    rng = np.random.default_rng(seed)
    base = rng.normal(size=(40, 1))  # a shared subject effect
    data = np.column_stack([base[:, 0] + rng.normal(0, s, 40) for s in sds])
    py = mauchly_core(data)
    r = _r_call("mauchly_sphericity", _multi(
        {f"t{i}": data[:, i] for i in range(data.shape[1])}, alpha=0.05))
    k = data.shape[1] - 1
    assert r["df"] == py["df"] == k * (k + 1) / 2 - 1
    assert py["W"] == pytest.approx(r["W"], rel=1e-9)
    assert py["chi2"] == pytest.approx(r["chi2"], rel=1e-9)
    assert py["chi2"] >= 0
    assert py["p_value"] == pytest.approx(r["p_value"], rel=1e-7, abs=1e-15)
    assert py["eps_gg"] == pytest.approx(r["eps_gg"], rel=1e-9)
    assert py["eps_hf"] == pytest.approx(r["eps_hf"], rel=1e-9)


def test_mauchly_detects_a_violation():
    """SDs 1, 5, 1 across occasions: sphericity must be rejected (audit S-01)."""
    from tests.diagnostics import mauchly_core

    rng = np.random.default_rng(1)
    data = np.column_stack([rng.normal(0, s, 40) for s in (1, 5, 1)])
    r = mauchly_core(data)
    assert r["df"] == 2
    assert 0 < r["W"] < 1 and r["chi2"] > 0
    assert r["p_value"] < 0.001
    assert 0.5 <= r["eps_gg"] < 0.75


# ── recipe smoke tests (UI envelope intact) ─────────────────────────────────

@pytest.mark.parametrize("test_id,dataset_id,params", [
    ("grubbs", "mtcars", {"dv": "mpg"}),
    ("rosner", "mtcars", {"dv": "mpg", "max_outliers": 3}),
    ("mahalanobis", "iris",
     {"variables": ["Sepal.Length", "Petal.Length", "Sepal.Width"]}),
    ("iqr_outliers", "mtcars", {"dv": "mpg"}),
    ("robust_outliers_mcd", "iris",
     {"variables": ["Sepal.Length", "Petal.Length", "Sepal.Width"]}),
    ("cooks_distance", "mtcars", {"dv": "mpg", "predictors": ["wt", "hp"]}),
    ("dffits", "mtcars", {"dv": "mpg", "predictors": ["wt", "hp"]}),
    ("leverage", "mtcars", {"dv": "mpg", "predictors": ["wt", "hp"]}),
    ("dfbetas", "mtcars", {"dv": "mpg", "predictors": ["wt", "hp"]}),
    ("chi2_variance", "mtcars", {"dv": "mpg", "sigma0": 20.0}),
    ("bartlett_sphericity", "iris",
     {"variables": ["Sepal.Length", "Petal.Length", "Sepal.Width"]}),
    ("mauchly_sphericity", "iris",
     {"variables": ["Sepal.Length", "Petal.Length", "Sepal.Width"]}),
])
def test_migrated_runs(manager, test_id, dataset_id, params):
    env = _run_recipe_or_skip(manager, test_id, dataset_id, params)
    assert env["ok"], env.get("error")
    assert env["steps"]
    assert any(b.get("type") == "table" for b in env["blocks"])
