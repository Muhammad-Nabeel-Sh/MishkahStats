"""Cross-validation for the normality / homogeneity diagnostics migrated to R.

Mirrors ``test_r_migration.py``: for each migrated test we run the R action and
compare its statistics/p-values to scipy (or to the original Python formula) on
the same data, then run each test through ``recipes.run_recipe`` and assert the
UI envelope (ok + steps + a table block) is intact.  Tests are gated on the R
runtime and on the presence of the required R package.
"""

import numpy as np
import pytest

import r_bridge
import recipes
from datasets import DatasetManager

MIGRATED = (
    "shapiro_wilk", "ks_normality", "anderson_darling", "jarque_bera",
    "dagostino", "mardia", "levene_test", "bartlett_test", "fligner_killeen",
    "brown_forsythe", "cochran_c",
)


@pytest.fixture(scope="module")
def manager(tmp_path_factory):
    return DatasetManager(data_dir=str(tmp_path_factory.mktemp("diag_norm")))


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


def _one(x, **extra):
    return {"data": {"dv": list(x)}, "roles": {"dv": ["dv"]}, **extra}


def _two(x, y, **extra):
    return {
        "data": {"dv": list(x) + list(y),
                 "group": ["A"] * len(x) + ["B"] * len(y)},
        "roles": {"dv": ["dv"], "group": ["group"]},
        **extra,
    }


def _three(y):
    g = ["A"] * 20 + ["B"] * 20 + ["C"] * 20
    return {
        "data": {"dv": [float(v) for v in y], "group": g},
        "roles": {"dv": ["dv"], "group": ["group"]},
        "alpha": 0.05,
    }


# ── normality ───────────────────────────────────────────────────────────────

def test_shapiro_wilk_r_matches_scipy():
    import scipy.stats as sps

    x = np.random.default_rng(100).normal(5.0, 1.2, 60)
    w, p = sps.shapiro(x)
    r = _r_call("shapiro_wilk", _one(x, alpha=0.05))
    assert r["n"] == len(x)
    assert r["w"] == pytest.approx(w, rel=1e-9, abs=1e-9)
    assert r["p_value"] == pytest.approx(p, rel=1e-9, abs=1e-12)


@pytest.mark.parametrize("seed,shape", [(101, "normal"), (8, "gamma"), (3, "big")])
def test_ks_normality_r_matches_python_lilliefors(seed, shape):
    """R nortest::lillie.test against the Python port (both p-value branches)."""
    from lilliefors import lilliefors_normal

    rng = np.random.default_rng(seed)
    x = (rng.normal(5.0, 1.2, 60) if shape == "normal" else
         rng.gamma(3, 1, 60) if shape == "gamma" else rng.gamma(9, 1, 250))
    mu, sigma = float(np.mean(x)), float(np.std(x, ddof=1))
    d, p = lilliefors_normal(x)
    r = _r_call("ks_normality", _one(x, alpha=0.05))
    assert r["d"] == pytest.approx(d, rel=1e-9, abs=1e-9)
    assert r["p_value"] == pytest.approx(p, rel=1e-6, abs=1e-6)
    assert r["mu"] == pytest.approx(mu, rel=1e-12)
    assert r["sigma"] == pytest.approx(sigma, rel=1e-12)


def test_anderson_darling_r_matches_scipy():
    import scipy.stats as sps

    x = np.random.default_rng(102).normal(5.0, 1.2, 60)
    a2 = float(sps.anderson(x, dist="norm").statistic)
    r = _r_call("anderson_darling", _one(x, alpha=0.05))
    assert r["n"] == len(x)
    assert r["a2"] == pytest.approx(a2, rel=1e-9, abs=1e-9)
    # nortest's p-value uses Stephens' small-sample null (scipy's interpolated
    # p-value is a different approximation), so only the statistic is compared.
    assert len(r["significance"]) == len(r["critical"]) == 5


def test_jarque_bera_r_matches_scipy():
    import scipy.stats as sps

    x = np.random.default_rng(103).normal(5.0, 1.2, 60)
    jb, p = sps.jarque_bera(x)
    r = _r_call("jarque_bera", _one(x, alpha=0.05))
    assert r["jb"] == pytest.approx(jb, rel=1e-9, abs=1e-9)
    assert r["p_value"] == pytest.approx(p, rel=1e-9, abs=1e-12)
    assert r["skew"] == pytest.approx(float(sps.skew(x)), rel=1e-9, abs=1e-12)
    assert r["kurt"] == pytest.approx(float(sps.kurtosis(x, fisher=True)), rel=1e-9, abs=1e-12)


def test_dagostino_r_matches_scipy():
    import scipy.stats as sps

    x = np.random.default_rng(104).normal(5.0, 1.2, 60)
    k2, p = sps.normaltest(x)
    r = _r_call("dagostino", _one(x, alpha=0.05))
    assert r["k2"] == pytest.approx(k2, rel=1e-9, abs=1e-9)
    assert r["p_value"] == pytest.approx(p, rel=1e-9, abs=1e-12)


