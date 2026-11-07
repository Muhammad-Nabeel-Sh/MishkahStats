"""Residual covariance structures in Mixed Models (mmrm path of r_scripts/mixed_model.R).

The unstructured fit of mmrm's FEV1 example is compared with nlme::gls
(corSymm + varIdent, REML), a separate implementation; the reference values
below came from R 4.6.1, nlme 3.1.171 with tolerances of 1e-10. AR(1) and
compound-symmetry fits are compared with a REML likelihood maximised here in
numpy and scipy.
"""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy import optimize

import r_bridge
from analyzer import TEST_REGISTRY

pytestmark = pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime not available")

NLME_US = {  # FEV1 ~ ARMCD * AVISIT + FEV1_BL, unstructured, REML
    "Intercept": 25.718393463320, "ARMCD [TRT]": 4.665040788608, "AVISIT [VIS2]": 4.857177429099,
    "AVISIT [VIS3]": 10.332194266103, "AVISIT [VIS4]": 15.371236921801, "FEV1_BL": 0.171682662492,
}
NLME_US_SE = {"Intercept": 1.5389804397125, "ARMCD [TRT]": 1.0935871977831, "FEV1_BL": 0.0328262313083}
NLME_US_LOGLIK = -1715.04108927


def _run(df, **params):
    return TEST_REGISTRY["r_mixed_model"]["run"](df=df, dataset_id="d", **params)


def _table(res, title):
    return next(b for b in res["blocks"] if str(b.get("title", "")).startswith(title))


def _rows(block):
    return {r[0]: r for r in block["data"]}


def _fev():
    return pd.read_csv(Path(__file__).parent / "data" / "fev.csv")


def _fev_fit(**extra):
    params = dict(dv="FEV1", factors=["ARMCD", "AVISIT"], covariates=["FEV1_BL"], groups=["USUBJID"],
                  repeated="AVISIT", covariance="us", terms="ARMCD*AVISIT + FEV1_BL")
    params.update(extra)
    return _run(_fev(), **params)


def test_unstructured_matches_nlme():
    res = _fev_fit()
    assert res["title"] != "Error", res["blocks"][0].get("content")
    rows = _rows(_table(res, "Fixed Effects"))
    for term, value in NLME_US.items():
        assert rows[term][1] == pytest.approx(value, abs=2e-5), term
    for term, value in NLME_US_SE.items():
        assert rows[term][2] == pytest.approx(value, rel=1e-4), term
    fit = _rows(_table(res, "Model Fit"))
    assert fit["REML log-likelihood"][1] == pytest.approx(NLME_US_LOGLIK, abs=1e-6)
    assert fit["Covariance parameters"][1] == 10


def test_simple_effects_use_each_visits_own_df():
    res = _fev_fit(emm="ARMCD | AVISIT")
    simple = _table(res, "Simple Effects")["data"]
    pairs = _table(res, "Pairwise Comparisons")["data"]
    for s, p in zip(simple, pairs):
        assert s[0] == p[0]
        assert s[2] == pytest.approx(p[4], rel=1e-8)  # df
        assert s[3] == pytest.approx(p[5] ** 2, rel=1e-8)  # F = t^2


def _balanced(seed=3, n=50, k=4, rho=0.6, missing=0.1):
    rng = np.random.default_rng(seed)
    rows = []
    for s in range(n):
        arm = "b" if s % 2 else "a"
        cov = 2.0 * rho ** np.abs(np.subtract.outer(np.arange(k), np.arange(k)))
        e = rng.multivariate_normal(np.zeros(k), cov)
        for t in range(k):
            if rng.random() < missing and t > 0:
                continue
            rows.append((f"s{s:02d}", arm, f"T{t + 1}", 10 + 0.8 * t + 1.0 * (arm == "b") + e[t]))
    return pd.DataFrame(rows, columns=["id", "arm", "visit", "y"])


