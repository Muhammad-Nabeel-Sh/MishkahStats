"""Factor codings, per-factor coding and planned contrasts in the model builder.

Every coding's coefficients are checked against the comparison of cell means it
claims to estimate, and planned contrasts against sums of means and variances
computed here with numpy and scipy (pooled variance, Welch, cell-means models and
the logit of proportions).
"""

import numpy as np
import pandas as pd
import pytest
from scipy import stats

import r_bridge
from analyzer import TEST_REGISTRY

pytestmark = pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime not available")


def _run(test, df, **params):
    return TEST_REGISTRY[test]["run"](df=df, dataset_id="d", **params)


def _table(res, title):
    return next(b for b in res["blocks"] if str(b.get("title", "")).startswith(title))


def _rows(block):
    return {r[0]: r for r in block["data"]}


def _one_way(seed=2, sizes=(6, 9, 7, 11)):
    rng = np.random.default_rng(seed)
    rows = []
    for j, n in enumerate(sizes):
        for _ in range(n):
            rows.append((f"g{j + 1}", 10 + 1.5 * j + rng.normal(0, 1 + 0.4 * j)))
    return pd.DataFrame(rows, columns=["g", "y"])


CODING_CASES = {
    "simple": lambda m: {f"g [g{j} vs g1]": m[j - 1] - m[0] for j in (2, 3, 4)},
    "simple_last": lambda m: {f"g [g{j} vs g4]": m[j - 1] - m[3] for j in (1, 2, 3)},
    "difference": lambda m: {f"g [g{j} vs earlier]": m[j - 1] - np.mean(m[: j - 1]) for j in (2, 3, 4)},
    "repeated": lambda m: {f"g [g{j} vs g{j + 1}]": m[j - 1] - m[j] for j in (1, 2, 3)},
    "helmert": lambda m: {f"g [g{j} vs later]": m[j - 1] - np.mean(m[j:]) for j in (1, 2, 3)},
}


@pytest.mark.parametrize("coding", list(CODING_CASES))
def test_each_coding_estimates_the_comparison_it_names(coding):
    df = _one_way()
    res = _run("r_linear_model", df, dv="y", factors=["g"], contrast=coding)
    assert res["title"] != "Error", res["blocks"][0].get("content")
    rows = _rows(_table(res, "Coefficients"))
    means = df.groupby("g").y.mean().to_numpy()
    for term, value in CODING_CASES[coding](means).items():
        assert rows[term][1] == pytest.approx(value, abs=1e-10), term
    # The intercept is the unweighted mean of the group means.
    assert rows["Intercept"][1] == pytest.approx(means.mean(), abs=1e-10)


def _two_way(seed=4):
    rng = np.random.default_rng(seed)
    rows = []
    for a in ("a1", "a2", "a3"):
        for b in ("b1", "b2", "b3"):
            for _ in range(int(rng.integers(4, 9))):
                rows.append((a, b, rng.normal({"a1": 0, "a2": 1, "a3": 3}[a] + {"b1": 0, "b2": 2, "b3": 3}[b], 1)))
    return pd.DataFrame(rows, columns=["A", "B", "y"])


def test_per_factor_coding_overrides_the_default():
    res = _run("r_linear_model", _two_way(), dv="y", factors=["A", "B"], terms="A + B",
               factor_coding="A = helmert; B = polynomial")
    block = _table(res, "Coefficients")
    terms = [r[0] for r in block["data"]]
    assert "A [a1 vs later]" in terms and "B [linear]" in terms and "B [quadratic]" in terms
    assert "A: Helmert" in block["footnote"] and "B: Polynomial" in block["footnote"]


@pytest.mark.parametrize("text, expected", [
    ("C = helmert", "not a selected factor"),
    ("A = backwards", "is not a coding"),
    ("A helmert", "use Factor = coding"),
])
def test_bad_factor_coding_explains_itself(text, expected):
    res = _run("r_linear_model", _two_way(), dv="y", factors=["A", "B"], factor_coding=text)
    assert expected in res["blocks"][0]["content"]


