"""Adjusted (directly standardised) survival curves in Survival Models.

The curves are recomputed here from statsmodels' PHReg estimates and a hand-written
Breslow or Efron baseline hazard, averaged over the sample. The SEs, which come from
riskRegression's influence functions, are compared with a bootstrap of that
recomputation.
"""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import statsmodels.api as sm

import r_bridge
from analyzer import TEST_REGISTRY

pytestmark = pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime not available")


def _run(df, **params):
    return TEST_REGISTRY["r_survival_model"]["run"](df=df, dataset_id="d", **params)


def _table(res, title):
    return next(b for b in res["blocks"] if str(b.get("title", "")).startswith(title))


def _lung():
    df = pd.read_csv(Path(__file__).resolve().parents[1] / "data" / "datasets" / "lung.csv")
    df = df[["time", "status", "sex", "age", "ph.ecog"]].dropna().reset_index(drop=True)
    df["event"] = (df.status == 2).astype(int)
    return df


def _design(df, sex):
    return np.column_stack([np.full(len(df), float(sex == 2)) if np.isscalar(sex) else (df.sex == 2).astype(float),
                            df.age, df["ph.ecog"]])


def _cumhaz(beta, X, t, e, ties):
    """Baseline cumulative hazard at each distinct event time (Breslow or Efron)."""
    r = np.exp(X @ beta)
    times = np.unique(t[e == 1])
    steps = []
    for u in times:
        risk, dead = t >= u, (t == u) & (e == 1)
        d, total, tied = dead.sum(), r[risk].sum(), r[dead].sum()
        steps.append(d / total if ties == "breslow" else sum(1 / (total - k / d * tied) for k in range(d)))
    return times, np.cumsum(steps)


def _standardised(df, ties, at, strata=None):
    t, e = df.time.to_numpy(float), df.event.to_numpy(int)
    beta = sm.PHReg(t, _design(df, None), status=e, ties=ties, strata=strata).fit(tol=1e-12).params
    groups = np.zeros(len(df), int) if strata is None else np.asarray(strata)
    out = {}
    for sex in (1, 2):
        lp = _design(df, sex) @ beta
        total = np.zeros(len(at))
        for g in np.unique(groups):
            idx = groups == g
            times, H = _cumhaz(beta, _design(df, None)[idx], t[idx], e[idx], ties)
            Ht = np.concatenate([[0], H])[np.searchsorted(times, at, side="right")]
            total += np.exp(-np.outer(Ht, np.exp(lp[idx]))).sum(axis=1)
        out[str(sex)] = total / len(df)
    return out


def _fit(df, **extra):
    params = dict(dv="time", status="event", factors=["sex"], covariates=["age", "ph.ecog"], adjusted="sex",
                  adjusted_times="200, 400")
    params.update(extra)
    return _run(df, **params)


@pytest.mark.parametrize("ties", ["breslow", "efron"])
def test_curves_and_table_match_a_hand_standardisation(ties):
    df = _lung()
    res = _fit(df, ties=ties)
    assert res["title"] != "Error", res["blocks"][0].get("content")
    fig = next(b for b in res["blocks"] if b.get("title") == "Adjusted survival curves")
    for trace in fig["plotly"]["data"]:
        x = np.array(trace["x"][1:], float)
        expect = _standardised(df, ties, x)[trace["name"]]
        np.testing.assert_allclose(trace["y"][1:], expect, atol=2e-6)
    table = _table(res, "Adjusted Survival by sex")["data"]
    expect = _standardised(df, ties, np.array([200.0, 400.0]))
    for time, level, surv, *_ in table:
        assert surv == pytest.approx(expect[level][[200, 400].index(time)], abs=2e-6)