def _reml(df, structure):
    """REML for y ~ arm + visit with AR(1) or compound-symmetry residuals, by hand."""
    visits = sorted(df.visit.unique())
    X_all = np.column_stack([np.ones(len(df)), (df.arm == "b").astype(float)]
                            + [(df.visit == v).astype(float) for v in visits[1:]])
    pos = df.visit.map({v: i for i, v in enumerate(visits)}).to_numpy()
    groups = [np.flatnonzero(df.id.to_numpy() == g) for g in df.id.unique()]
    y = df.y.to_numpy()
    p = X_all.shape[1]

    def parts(th):
        s2, rho = np.exp(th[0]), np.tanh(th[1])
        ld, XtVX, XtVy, blocks = 0.0, np.zeros((p, p)), np.zeros(p), []
        for idx in groups:
            d = np.abs(np.subtract.outer(pos[idx], pos[idx]))
            R = rho ** d if structure == "ar1" else np.where(d == 0, 1.0, rho)
            V = s2 * R
            Vi = np.linalg.inv(V)
            X = X_all[idx]
            ld += np.linalg.slogdet(V)[1]
            XtVX += X.T @ Vi @ X
            XtVy += X.T @ Vi @ y[idx]
            blocks.append((idx, Vi))
        beta = np.linalg.solve(XtVX, XtVy)
        quad = sum((y[i] - X_all[i] @ beta) @ Vi @ (y[i] - X_all[i] @ beta) for i, Vi in blocks)
        ll = -0.5 * (ld + np.linalg.slogdet(XtVX)[1] + quad + (len(y) - p) * np.log(2 * np.pi))
        return ll, beta, s2, rho

    opt = optimize.minimize(lambda th: -parts(th)[0], [0.0, 0.5], method="Nelder-Mead",
                            options={"xatol": 1e-12, "fatol": 1e-13, "maxiter": 10000})
    return parts(opt.x)


@pytest.mark.parametrize("structure", ["ar1", "cs"])
def test_ar1_and_compound_symmetry_match_a_hand_written_reml(structure):
    df = _balanced()
    ll, beta, s2, rho = _reml(df, structure)
    res = _run(df, dv="y", factors=["arm", "visit"], groups=["id"], repeated="visit", covariance=structure,
               terms="arm + visit")
    rows = _rows(_table(res, "Fixed Effects"))
    got = [rows["Intercept"][1], rows["arm [b]"][1], rows["visit [T2]"][1], rows["visit [T3]"][1], rows["visit [T4]"][1]]
    np.testing.assert_allclose(got, beta, atol=1e-6)
    cov = _table(res, "Residual Covariance")["data"]
    assert cov[0][1] == pytest.approx(s2, rel=1e-5)
    corr = _table(res, "Residual Correlations")["data"]
    assert corr[0][2] == pytest.approx(rho, abs=1e-5)
    if structure == "ar1":
        assert corr[0][3] == pytest.approx(rho ** 2, abs=1e-5)
    assert _rows(_table(res, "Model Fit"))["REML log-likelihood"][1] == pytest.approx(ll, abs=1e-6)


def test_visits_keep_their_natural_order():
    df = _balanced(k=4, missing=0)
    df["visit"] = df.visit.map({"T1": "W2", "T2": "W4", "T3": "W10", "T4": "W12"})
    res = _run(df, dv="y", factors=["arm"], groups=["id"], repeated="visit", covariance="ar1", terms="arm")
    assert [r[0] for r in _table(res, "Residual Covariance")["data"]] == ["W2", "W4", "W10", "W12"]


@pytest.mark.parametrize("params, expected", [
    ({"repeated": None}, "Repeated role"),
    ({"random": "(1 | id)"}, "leave the random terms"),
    ({"ss_type": "1"}, "Type I"),
    ({"repeated": "arm"}, "one row per visit"),
])
def test_bad_requests_explain_themselves(params, expected):
    base = dict(dv="y", factors=["arm", "visit"], groups=["id"], repeated="visit", covariance="ar1")
    base.update(params)
    base = {k: v for k, v in base.items() if v is not None}
    res = _run(_balanced(), **base)
    assert expected in res["blocks"][0]["content"]


def test_random_effects_path_is_unchanged_without_a_structure():
    res = _run(_balanced(), dv="y", factors=["arm", "visit"], groups=["id"])
    assert any(b.get("title") == "Random Effects" for b in res["blocks"])
