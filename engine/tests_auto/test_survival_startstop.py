"""Entry times (start-stop, counting-process data) in Survival Models.

The Stanford heart transplant data (Crowley & Hu 1977; survival::heart) has one
row per interval, with transplant as a covariate that changes during follow-up.
The partial likelihood with risk sets {entry < t <= exit}, the Kaplan-Meier
estimate and the log-rank test are computed here by hand. statsmodels' PHReg is
not used: it counts a row as at risk at its own entry time, so its risk sets differ.
"""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy import optimize

import r_bridge
from analyzer import TEST_REGISTRY

pytestmark = pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime not available")

COVARIATES = ["age", "year", "surgery", "transplant"]


def _run(df, **params):
    return TEST_REGISTRY["r_survival_model"]["run"](df=df, dataset_id="d", **params)


def _table(res, title):
    return next(b for b in res["blocks"] if str(b.get("title", "")).startswith(title))


def _rows(block):
    return {r[0]: r for r in block["data"]}


def _heart():
    return pd.read_csv(Path(__file__).parent / "data" / "heart.csv")


def _neg_loglik(b, X, t0, t1, s, ties):
    eta = X @ b
    r = np.exp(eta)
    ll = 0.0
    for t in np.unique(t1[s == 1]):
        risk = (t0 < t) & (t1 >= t)
        dead = (t1 == t) & (s == 1)
        d, total, tied = dead.sum(), r[risk].sum(), r[dead].sum()
        ll += eta[dead].sum()
        ll -= d * np.log(total) if ties == "breslow" else sum(np.log(total - k / d * tied) for k in range(d))
    return -ll


def _hand_cox(df, ties):
    X = df[COVARIATES].to_numpy(float)
    args = (X, df.start.to_numpy(float), df.stop.to_numpy(float), df.event.to_numpy(int), ties)
    opt = optimize.minimize(_neg_loglik, np.zeros(X.shape[1]), args=args, method="BFGS", options={"gtol": 1e-10})
    h = 1e-4
    hess = np.zeros((X.shape[1],) * 2)
    for i in range(X.shape[1]):
        for j in range(X.shape[1]):
            ei, ej = np.eye(X.shape[1])[i] * h, np.eye(X.shape[1])[j] * h
            hess[i, j] = (_neg_loglik(opt.x + ei + ej, *args) - _neg_loglik(opt.x + ei - ej, *args)
                          - _neg_loglik(opt.x - ei + ej, *args) + _neg_loglik(opt.x - ei - ej, *args)) / (4 * h * h)
    return opt.x, np.sqrt(np.diag(np.linalg.inv(hess))), -opt.fun


def _heart_fit(**extra):
    params = dict(dv="stop", entry="start", status="event", id="id", covariates=COVARIATES)
    params.update(extra)
    return _run(_heart(), **params)


@pytest.mark.parametrize("ties", ["breslow", "efron"])
def test_time_varying_cox_matches_a_hand_written_partial_likelihood(ties):
    beta, se, ll = _hand_cox(_heart(), ties)
    res = _heart_fit(ties=ties)
    assert res["title"] != "Error", res["blocks"][0].get("content")
    rows = _rows(_table(res, "Hazard Ratios"))
    np.testing.assert_allclose([rows[c][1] for c in COVARIATES], beta, atol=1e-6)
    np.testing.assert_allclose([rows[c][2] for c in COVARIATES], se, rtol=1e-4)
    fit = _rows(_table(res, "Model Fit"))
    assert fit["Partial log-likelihood"][1] == pytest.approx(ll, abs=1e-7)
    assert fit["Events"][1] == 75
    header = res["blocks"][0]["content"]
    assert "Surv(start, stop, event)" in header and "172 rows from 103 subjects" in header


def test_left_truncated_rows_drop_out_of_early_risk_sets():
    # Fitting the same intervals as if everyone entered at 0 changes the answer.
    with_entry = _rows(_table(_heart_fit(), "Hazard Ratios"))
    without = _rows(_table(_run(_heart(), dv="stop", status="event", covariates=COVARIATES), "Hazard Ratios"))
    assert abs(with_entry["transplant"][1] - without["transplant"][1]) > 0.1


def _hand_km(t0, t1, s):
    surv, out = 1.0, []
    for t in np.unique(t1[s == 1]):
        n = ((t0 < t) & (t1 >= t)).sum()
        d = ((t1 == t) & (s == 1)).sum()
        surv *= 1 - d / n
        out.append((t, surv))
    return out


