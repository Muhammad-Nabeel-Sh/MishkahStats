"""Survival Models: r_scripts/survival_model.R + survival_model_methods.py.

Estimates are compared with statsmodels' PHReg, a separate implementation; the
partial likelihood, Kaplan-Meier and log-rank statistics are also computed here by
hand. The Gehan 6-MP leukaemia trial is a published check.
"""

import numpy as np
import pandas as pd
import pytest
import statsmodels.api as sm
from scipy import stats

import r_bridge
from analyzer import TEST_REGISTRY, analyze
from datasets import DatasetManager

pytestmark = pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime not available")


def _run(df, **params):
    return TEST_REGISTRY["r_survival_model"]["run"](df=df, dataset_id="d", **params)


def _table(res, title):
    return next(b for b in res["blocks"] if str(b.get("title", "")).startswith(title))


def _rows(block):
    return {r[0]: r for r in block["data"]}


def _gehan():
    """Gehan (1965): remission times, 6-MP vs placebo; + marks censoring in 6-MP."""
    drug = [(6, 1), (6, 1), (6, 1), (6, 0), (7, 1), (9, 0), (10, 1), (10, 0), (11, 0), (13, 1), (16, 1), (17, 0),
            (19, 0), (20, 0), (22, 1), (23, 1), (25, 0), (32, 0), (32, 0), (34, 0), (35, 0)]
    placebo = [1, 1, 2, 2, 3, 4, 4, 5, 5, 8, 8, 8, 8, 11, 11, 12, 12, 15, 17, 22, 23]
    rows = [("6-MP", float(t), e) for t, e in drug] + [("Placebo", float(t), 1) for t in placebo]
    return pd.DataFrame(rows, columns=["arm", "time", "event"])


def _simulated():
    rng = np.random.default_rng(17)
    n = 500
    a = rng.choice(["a1", "a2"], n, p=[0.4, 0.6])
    b = rng.choice(["b1", "b2", "b3"], n, p=[0.5, 0.3, 0.2])
    x = rng.normal(0, 1, n)
    eta = 0.6 * (a == "a2") + 0.5 * (b == "b2") - 0.4 * (b == "b3") + 0.5 * x + 0.8 * ((a == "a2") & (b == "b3"))
    t = rng.exponential(1 / np.exp(eta))
    c = rng.exponential(1.5, n)
    return pd.DataFrame({"A": a, "B": b, "x": x, "time": np.minimum(t, c), "event": (t <= c).astype(float)})


def _sum_columns(values, levels):
    k = len(levels)
    m = np.zeros((len(values), k - 1))
    for i, v in enumerate(values):
        j = levels.index(v)
        m[i] = -1 if j == k - 1 else np.eye(k - 1)[j]
    return m


def _phreg(df, X, ties="efron", **kw):
    return sm.PHReg(df["time"].to_numpy(), X, status=df["event"].to_numpy(), ties=ties, **kw).fit(disp=0, maxiter=200, gtol=1e-9)


def test_published_gehan_leukaemia_trial():
    res = _run(_gehan(), dv="time", status="event", factors=["arm"])
    row = _rows(_table(res, "Hazard Ratios"))["arm [Placebo]"]
    assert f"{row[1]:.3f}" == "1.572" and f"{row[2]:.3f}" == "0.412"
    assert f"{row[5]:.2f}" == "4.82"
    fit = _rows(_table(res, "Model Fit"))
    assert fit["Events"][1] == 30 and fit["Observations (n)"][1] == 42
    assert f"{next(v for k, v in fit.items() if k.startswith('Likelihood-ratio χ²'))[1]:.2f}" == "16.35"
    # Medians: 23 (6-MP) and 8 (placebo), as in any survival textbook.
    km = _rows(_table(res, "Kaplan–Meier Summary"))
    assert km["6-MP"][3] == 23 and km["Placebo"][3] == 8


def test_gehan_breslow_ties():
    row = _rows(_table(_run(_gehan(), dv="time", status="event", factors=["arm"], ties="breslow"), "Hazard Ratios"))["arm [Placebo]"]
    assert f"{row[1]:.3f}" == "1.509"