def test_one_way_planned_contrasts_pooled_and_welch_by_hand():
    df = _one_way()
    res = _run("r_linear_model", df, dv="y", factors=["g"],
               planned="Treated vs control = g: -3 1 1 1\ng: 0 -2 1 1\ng: 0 0 -1 1")
    groups = [df.y[df.g == f"g{j}"].to_numpy() for j in range(1, 5)]
    n = np.array([len(x) for x in groups])
    m = np.array([x.mean() for x in groups])
    v = np.array([x.var(ddof=1) for x in groups])
    dfe = n.sum() - 4
    mse = ((n - 1) * v).sum() / dfe
    weights = [np.array([-3, 1, 1, 1]), np.array([0, -2, 1, 1]), np.array([0, 0, -1, 1])]
    pooled = _table(res, "Planned Contrasts: g (assuming")
    welch = _table(res, "Planned Contrasts: g (not assuming")
    assert pooled["data"][0][0] == "Treated vs control"
    assert "orthogonal" in pooled["footnote"] and "not orthogonal" not in pooled["footnote"]
    for i, c in enumerate(weights):
        est, se = c @ m, np.sqrt(mse * (c ** 2 / n).sum())
        row = pooled["data"][i]
        assert row[2] == pytest.approx(est, abs=1e-10)
        assert row[3] == pytest.approx(se, rel=1e-10)
        assert row[4] == pytest.approx(dfe)
        assert row[5] == pytest.approx(est / se, rel=1e-10)
        assert float(row[6]) == pytest.approx(2 * stats.t.sf(abs(est / se), dfe), rel=1e-6, abs=1e-12)
        terms = c ** 2 * v / n
        w_se, w_df = np.sqrt(terms.sum()), terms.sum() ** 2 / (terms ** 2 / (n - 1)).sum()
        wrow = welch["data"][i]
        assert wrow[1] == pytest.approx(est, abs=1e-10)
        assert wrow[2] == pytest.approx(w_se, rel=1e-10)
        assert wrow[3] == pytest.approx(w_df, rel=1e-10)


def test_two_way_planned_contrasts_average_cells_with_equal_weights():
    df = _two_way()
    res = _run("r_linear_model", df, dv="y", factors=["A", "B"], planned="A: -1 0 1\nA:B: 1 -1 0 -1 1 0 0 0 0")
    cells = df.groupby(["A", "B"]).y.agg(["mean", "count", "var"])
    mu = cells["mean"].unstack().to_numpy()
    n = cells["count"].unstack().to_numpy()
    dfe = len(df) - 9
    mse = ((cells["count"] - 1) * cells["var"]).sum() / dfe
    main = _table(res, "Planned Contrasts: A")["data"][0]
    c = np.array([-1, 0, 1])[:, None] * np.ones((1, 3)) / 3
    assert main[2] == pytest.approx((c * mu).sum(), abs=1e-10)
    assert main[3] == pytest.approx(np.sqrt(mse * (c ** 2 / n).sum()), rel=1e-10)
    block = _table(res, "Planned Contrasts: A × B")
    # emmeans orders cells with the first factor varying fastest.
    assert "a1 / b1, a2 / b1, a3 / b1, a1 / b2" in block["footnote"]
    w = np.array([1, -1, 0, -1, 1, 0, 0, 0, 0]).reshape(3, 3).T  # rows a, columns b
    cell = block["data"][0]
    assert cell[2] == pytest.approx((w * mu).sum(), abs=1e-10)
    assert cell[3] == pytest.approx(np.sqrt(mse * (w ** 2 / n).sum()), rel=1e-10)


def test_adjustment_and_non_orthogonal_sets_are_reported():
    res = _run("r_linear_model", _one_way(), dv="y", factors=["g"], planned="g: -1 1 0 0\ng: -1 0 1 0",
               planned_adjust="holm")
    block = _table(res, "Planned Contrasts: g")
    assert "not orthogonal" in block["footnote"] and "Holm" in block["footnote"]


@pytest.mark.parametrize("text, expected", [
    ("g: 1 1 -1 0", "not zero"),
    ("g: 1 -1", "needs 4 weights"),
    ("h: 1 -1 0 0", "not a selected factor"),
    ("g: 1 -1 x 0", "must be numbers"),
    ("g 1 -1 0 0", "use Factor: weights"),
])
def test_bad_planned_contrasts_explain_themselves(text, expected):
    res = _run("r_linear_model", _one_way(), dv="y", factors=["g"], planned=text)
    assert expected in res["blocks"][0]["content"]