def _hand_logrank(t0, t1, s, g):
    levels = sorted(set(g))
    k = len(levels)
    oe, v = np.zeros(k), np.zeros((k, k))
    for t in np.unique(t1[s == 1]):
        risk = (t0 < t) & (t1 >= t)
        dead = (t1 == t) & (s == 1)
        n_j = np.array([(risk & (g == lv)).sum() for lv in levels], float)
        d_j = np.array([(dead & (g == lv)).sum() for lv in levels], float)
        n, d = n_j.sum(), d_j.sum()
        oe += d_j - d * n_j / n
        if n > 1:
            p = n_j / n
            v += d * (n - d) / (n - 1) * (np.diag(p) - np.outer(p, p))
    return float(oe[1:] @ np.linalg.solve(v[1:, 1:], oe[1:]))


def test_kaplan_meier_and_logrank_with_entry_times_by_hand():
    df = _heart()
    res = _heart_fit(factors=["surgery"], covariates=["age"])
    km = _table(res, "Kaplan–Meier Summary")
    assert km["columns"][1]["name"] == "Subjects"
    rows = _rows(km)
    assert rows["0"][1] + rows["1"][1] == 103
    curves = {tr["name"]: tr for tr in next(b for b in res["blocks"] if b.get("title") == "Kaplan–Meier curves")
              ["plotly"]["data"]}
    g0 = df[df.surgery == 0]
    expect = _hand_km(g0.start.to_numpy(float), g0.stop.to_numpy(float), g0.event.to_numpy(int))
    got = dict(zip(curves["0"]["x"][1:], curves["0"]["y"][1:]))
    for t, sv in expect:
        assert got[t] == pytest.approx(sv, abs=1e-12)
    stat = _hand_logrank(df.start.to_numpy(float), df.stop.to_numpy(float), df.event.to_numpy(int), df.surgery.to_numpy())
    text = next(b["content"] for b in res["blocks"] if "Log-rank" in str(b.get("content", "")))
    assert f"= {stat:.3f}," in text


def test_logrank_with_entry_at_zero_equals_the_usual_one():
    rng = np.random.default_rng(5)
    n = 120
    g = rng.choice(["a", "b", "c"], n)
    t = np.round(rng.exponential(1 / np.where(g == "a", 1.0, np.where(g == "b", 1.6, 0.7))), 1) + 0.1
    df = pd.DataFrame({"g": g, "time": t, "event": (rng.random(n) < 0.8).astype(int), "zero": 0.0})
    usual = _run(df, dv="time", status="event", factors=["g"])
    counted = _run(df, dv="time", entry="zero", status="event", factors=["g"])

    def logrank(res):
        return next(b["content"] for b in res["blocks"] if "Log-rank" in str(b.get("content", "")))

    assert logrank(usual) == logrank(counted)
    assert _rows(_table(usual, "Hazard Ratios"))["g [b]"][1] == pytest.approx(
        _rows(_table(counted, "Hazard Ratios"))["g [b]"][1], abs=1e-12)


def test_saved_residuals_line_up_with_the_rows():
    res = _heart_fit(save_martingale=True)
    values = res["save_columns"][0]["values"]
    assert len(values) == len(_heart())
    assert sum(values) == pytest.approx(0, abs=1e-8)


def test_proportional_hazards_check_runs_on_intervals():
    res = _heart_fit()
    assert "All terms together" in _rows(_table(res, "Proportional Hazards Check"))


@pytest.mark.parametrize("change, expected", [
    (lambda d: d.assign(start=np.where(d.index == 3, d.stop, d.start)), "1 row the entry time 'start' is not before"),
    (lambda d: d.assign(start=np.where(d.index == 5, d.start - 16, d.start)), "intervals of 1 subject overlap"),
])
def test_bad_intervals_explain_themselves(change, expected):
    res = _run(change(_heart()), dv="stop", entry="start", status="event", id="id", covariates=["age"])
    assert expected in res["blocks"][0]["content"]


def test_id_without_entry_and_imputation_are_refused():
    res = _run(_heart(), dv="stop", status="event", id="id", covariates=["age"])
    assert "give the entry time" in res["blocks"][0]["content"]
    df = _heart()
    df.loc[[4, 9], "age"] = np.nan
    res = _run(df, dv="stop", entry="start", status="event", covariates=["age"], missing="mi")
    assert "not available with entry times" in res["blocks"][0]["content"]