@pytest.mark.parametrize("ties", ["efron", "breslow"])
def test_estimates_match_statsmodels_and_the_hazard_ratio_table(ties):
    df = _simulated()
    X = np.column_stack([df["B"] == "b2", df["B"] == "b3", df["x"]]).astype(float)
    ref = _phreg(df, X, ties=ties)
    res = _run(df, dv="time", status="event", factors=["B"], covariates=["x"], ties=ties)
    rows = _rows(_table(res, "Hazard Ratios"))
    for i, name in enumerate(["B [b2]", "B [b3]", "x"]):
        row = rows[name]
        assert row[1] == pytest.approx(ref.params[i], rel=1e-6)
        assert row[2] == pytest.approx(ref.bse[i], rel=1e-5)
        assert row[3] == pytest.approx(ref.params[i] / ref.bse[i], rel=1e-5)
        assert row[4] == pytest.approx(2 * stats.norm.sf(abs(ref.params[i] / ref.bse[i])), rel=1e-4)
        assert row[5] == pytest.approx(np.exp(ref.params[i]), rel=1e-6)
        q = stats.norm.ppf(0.975)
        assert row[6] == pytest.approx([np.exp(ref.params[i] - q * ref.bse[i]), np.exp(ref.params[i] + q * ref.bse[i])], rel=1e-5)
    fit = _rows(_table(res, "Model Fit"))
    assert fit["Partial log-likelihood"][1] == pytest.approx(ref.llf, rel=1e-8)


def _expected_lr(df, ss_type):
    a = _sum_columns(list(df["A"]), ["a1", "a2"])
    b = _sum_columns(list(df["B"]), ["b1", "b2", "b3"])
    ab = np.einsum("ij,ik->ijk", a, b).reshape(len(df), -1)

    def ll(*parts):
        return _phreg(df, np.column_stack(parts)).llf if parts else _null(df)

    if ss_type == "3":
        return {"A": 2 * (ll(a, b, ab) - ll(b, ab)), "B": 2 * (ll(a, b, ab) - ll(a, ab)), "A × B": 2 * (ll(a, b, ab) - ll(a, b))}
    if ss_type == "2":
        return {"A": 2 * (ll(a, b) - ll(b)), "B": 2 * (ll(a, b) - ll(a)), "A × B": 2 * (ll(a, b, ab) - ll(a, b))}
    return {"A": 2 * (ll(a) - ll()), "B": 2 * (ll(a, b) - ll(a)), "A × B": 2 * (ll(a, b, ab) - ll(a, b))}


def _null(df):
    """Efron partial log-likelihood with all coefficients 0, written out by hand."""
    t, e = df["time"].to_numpy(), df["event"].to_numpy()
    total = 0.0
    for time in np.unique(t[e == 1]):
        d = int(np.sum((t == time) & (e == 1)))
        risk = np.sum(t >= time)
        total -= sum(np.log(risk - j / d * d) for j in range(d))
    return total


@pytest.mark.parametrize("ss_type", ["1", "2", "3"])
def test_each_test_type_compares_the_right_models(ss_type):
    df = _simulated()
    rows = _rows(_table(_run(df, dv="time", status="event", factors=["A", "B"], ss_type=ss_type), "Tests of Model Effects"))
    dfs = {"A": 1, "B": 2, "A × B": 2}
    for term, chi2 in _expected_lr(df, ss_type).items():
        assert rows[term][1] == pytest.approx(chi2, rel=1e-4, abs=1e-4)
        assert rows[term][2] == dfs[term]
        assert rows[term][3] == pytest.approx(stats.chi2.sf(chi2, dfs[term]), rel=1e-3)


def test_the_test_types_disagree_on_this_unbalanced_design():
    df = _simulated()
    values = {t: _table(_run(df, dv="time", status="event", factors=["A", "B"], ss_type=t), "Tests of Model Effects")["data"][0][1]
              for t in "123"}
    assert len({round(v, 4) for v in values.values()}) == 3