def test_logistic_planned_contrast_on_the_logit_with_an_odds_ratio():
    rng = np.random.default_rng(8)
    g = np.repeat(["a", "b", "c"], [60, 80, 70])
    p = np.select([g == "a", g == "b"], [0.3, 0.5], 0.65)
    df = pd.DataFrame({"g": g, "y": (rng.random(len(g)) < p).astype(int)})
    res = _run("r_generalized_linear_model", df, dv="y", factors=["g"], family="binomial", planned="g: -2 1 1")
    row = _table(res, "Planned Contrasts: g")["data"][0]
    ph = df.groupby("g").y.mean().to_numpy()
    n = df.groupby("g").y.size().to_numpy()
    c = np.array([-2, 1, 1])
    est = c @ np.log(ph / (1 - ph))
    se = np.sqrt((c ** 2 / (n * ph * (1 - ph))).sum())
    assert row[2] == pytest.approx(est, rel=1e-7)
    assert row[3] == pytest.approx(se, rel=1e-6)
    columns = [c["name"] for c in _table(res, "Planned Contrasts: g")["columns"]]
    assert "z" in columns and "Odds ratio" in columns
    assert row[columns.index("Odds ratio")] == pytest.approx(np.exp(est), rel=1e-7)


def _repeated(seed=6):
    rng = np.random.default_rng(seed)
    rows = []
    for s in range(30):
        u = rng.normal(0, 1)
        arm = "t" if s % 2 else "c"
        for v in ("v1", "v2", "v3"):
            rows.append((f"s{s}", arm, v, 5 + u + (arm == "t") * (v != "v1") * 1.2 + rng.normal(0, 1)))
    return pd.DataFrame(rows, columns=["id", "arm", "visit", "y"])


def test_mixed_planned_contrast_matches_its_pairwise_comparison():
    res = _run("r_mixed_model", _repeated(), dv="y", factors=["arm", "visit"], groups=["id"], emm="visit",
               adjust="none", planned="visit: -1 1 0")
    planned = _table(res, "Planned Contrasts: visit")["data"][0]
    pair = next(r for r in _table(res, "Pairwise Comparisons")["data"] if "v1" in r[0] and "v2" in r[0])
    assert abs(planned[2]) == pytest.approx(abs(pair[1]), rel=1e-10)
    assert planned[4] == pytest.approx(pair[3], rel=1e-8)  # Satterthwaite df


def test_survival_planned_contrast_gives_the_hazard_ratio():
    rng = np.random.default_rng(9)
    g = np.repeat(["a", "b", "c"], 80)
    t = rng.exponential(1 / np.select([g == "a", g == "b"], [1.0, 1.5], 2.0))
    df = pd.DataFrame({"g": g, "time": t, "event": (rng.random(len(g)) < 0.85).astype(int)})
    res = _run("r_survival_model", df, dv="time", status="event", factors=["g"], planned="g: -1 0 1")
    planned = _table(res, "Planned Contrasts: g")
    hr = _rows(_table(res, "Hazard Ratios"))["g [c]"]
    columns = [c["name"] for c in planned["columns"]]
    assert planned["data"][0][columns.index("Hazard ratio")] == pytest.approx(hr[5], rel=1e-8)


def test_gee_and_glmm_accept_planned_contrasts():
    df = _repeated()
    df["hit"] = (df.y > df.y.median()).astype(int)
    gee = _run("r_gee_model", df, dv="hit", factors=["visit"], cluster="id", family="binomial", planned="visit: -1 0 1")
    assert "Odds ratio" in [c["name"] for c in _table(gee, "Planned Contrasts: visit")["columns"]]
    glmm = _run("r_generalized_mixed_model", df, dv="hit", factors=["visit"], groups=["id"], family="binomial",
                planned="visit: -1 0 1")
    assert _table(glmm, "Planned Contrasts: visit")["data"][0][2] is not None