def test_differences_are_level_minus_reference_and_ses_agree_with_a_bootstrap():
    df = _lung()
    res = _fit(df, ties="breslow", adjusted_times="300")
    surv = {row[1]: row for row in _table(res, "Adjusted Survival by sex")["data"]}
    diff = _table(res, "Adjusted Survival Differences")["data"][0]
    assert diff[1] == "2 − 1"
    assert diff[2] == pytest.approx(surv["2"][2] - surv["1"][2], abs=1e-12)
    rng = np.random.default_rng(11)
    boot = []
    for _ in range(300):
        b = df.iloc[rng.integers(0, len(df), len(df))].reset_index(drop=True)
        s = _standardised(b, "breslow", np.array([300.0]))
        boot.append((s["1"][0], s["2"][0], s["2"][0] - s["1"][0]))
    boot = np.array(boot)
    sd = boot.std(axis=0, ddof=1)
    assert surv["1"][3] == pytest.approx(sd[0], rel=0.2)
    assert surv["2"][3] == pytest.approx(sd[1], rel=0.2)
    assert diff[3] == pytest.approx(sd[2], rel=0.2)


def test_strata_get_their_own_baseline():
    df = _lung()
    df["poor"] = np.where(df["ph.ecog"] > 1, "yes", "no")
    res = _fit(df, ties="breslow", covariates=["age"], strata="poor")
    expect = None
    t, e = df.time.to_numpy(float), df.event.to_numpy(int)
    X = np.column_stack([(df.sex == 2).astype(float), df.age])
    beta = sm.PHReg(t, X, status=e, ties="breslow", strata=df.poor).fit(tol=1e-12).params
    at = np.array([200.0, 400.0])
    expect = {}
    for sex in (1, 2):
        lp = np.column_stack([np.full(len(df), float(sex == 2)), df.age]) @ beta
        total = np.zeros(2)
        for g in ("no", "yes"):
            idx = (df.poor == g).to_numpy()
            times, H = _cumhaz(beta, X[idx], t[idx], e[idx], "breslow")
            Ht = np.concatenate([[0], H])[np.searchsorted(times, at, side="right")]
            total += np.exp(-np.outer(Ht, np.exp(lp[idx]))).sum(axis=1)
        expect[str(sex)] = total / len(df)
    for time, level, surv, *_ in _table(res, "Adjusted Survival by sex")["data"]:
        assert surv == pytest.approx(expect[level][[200, 400].index(time)], abs=2e-6)


def test_integer_weights_act_like_repeated_rows_and_drop_the_ses():
    df = _lung()
    df["w"] = np.arange(len(df)) % 3 + 1
    weighted = _fit(df, weight="w", ties="breslow")
    repeated = _fit(df.loc[df.index.repeat(df.w)].reset_index(drop=True), ties="breslow")
    a = _table(weighted, "Adjusted Survival by sex")
    b = _table(repeated, "Adjusted Survival by sex")["data"]
    np.testing.assert_allclose([r[2] for r in a["data"]], [r[2] for r in b], atol=1e-9)
    assert len(a["columns"]) == 3 and "case weights" in a["footnote"]


def test_default_times_are_event_time_quartiles():
    df = _lung()
    res = _fit(df, adjusted_times="")
    times = sorted({row[0] for row in _table(res, "Adjusted Survival by sex")["data"]})
    events = np.sort(df.time[df.event == 1].to_numpy())
    expect = [float(f"{events[int(np.ceil(q * len(events))) - 1]:.3g}") for q in (0.25, 0.5, 0.75)]
    assert times == expect


@pytest.mark.parametrize("extra, expected", [
    ({"adjusted": "age"}, "'age' is not one"),
    ({"adjusted_times": "100, soon"}, "positive numbers"),
])
def test_bad_requests_explain_themselves(extra, expected):
    assert expected in _fit(_lung(), **extra)["blocks"][0]["content"]


def test_entry_times_give_a_note_instead_of_curves():
    df = _lung()
    df["zero"] = 0.0
    res = _fit(df, entry="zero")
    assert not any(str(b.get("title", "")).startswith("Adjusted") for b in res["blocks"])
    assert any("not drawn with entry times" in str(b.get("content", "")) for b in res["blocks"])