def test_wald_tests_use_the_sum_coded_covariance():
    df = _simulated()
    a = _sum_columns(list(df["A"]), ["a1", "a2"])
    b = _sum_columns(list(df["B"]), ["b1", "b2", "b3"])
    ab = np.einsum("ij,ik->ijk", a, b).reshape(len(df), -1)
    ref = _phreg(df, np.column_stack([a, b, ab]))
    idx = [1, 2]
    beta = ref.params[idx]
    expected = beta @ np.linalg.solve(ref.cov_params()[np.ix_(idx, idx)], beta)
    block = _table(_run(df, dv="time", status="event", factors=["A", "B"], test="Wald"), "Tests of Model Effects")
    assert _rows(block)["B"][1] == pytest.approx(expected, rel=1e-4)
    assert block["columns"][1]["name"] == "Wald χ²"


def test_tests_do_not_depend_on_the_table_coding():
    df = _simulated()
    base = _table(_run(df, dv="time", status="event", factors=["A", "B"], contrast="sum"), "Tests of Model Effects")["data"]
    for coding in ("treatment", "treatment_last", "helmert"):
        other = _table(_run(df, dv="time", status="event", factors=["A", "B"], contrast=coding), "Tests of Model Effects")["data"]
        assert [r[1] for r in other] == pytest.approx([r[1] for r in base], rel=1e-8)


def test_coding_labels_mean_what_they_say():
    df = _simulated()
    treat = _rows(_table(_run(df, dv="time", status="event", factors=["B"]), "Hazard Ratios"))
    last = _rows(_table(_run(df, dv="time", status="event", factors=["B"], contrast="treatment_last"), "Hazard Ratios"))
    # b2 vs b1 and b1 vs b3 agree with b2 vs b1 = (b2 vs b3) - (b1 vs b3).
    assert treat["B [b2]"][1] == pytest.approx(last["B [b2]"][1] - last["B [b1]"][1], rel=1e-6)
    assert treat["B [b3]"][1] == pytest.approx(-last["B [b1]"][1], rel=1e-6)


def test_strata_match_statsmodels_and_are_not_estimated():
    df = _simulated()
    X = np.column_stack([df["A"] == "a2", df["x"]]).astype(float)
    ref = _phreg(df, X, strata=df["B"].to_numpy())
    res = _run(df, dv="time", status="event", factors=["A"], covariates=["x"], strata="B")
    rows = _rows(_table(res, "Hazard Ratios"))
    assert set(rows) == {"A [a2]", "x"}
    assert rows["x"][1] == pytest.approx(ref.params[1], rel=1e-6)
    assert rows["x"][2] == pytest.approx(ref.bse[1], rel=1e-5)
    assert "Stratified by B" in res["blocks"][0]["content"]
    tests = _rows(_table(res, "Tests of Model Effects"))
    without_x = _phreg(df, X[:, :1], strata=df["B"].to_numpy())
    assert tests["x"][1] == pytest.approx(2 * (ref.llf - without_x.llf), rel=1e-5)


def test_cluster_robust_se_matches_the_sandwich_and_forces_wald():
    df = _simulated()
    df["site"] = [f"s{i % 25}" for i in range(len(df))]
    X = df[["x"]].to_numpy(float)
    ref = sm.PHReg(df["time"].to_numpy(), X, status=df["event"].to_numpy(), ties="efron").fit(
        disp=0, groups=df["site"].to_numpy(), maxiter=200, gtol=1e-9)
    res = _run(df, dv="time", status="event", covariates=["x"], cluster="site")
    block = _table(res, "Hazard Ratios")
    assert _rows(block)["x"][1] == pytest.approx(ref.params[0], rel=1e-6)
    assert _rows(block)["x"][2] == pytest.approx(ref.bse[0], rel=2e-2)
    assert "Cluster-robust" in block["footnote"]
    tests = _table(res, "Tests of Model Effects")
    assert tests["columns"][1]["name"] == "Wald χ²" and "not valid" in tests["footnote"]
    assert _rows(tests)["x"][1] == pytest.approx(_rows(block)["x"][3] ** 2, rel=1e-8)


def test_weights_act_like_repeated_rows():
    df = _simulated().iloc[:200].reset_index(drop=True)
    w = (np.arange(200) % 3 + 1).astype(float)
    weighted = _rows(_table(_run(df.assign(w=w), dv="time", status="event", covariates=["x"], weight="w", ties="breslow"), "Hazard Ratios"))
    expanded = df.loc[np.repeat(df.index, w.astype(int))].reset_index(drop=True)
    repeated = _rows(_table(_run(expanded, dv="time", status="event", covariates=["x"], ties="breslow"), "Hazard Ratios"))
    assert weighted["x"][1] == pytest.approx(repeated["x"][1], rel=1e-8)
    assert weighted["x"][2] == pytest.approx(repeated["x"][2], rel=1e-8)