def test_mardia_r_matches_python_formula():
    import scipy.stats as sps

    rng = np.random.default_rng(105)
    data = rng.normal(size=(50, 3)) @ np.array([[1, 0.5, 0.2], [0, 1, 0.3], [0, 0, 1]])
    n, p = data.shape
    centered = data - data.mean(axis=0)
    inv = np.linalg.inv(np.cov(data, rowvar=False))
    g = centered @ inv @ centered.T
    b1p = float(np.sum(g ** 3) / n ** 2)
    b2p = float(np.sum(np.diag(g) ** 2) / n)
    df1 = p * (p + 1) * (p + 2) / 6
    p_skew = float(1 - sps.chi2.cdf(n * b1p / 6, df1))
    z_kurt = (b2p - p * (p + 2)) / np.sqrt(8 * p * (p + 2) / n)
    p_kurt = float(2 * (1 - sps.norm.cdf(abs(z_kurt))))

    payload = {
        "data": {name: list(data[:, i]) for i, name in enumerate("abc")},
        "roles": {"variables": ["a", "b", "c"]},
        "alpha": 0.05,
    }
    r = _r_call("mardia", payload)
    assert r["n"] == n and r["p_vars"] == p
    assert r["b1p"] == pytest.approx(b1p, rel=1e-9, abs=1e-12)
    assert r["p_skew"] == pytest.approx(p_skew, rel=1e-6, abs=1e-9)
    assert r["b2p"] == pytest.approx(b2p, rel=1e-9, abs=1e-12)
    assert r["z_kurt"] == pytest.approx(z_kurt, rel=1e-9, abs=1e-9)
    assert r["p_kurt"] == pytest.approx(p_kurt, rel=1e-6, abs=1e-9)


# ── homogeneity of variance ─────────────────────────────────────────────────

def _groups(seed=106):
    rng = np.random.default_rng(seed)
    y = np.r_[rng.normal(0, 1, 20), rng.normal(0, 2, 20), rng.normal(0, 1.5, 20)]
    return y[:20], y[20:40], y[40:]


def test_levene_r_matches_scipy():
    import scipy.stats as sps

    a, b, c = _groups()
    stat, p = sps.levene(a, b, c, center="mean")
    r = _r_call("levene_test", _three(np.r_[a, b, c]))
    assert r["f"] == pytest.approx(stat, rel=1e-9, abs=1e-9)
    assert r["p_value"] == pytest.approx(p, rel=1e-9, abs=1e-12)
    assert [round(v, 6) for v in r["variances"]] == [
        round(float(np.var(z, ddof=1)), 6) for z in (a, b, c)]


def test_bartlett_r_matches_scipy():
    import scipy.stats as sps

    a, b, c = _groups(107)
    stat, p = sps.bartlett(a, b, c)
    r = _r_call("bartlett_test", _three(np.r_[a, b, c]))
    assert r["chi2"] == pytest.approx(stat, rel=1e-9, abs=1e-9)
    assert r["p_value"] == pytest.approx(p, rel=1e-9, abs=1e-12)
    assert r["groups"] == 3


def test_fligner_killeen_r_matches_scipy():
    import scipy.stats as sps

    a, b, c = _groups(108)
    stat, p = sps.fligner(a, b, c)
    r = _r_call("fligner_killeen", _three(np.r_[a, b, c]))
    assert r["chi2"] == pytest.approx(stat, rel=1e-9, abs=1e-9)
    assert r["p_value"] == pytest.approx(p, rel=1e-9, abs=1e-12)


def test_brown_forsythe_r_matches_scipy():
    import scipy.stats as sps

    a, b, c = _groups(109)
    stat, p = sps.levene(a, b, c, center="median")
    r = _r_call("brown_forsythe", _three(np.r_[a, b, c]))
    assert r["f"] == pytest.approx(stat, rel=1e-9, abs=1e-9)
    assert r["p_value"] == pytest.approx(p, rel=1e-9, abs=1e-12)


def test_cochran_c_r_matches_python_formula():
    a, b, c = _groups(110)
    variances = [float(np.var(z, ddof=1)) for z in (a, b, c)]
    c_stat = max(variances) / sum(variances)
    r = _r_call("cochran_c", _three(np.r_[a, b, c]))
    assert r["c_stat"] == pytest.approx(c_stat, rel=1e-9, abs=1e-12)
    assert r["max_var"] == pytest.approx(max(variances), rel=1e-12)
    assert r["n_per_group"] == 20


# ── recipe smoke tests (UI envelope intact) ─────────────────────────────────

@pytest.mark.parametrize("test_id,dataset_id,params", [
    ("shapiro_wilk", "iris", {"dv": "Sepal.Length"}),
    ("ks_normality", "iris", {"dv": "Sepal.Length"}),
    ("anderson_darling", "iris", {"dv": "Sepal.Length"}),
    ("jarque_bera", "iris", {"dv": "Sepal.Length"}),
    ("dagostino", "iris", {"dv": "Sepal.Length"}),
    ("mardia", "iris",
     {"variables": ["Sepal.Length", "Petal.Length", "Sepal.Width"]}),
    ("levene_test", "mtcars", {"dv": "mpg", "group": "am"}),
    ("bartlett_test", "iris", {"dv": "Sepal.Length", "group": "Species"}),
    ("fligner_killeen", "iris", {"dv": "Sepal.Length", "group": "Species"}),
    ("brown_forsythe", "iris", {"dv": "Sepal.Length", "group": "Species"}),
    ("cochran_c", "iris", {"dv": "Sepal.Length", "group": "Species"}),
])
def test_migrated_runs(manager, test_id, dataset_id, params):
    env = _run_recipe_or_skip(manager, test_id, dataset_id, params)
    assert env["ok"], env.get("error")
    assert env["steps"]
    assert any(b.get("type") == "table" for b in env["blocks"])