def _km_by_hand(t, e):
    s = 1.0
    out = []
    for time in np.unique(t[e == 1]):
        s *= 1 - np.sum((t == time) & (e == 1)) / np.sum(t >= time)
        out.append((time, s))
    return out


def test_kaplan_meier_curves_medians_and_logrank_by_hand():
    df = _gehan()
    res = _run(df, dv="time", status="event", factors=["arm"])
    fig = next(b for b in res["blocks"] if b.get("title") == "Kaplan–Meier curves")
    for trace in fig["plotly"]["data"]:
        g = df[df["arm"] == trace["name"]]
        expected = dict(_km_by_hand(g["time"].to_numpy(), g["event"].to_numpy()))
        got = dict(zip(trace["x"], trace["y"]))
        for time, s in expected.items():
            assert got[time] == pytest.approx(s, rel=1e-10)
        assert trace["x"][0] == 0 and trace["y"][0] == 1
    # Log-rank by hand: sum of observed minus expected over the event times.
    drug = (df["arm"] == "6-MP").to_numpy()
    t, e = df["time"].to_numpy(), df["event"].to_numpy()
    o_e, var = 0.0, 0.0
    for time in np.unique(t[e == 1]):
        r = t >= time
        n, n1 = r.sum(), (r & drug).sum()
        d = ((t == time) & (e == 1)).sum()
        d1 = ((t == time) & (e == 1) & drug).sum()
        o_e += d1 - d * n1 / n
        if n > 1:
            var += d * (n1 / n) * (1 - n1 / n) * (n - d) / (n - 1)
    text = next(b["content"] for b in res["blocks"] if "Log-rank" in b.get("content", ""))
    assert f"χ²(1) = {o_e ** 2 / var:.3f}" in text


def test_median_not_reached_is_shown_as_missing_not_invented():
    df = pd.DataFrame({"time": np.arange(1.0, 21), "event": [1.0] * 4 + [0.0] * 16, "x": np.arange(20.0) % 7})
    res = _run(df, dv="time", status="event", covariates=["x"])
    row = _table(res, "Kaplan–Meier Summary")["data"][0]
    assert row[0] == "All" and row[3] is None


def test_concordance_by_hand():
    df = _simulated().iloc[:120].reset_index(drop=True)
    res = _run(df, dv="time", status="event", covariates=["x"])
    fit = _rows(_table(res, "Model Fit"))
    beta = _rows(_table(res, "Hazard Ratios"))["x"][1]
    lp = beta * df["x"].to_numpy()
    t, e = df["time"].to_numpy(), df["event"].to_numpy()
    conc = disc = tie = 0
    for i in range(len(t)):
        if e[i] != 1:
            continue
        for j in range(len(t)):
            if t[j] > t[i]:
                if lp[i] > lp[j]:
                    conc += 1
                elif lp[i] < lp[j]:
                    disc += 1
                else:
                    tie += 1
    assert fit["Concordance (C)"][1] == pytest.approx((conc + tie / 2) / (conc + disc + tie), rel=1e-8)


def test_pairwise_hazard_ratios_and_simple_effects():
    df = _simulated()
    res = _run(df, dv="time", status="event", factors=["B"], emm="B", adjust="none")
    X = np.column_stack([df["B"] == "b2", df["B"] == "b3"]).astype(float)
    ref = _phreg(df, X)
    block = _table(res, "Pairwise Hazard Ratios")
    assert _rows(block)["b1 / b2"][1] == pytest.approx(np.exp(-ref.params[0]), rel=1e-5)
    assert _rows(block)["b2 / b3"][1] == pytest.approx(np.exp(ref.params[0] - ref.params[1]), rel=1e-5)
    res = _run(df, dv="time", status="event", factors=["A", "B"], emm="A | B")
    simple = _rows(_table(res, "Simple Effects of A within B"))
    sub = df[df["B"] == "b2"]
    one = _phreg(sub, (sub["A"] == "a2").to_numpy(float)[:, None])
    # Saturated in A x B but sharing a baseline, so close to, not equal to, a fit on b2 alone.
    assert simple["b2"][2] == pytest.approx((one.params[0] / one.bse[0]) ** 2, rel=0.15)


def test_blocks_report_likelihood_ratio_change():
    df = _simulated()
    X0 = df[["x"]].to_numpy(float)
    X1 = np.column_stack([X0, df["B"] == "b2", df["B"] == "b3"]).astype(float)
    f0, f1 = _phreg(df, X0), _phreg(df, X1)
    rows = _table(_run(df, dv="time", status="event", factors=["B"], covariates=["x"], blocks="x\nB"), "Hierarchical Blocks")["data"]
    assert rows[1][3] == pytest.approx(2 * (f1.llf - f0.llf), rel=1e-5)
    assert rows[1][4] == 2
    assert rows[0][3] == pytest.approx(2 * (f0.llf - _null(df)), rel=1e-3)


def test_proportional_hazards_check_detects_a_crossing_effect():
    rng = np.random.default_rng(5)
    n = 800
    g = rng.choice([0, 1], n)
    # Group 1: high early hazard that falls away; group 0: constant.
    t = np.where(g == 1, rng.weibull(0.5, n) * 0.7, rng.weibull(1.5, n) * 1.2)
    bad = pd.DataFrame({"g": np.where(g == 1, "yes", "no"), "time": t, "event": 1.0})
    res = _run(bad, dv="time", status="event", factors=["g"])
    assert _rows(_table(res, "Proportional Hazards Check"))["g"][3] < 0.001
    assert any("proportional hazards check flags" in b.get("content", "") for b in res["blocks"])
    good = _simulated()
    block = _table(_run(good, dv="time", status="event", covariates=["x"]), "Proportional Hazards Check")
    assert _rows(block)["x"][3] > 0.01


def test_event_value_can_be_chosen_and_text_status_works():
    df = _gehan().assign(status=lambda d: np.where(d["event"] == 1, "relapsed", "censored"))
    res = _run(df, dv="time", status="status", factors=["arm"], event="relapsed")
    assert "Event: status = relapsed; censored: censored" in res["blocks"][0]["content"]
    assert f"{_rows(_table(res, 'Hazard Ratios'))['arm [Placebo]'][1]:.3f}" == "1.572"
    # The last sort order would be "relapsed" too; the other way changes the result.
    flipped = _run(df, dv="time", status="status", factors=["arm"], event="censored")
    assert _rows(_table(flipped, "Model Fit"))["Events"][1] == 12
    assert "not a value of" in _run(df, dv="time", status="status", factors=["arm"], event="x")["blocks"][0]["content"]


def test_few_events_and_large_coefficients_are_warned_about():
    df = _gehan().assign(a=lambda d: np.arange(len(d)) % 2, b=lambda d: np.arange(len(d)) % 3, c=lambda d: np.arange(len(d)) % 5,
                         keep=1.0)
    few = df.iloc[:15].copy()
    few["event"] = [1.0] * 5 + [0.0] * 10
    res = _run(few, dv="time", status="event", covariates=["a", "b", "c"])
    assert any("Few events" in b.get("content", "") for b in res["blocks"])
    # Every event is in one group, so that hazard ratio has no finite estimate.
    sep = pd.DataFrame({"time": np.arange(1.0, 41), "g": ["a"] * 20 + ["b"] * 20, "event": [1.0] * 20 + [0.0] * 20})
    assert any("non-convergence" in b.get("content", "") for b in _run(sep, dv="time", status="event", factors=["g"])["blocks"])


@pytest.mark.parametrize("params, expected", [
    ({"status": "three"}, "needs two values"),
    ({"status": "label"}, "say which value means the event"),
    ({"status": None}, "select the event status"),
    ({"dv": "neg"}, "negative values"),
    ({"dv": "label"}, "must be numeric"),
    ({"factors": ["one"]}, "only one level"),
    ({"strata": "x"}, "cannot also be a fixed effect"),
    ({"ties": "nope"}, "ties must be"),
])
def test_bad_specifications_explain_themselves(params, expected):
    n = 30
    df = pd.DataFrame({"t": np.arange(1.0, n + 1), "e": np.arange(n) % 2, "x": np.linspace(0, 1, n), "three": np.arange(n) % 3,
                       "neg": np.linspace(-3, 3, n), "label": ["a"] * n, "one": ["k"] * n})
    full = {"dv": "t", "status": "e", "covariates": ["x"], **params}
    if full.get("status") is None:
        full.pop("status")
    assert expected in _run(df, **full)["blocks"][0]["content"]


def test_data_with_no_censoring_is_valid():
    rng = np.random.default_rng(9)
    x = rng.normal(size=120)
    df = pd.DataFrame({"x": x, "time": rng.exponential(1 / np.exp(0.5 * x)), "all_events": 1.0, "word": "died"})
    res = _run(df, dv="time", status="all_events", covariates=["x"])
    assert "censored: none" in res["blocks"][0]["content"] and _rows(_table(res, "Model Fit"))["Events"][1] == 120
    named = _run(df, dv="time", status="word", covariates=["x"], event="died")
    assert _rows(_table(named, "Model Fit"))["Events"][1] == 120
    expected = _rows(_table(res, "Hazard Ratios"))["x"][1]
    assert _rows(_table(named, "Hazard Ratios"))["x"][1] == pytest.approx(expected, rel=1e-12)


def test_status_of_all_zeros_means_no_events():
    df = pd.DataFrame({"t": np.arange(1.0, 11), "x": np.arange(10.0), "s": 0.0})
    assert "no events" in _run(df, dv="t", status="s", covariates=["x"])["blocks"][0]["content"]


def test_no_events_is_explained():
    df = pd.DataFrame({"t": np.arange(1.0, 11), "x": np.arange(10.0), "s": ["c", "c", "e", "c", "c", "c", "c", "c", "c", "c"]})
    df.loc[2, "t"] = np.nan  # The only event row drops out with its missing time.
    assert "no events" in _run(df, dv="t", status="s", covariates=["x"], event="e")["blocks"][0]["content"]


def test_nested_factors_are_explained():
    rows = [(f"S{i}", "F" if i < 5 else "M", float(j + 1 + i % 3), float(j % 2)) for i in range(12) for j in range(5)]
    df = pd.DataFrame(rows, columns=["Subject", "Sex", "t", "e"])
    msg = _run(df, dv="t", status="e", factors=["Sex", "Subject"])["blocks"][0]["content"]
    assert "'Subject' occurs in only one level of 'Sex'" in msg


def test_terms_are_held_to_the_allow_list(tmp_path):
    flag = tmp_path / "flag.txt"
    res = _run(_gehan(), dv="time", status="event", factors=["arm"],
               terms=f'arm + system("echo pwned > {flag.as_posix()}")')
    assert res["title"] == "Error" and not flag.exists()


def test_the_options_the_dialog_always_sends_work_together():
    spec = TEST_REGISTRY["r_survival_model"]["spec"]
    defaults = {o["name"]: o["default"] for o in spec["options"] if "default" in o}
    res = _run(_gehan(), dv="time", status="event", factors=["arm"], covariates=[], **defaults)
    assert res["title"] != "Error", res["blocks"][0]["content"]
    assert _table(res, "Proportional Hazards Check")
    # Our own settings must not make the package complain to the user.
    assert not any("R reported" in b.get("content", "") for b in res["blocks"])


def test_published_lung_cancer_model():
    """Therneau's NCCTG lung data, as in the survival package's documentation."""
    from pathlib import Path

    df = pd.read_csv(Path(__file__).resolve().parents[1] / "data" / "datasets" / "lung.csv")
    res = _run(df, dv="time", status="status", factors=["sex"], covariates=["age"], terms="age + sex")
    rows = _rows(_table(res, "Hazard Ratios"))
    # 0.017045 prints as 0.01704 in R, so compare within that printed precision.
    assert rows["age"][1] == pytest.approx(0.01704, abs=1e-5)
    assert rows["sex [2]"][1] == pytest.approx(-0.51322, abs=1e-5)
    fit = _rows(_table(res, "Model Fit"))
    assert f"{next(v for k, v in fit.items() if k.startswith('Likelihood-ratio χ²'))[1]:.2f}" == "14.12"
    assert f"{fit['Concordance (C)'][1]:.3f}" == "0.603"
    km = _rows(_table(res, "Kaplan–Meier Summary"))
    assert km["1"][3] == 270 and km["2"][3] == 426
    assert not any("R reported" in b.get("content", "") for b in res["blocks"])


def test_awkward_column_names():
    df = _gehan().rename(columns={"arm": "study arm", "time": "time (weeks)", "event": "event?"}).assign(**{"age (y)": lambda d: np.arange(len(d)) % 9})
    res = _run(df, dv="time (weeks)", status="event?", factors=["study arm"], covariates=["age (y)"],
               terms="`study arm` + `age (y)`", emm="`study arm`")
    assert res["title"] != "Error", res["blocks"][0]["content"]
    assert "age (y)" in _rows(_table(res, "Hazard Ratios"))
    assert _table(res, "Pairwise Hazard Ratios")


def test_saving_through_the_engine_lines_up_with_rows(tmp_path):
    df = _simulated().iloc[:80].reset_index(drop=True)
    df.loc[[3, 11], "x"] = np.nan
    csv = tmp_path / "surv.csv"
    df.to_csv(csv, index=False)
    manager = DatasetManager(data_dir=str(tmp_path / "data"))
    dataset_id = manager.import_file(csv.read_bytes(), "surv.csv")["id"]
    res = analyze("r_survival_model", dataset_id,
                  {"dv": "time", "status": "event", "covariates": ["x"], "save_linear": True, "save_risk": True,
                   "save_martingale": True, "save_deviance": True}, manager)
    assert res["dataset_changed"] is True
    assert "N used = 78 of 80; excluded = 2" in res["blocks"][0]["content"]
    after = manager.get_df(dataset_id)
    ok = df["x"].notna().to_numpy()
    assert after["LP_1"].isna().tolist() == (~ok).tolist()
    beta = _rows(_table(res, "Hazard Ratios"))["x"][1]
    x = df.loc[ok, "x"].to_numpy()
    assert after.loc[ok, "LP_1"].to_numpy() == pytest.approx(beta * (x - x.mean()), rel=1e-7, abs=1e-9)
    assert after.loc[ok, "RSK_1"].to_numpy() == pytest.approx(np.exp(after.loc[ok, "LP_1"].to_numpy()), rel=1e-8)
    # Martingale residuals sum to 0 in a model with a baseline hazard.
    assert after.loc[ok, "MAR_1"].sum() == pytest.approx(0, abs=1e-6)
    m = after.loc[ok, "MAR_1"].to_numpy()
    e = df.loc[ok, "event"].to_numpy()
    dev = np.sign(m) * np.sqrt(-2 * (m + e * np.log(np.where(e == 1, e - m, 1.0))))
    assert after.loc[ok, "DEV_1"].to_numpy() == pytest.approx(dev, rel=1e-6, abs=1e-8)


def test_large_dataset_uses_the_binary_path():
    rng = np.random.default_rng(3)
    x = rng.normal(size=6000)
    t = rng.exponential(1 / np.exp(0.5 * x))
    df = pd.DataFrame({"x": x, "time": t, "event": 1.0})
    res = _run(df, dv="time", status="event", covariates=["x"], ph_test=False, save_linear=True)
    assert len(res["save_columns"][0]["values"]) == 6000
    assert _rows(_table(res, "Hazard Ratios"))["x"][1] == pytest.approx(0.5, abs=0.05)
    fig = next(b for b in res["blocks"] if b.get("title") == "Kaplan–Meier curves")
    assert len(fig["plotly"]["data"][0]["x"]) <= 1001


def test_pairwise_hazard_ratios_with_clusters_use_the_robust_covariance():
    df = _simulated()
    df["site"] = np.arange(len(df)) % 25
    res = _run(df, dv="time", status="event", factors=["A"], covariates=["x"], cluster="site", emm="A")
    pair = _table(res, "Pairwise Hazard Ratios")["data"][0]
    coef = _rows(_table(res, "Hazard Ratios"))["A [a2]"]
    assert pair[1] == pytest.approx(1 / coef[5], rel=1e-10)
    assert pair[3] == pytest.approx(-coef[3], rel=1e-10)  # the robust z
