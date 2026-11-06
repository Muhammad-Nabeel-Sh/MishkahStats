"""Linear Models: r_scripts/model_spec.R + linear_model.R + linear_model_methods.py.

Every number is recomputed here without R: design matrices and model comparisons
in numpy, distributions from scipy. Agreement therefore tests the specification
(which SS type compares which models, what each coding's coefficient means), not
just that lm() works.
"""

import itertools

import numpy as np
import pandas as pd
import pytest
from scipy import optimize, stats

import r_bridge
from analyzer import TEST_REGISTRY, _save_columns, analyze
from datasets import DatasetManager

pytestmark = pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime not available")


def _data() -> pd.DataFrame:
    """Unbalanced 2 x 3 design with a covariate: Type I, II and III all differ."""
    rng = np.random.default_rng(12)
    sizes = {("a1", "b1"): 4, ("a1", "b2"): 9, ("a1", "b3"): 6, ("a2", "b1"): 11, ("a2", "b2"): 5, ("a2", "b3"): 8}
    rows = []
    for (a, b), n in sizes.items():
        for _ in range(n):
            x = rng.normal(10, 3)
            y = 5 + 2 * (a == "a2") + 1.5 * (b == "b2") + 3 * (a == "a2" and b == "b3") + 0.6 * x + rng.normal(0, 1.5)
            rows.append((a, b, x, y))
    return pd.DataFrame(rows, columns=["A", "B", "x", "y"])


def _run(df, **params):
    return TEST_REGISTRY["r_linear_model"]["run"](df=df, dataset_id="d", **params)


def _table(res, title):
    return next(b for b in res["blocks"] if str(b.get("title", "")).startswith(title))


def _rows(block):
    return {r[0]: r for r in block["data"]}


def _sum_columns(values, levels):
    k = len(levels)
    m = np.zeros((len(values), k - 1))
    for i, v in enumerate(values):
        j = levels.index(v)
        m[i] = -1 if j == k - 1 else np.eye(k - 1)[j]
    return m


def _design(df, terms, intercept=True):
    """Sum-coded design for terms such as ("A",), ("A", "B"), ("x",)."""
    cols = {}
    for f in ("A", "B"):
        if f in df:
            cols[f] = _sum_columns(list(df[f]), sorted(df[f].unique()))
    if "x" in df:
        cols["x"] = df[["x"]].to_numpy(float)
    parts = [np.ones((len(df), 1))] if intercept else []
    for term in terms:
        m = cols[term[0]]
        for t in term[1:]:
            m = np.einsum("ij,ik->ijk", m, cols[t]).reshape(len(df), -1)
        parts.append(m)
    return np.column_stack(parts)


def _rss(y, X):
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    return float(np.sum((y - X @ beta) ** 2))


A, B, AB = ("A",), ("B",), ("A", "B")


def _expected_ss(df, ss_type):
    y = df["y"].to_numpy(float)
    full = [A, B, AB]
    rss = lambda terms: _rss(y, _design(df, terms))
    if ss_type == "3":
        # Each term removed from the full sum-coded model, breaking marginality.
        return {"A": rss([B, AB]) - rss(full), "B": rss([A, AB]) - rss(full), "A × B": rss([A, B]) - rss(full)}
    if ss_type == "2":
        return {"A": rss([B]) - rss([A, B]), "B": rss([A]) - rss([A, B]), "A × B": rss([A, B]) - rss(full)}
    return {"A": rss([]) - rss([A]), "B": rss([A]) - rss([A, B]), "A × B": rss([A, B]) - rss(full)}


@pytest.mark.parametrize("ss_type", ["1", "2", "3"])
def test_each_ss_type_compares_the_right_models(ss_type):
    df = _data()
    y = df["y"].to_numpy(float)
    res = _run(df, dv="y", factors=["A", "B"], ss_type=ss_type)
    rows = _rows(_table(res, "Tests of Model Effects"))
    expected = _expected_ss(df, ss_type)
    rss_full = _rss(y, _design(df, [A, B, AB]))
    dfe = len(df) - 6
    dfs = {"A": 1, "B": 2, "A × B": 2}
    for term, ss in expected.items():
        row = rows[term]
        f = (ss / dfs[term]) / (rss_full / dfe)
        assert row[1] == pytest.approx(ss, rel=1e-9)
        assert row[2] == dfs[term]
        assert row[4] == pytest.approx(f, rel=1e-9)
        p = stats.f.sf(f, dfs[term], dfe)
        assert float(res_p(row)) == pytest.approx(p, rel=1e-6)
        assert row[6] == pytest.approx(ss / (ss + rss_full), rel=1e-9)
        assert row[7] == pytest.approx(max(dfs[term] * (f - 1) / (dfs[term] * (f - 1) + len(df)), 0), rel=1e-9)
    assert rows["Error"][1] == pytest.approx(rss_full, rel=1e-10)
    assert rows["Corrected total"][1] == pytest.approx(np.sum((y - y.mean()) ** 2), rel=1e-10)
    assert rows["Corrected total"][2] == len(df) - 1
    assert rows["Corrected model"][2] == 5


def res_p(row):
    """Table cells hold the raw p; a small helper so failures show the row."""
    return row[5]


def test_the_three_ss_types_disagree_on_this_unbalanced_design():
    df = _data()
    values = {t: _table(_run(df, dv="y", factors=["A", "B"], ss_type=t), "Tests of Model Effects")["data"][1][1]
              for t in "123"}
    assert len({round(v, 6) for v in values.values()}) == 3


def test_partial_eta_interval_inverts_the_noncentral_f():
    df = _data()
    rows = _rows(_table(_run(df, dv="y", factors=["A", "B"]), "Tests of Model Effects"))
    f, dfn, dfd = rows["B"][4], 2, len(df) - 6

    def limit(target):
        if stats.f.cdf(f, dfn, dfd) < target:
            return 0.0
        return optimize.brentq(lambda l: stats.ncf.cdf(f, dfn, dfd, l) - target, 1e-9, 1e4)

    # Conventional 90% interval for an F test at alpha = .05.
    expected = [lam / (lam + dfn + dfd + 1) for lam in (limit(0.95), limit(0.05))]
    assert expected[1] > 0
    assert rows["B"][8] == pytest.approx(expected, rel=1e-5, abs=1e-12)


def test_partial_eta_interval_is_zero_when_f_is_below_its_lower_tail():
    df = pd.DataFrame({"g": np.repeat(["a", "b", "c"], 10), "y": np.tile(np.arange(10.0), 3)})
    row = _rows(_table(_run(df, dv="y", factors=["g"]), "Tests of Model Effects"))["g"]
    assert row[4] == pytest.approx(0, abs=1e-9)
    assert row[8] == [0, 0]
    assert row[7] == 0


def test_regression_coefficients_and_their_derived_statistics():
    df = _data()
    X = np.column_stack([np.ones(len(df)), df["x"]])
    y = df["y"].to_numpy(float)
    beta = np.linalg.solve(X.T @ X, X.T @ y)
    e = y - X @ beta
    dfe = len(df) - 2
    s2 = e @ e / dfe
    se = np.sqrt(np.diag(s2 * np.linalg.inv(X.T @ X)))
    res = _run(df, dv="y", covariates=["x"])
    row = _rows(_table(res, "Coefficients"))["x"]
    t = beta[1] / se[1]
    r2 = 1 - e @ e / np.sum((y - y.mean()) ** 2)
    assert row[1] == pytest.approx(beta[1], rel=1e-10)
    assert row[2] == pytest.approx(se[1], rel=1e-10)
    assert row[3] == pytest.approx(beta[1] * df["x"].std() / df["y"].std(), rel=1e-10)
    assert row[4] == pytest.approx(t, rel=1e-10)
    q = stats.t.ppf(0.975, dfe)
    assert row[6] == pytest.approx([beta[1] - q * se[1], beta[1] + q * se[1]], rel=1e-9)
    assert row[7] == pytest.approx(t / np.sqrt(t * t + dfe), rel=1e-10)
    assert row[8] == pytest.approx(t * np.sqrt((1 - r2) / dfe), rel=1e-10)
    fit = _table(res, "Model Fit")["data"][0]
    assert fit[1] == pytest.approx(r2, rel=1e-10)
    assert fit[3] == pytest.approx(np.sqrt(s2), rel=1e-10)


def _one_way():
    means = {"low": 10.0, "mid": 14.0, "high": 21.0, "top": 30.0}
    wobble = np.array([-1.0, 0.0, 1.0])
    return pd.DataFrame([(k, m + w) for k, m in means.items() for w in wobble], columns=["g", "y"])


@pytest.mark.parametrize("coding, expected", [
    # Levels sort as high, low, mid, top; means 21, 10, 14, 30, grand mean 18.75.
    ("treatment", {"g [low]": -11, "g [mid]": -7, "g [top]": 9, "Intercept": 21}),
    ("treatment_last", {"g [high]": -9, "g [low]": -20, "g [mid]": -16, "Intercept": 30}),
    ("sum", {"g [high]": 2.25, "g [low]": -8.75, "g [mid]": -4.75, "Intercept": 18.75}),
    ("helmert", {"g [high vs later]": 21 - 18, "g [low vs later]": 10 - 22, "g [mid vs later]": 14 - 30, "Intercept": 18.75}),
])
def test_each_coding_means_what_its_label_says(coding, expected):
    rows = _rows(_table(_run(_one_way(), dv="y", factors=["g"], contrast=coding), "Coefficients"))
    assert set(rows) == set(expected)
    for term, value in expected.items():
        assert rows[term][1] == pytest.approx(value, abs=1e-9)


def test_polynomial_coding_recovers_a_linear_trend():
    df = pd.DataFrame({"dose": np.repeat([1, 2, 3, 4], 3), "y": 2.0 * np.repeat([1, 2, 3, 4], 3) + np.tile([-1, 0, 1], 4)})
    rows = _rows(_table(_run(df, dv="y", factors=["dose"], contrast="polynomial"), "Coefficients"))
    # With orthonormal contrast columns, the linear coefficient is 2 * ||(1,2,3,4) - mean||.
    assert rows["dose [linear]"][1] == pytest.approx(2 * np.sqrt(5), rel=1e-10)
    assert rows["dose [quadratic]"][1] == pytest.approx(0, abs=1e-9)
    assert rows["dose [cubic]"][1] == pytest.approx(0, abs=1e-9)


def test_tests_of_effects_do_not_depend_on_the_coding():
    df = _data()
    base = _table(_run(df, dv="y", factors=["A", "B"], contrast="sum"), "Tests of Model Effects")["data"]
    for coding in ("treatment", "treatment_last", "helmert", "polynomial"):
        other = _table(_run(df, dv="y", factors=["A", "B"], contrast=coding), "Tests of Model Effects")["data"]
        assert [r[1] for r in other] == pytest.approx([r[1] for r in base], rel=1e-9)


def test_ancova_marginal_means_tukey_and_equal_slopes():
    df = _data()
    y, x = df["y"].to_numpy(float), df["x"].to_numpy(float)
    levels = sorted(df["B"].unique())
    X = np.column_stack([np.ones(len(df)), _sum_columns(list(df["B"]), levels), x])
    beta = np.linalg.solve(X.T @ X, X.T @ y)
    dfe = len(df) - X.shape[1]
    s2 = np.sum((y - X @ beta) ** 2) / dfe
    V = s2 * np.linalg.inv(X.T @ X)
    L = np.column_stack([np.ones(3), _sum_columns(levels, levels), np.full(3, x.mean())])
    means, ses = L @ beta, np.sqrt(np.diag(L @ V @ L.T))

    res = _run(df, dv="y", factors=["B"], covariates=["x"], emm="B", adjust="tukey")
    emm = _rows(_table(res, "Estimated Marginal Means"))
    for i, lv in enumerate(levels):
        assert emm[lv][1] == pytest.approx(means[i], rel=1e-9)
        assert emm[lv][2] == pytest.approx(ses[i], rel=1e-9)

    pairs = _rows(_table(res, "Pairwise Comparisons"))
    for i, j in itertools.combinations(range(3), 2):
        d = L[i] - L[j]
        diff, se = d @ beta, np.sqrt(d @ V @ d)
        p = stats.studentized_range.sf(abs(diff / se) * np.sqrt(2), 3, dfe)
        row = pairs[f"{levels[i]} - {levels[j]}"]
        assert row[1] == pytest.approx(diff, rel=1e-9)
        assert float(row[4]) == pytest.approx(p, rel=1e-3)

    # Equal slopes: F for adding B x x to the model.
    Xbig = np.column_stack([X, _sum_columns(list(df["B"]), levels) * x[:, None]])
    r0, r1 = _rss(y, X), _rss(y, Xbig)
    df2 = len(df) - Xbig.shape[1]
    f = ((r0 - r1) / 2) / (r1 / df2)
    check = _rows(_table(res, "Assumption Checks"))["Equal slopes (factor × covariate terms added)"]
    assert check[1] == pytest.approx(f, rel=1e-9)
    assert check[2] == f"2, {df2}"


def test_simple_effects_within_a_factor():
    df = _data()
    y = df["y"].to_numpy(float)
    full = _design(df, [A, B, AB])
    beta = np.linalg.lstsq(full, y, rcond=None)[0]
    dfe = len(df) - 6
    s2 = np.sum((y - full @ beta) ** 2) / dfe
    V = s2 * np.linalg.inv(full.T @ full)
    blv = sorted(df["B"].unique())
    res = _run(df, dv="y", factors=["A", "B"], emm="A | B")
    rows = _rows(_table(res, "Simple Effects"))
    for lv in blv:
        grid = pd.DataFrame({"A": ["a1", "a2"], "B": [lv, lv]})
        cols = {"A": _sum_columns(list(grid["A"]), ["a1", "a2"]), "B": _sum_columns(list(grid["B"]), blv)}
        L = np.column_stack([np.ones(2), cols["A"], cols["B"],
                             np.einsum("ij,ik->ijk", cols["A"], cols["B"]).reshape(2, -1)])
        d = L[0] - L[1]
        f = (d @ beta) ** 2 / (d @ V @ d)
        assert rows[lv][3] == pytest.approx(f, rel=1e-9)
        assert rows[lv][2] == dfe
    # Means in the figure are per B level, with a trace per level.
    assert any(b.get("title") == "Means: A | B" and len(b["plotly"]["data"]) == 3 for b in res["blocks"])


def test_hierarchical_blocks_report_r2_change():
    df = _data()
    y = df["y"].to_numpy(float)
    res = _run(df, dv="y", factors=["A", "B"], covariates=["x"], blocks="x\nA + B\nA:B")
    rows = _table(res, "Hierarchical Blocks")["data"]
    sst = np.sum((y - y.mean()) ** 2)
    with_x = np.column_stack([_design(df, [A, B]), df["x"]])
    with_all = np.column_stack([_design(df, [A, B, AB]), df["x"]])
    x_only = np.column_stack([np.ones(len(df)), df["x"]])
    r1, r2, r3 = _rss(y, x_only), _rss(y, with_x), _rss(y, with_all)
    assert rows[0][2] == pytest.approx(1 - r1 / sst, rel=1e-9)
    assert rows[1][4] == pytest.approx((r1 - r2) / sst, rel=1e-9)
    df2 = len(df) - with_x.shape[1]
    assert rows[1][5] == pytest.approx(((r1 - r2) / 3) / (r2 / df2), rel=1e-9)
    assert rows[1][6] == 3 and rows[1][7] == df2
    assert rows[2][4] == pytest.approx((r2 - r3) / sst, rel=1e-9)
    # The rest of the output describes the last block.
    assert _table(res, "Model Fit")["data"][0][1] == pytest.approx(1 - r3 / sst, rel=1e-9)


def test_terms_and_blocks_together_are_refused():
    res = _run(_data(), dv="y", factors=["A"], terms="A", blocks="A")
    assert "not both" in res["blocks"][0]["content"]


def test_hc3_standard_errors():
    df = _data()
    X = np.column_stack([np.ones(len(df)), df["x"]])
    y = df["y"].to_numpy(float)
    XtXi = np.linalg.inv(X.T @ X)
    e = y - X @ (XtXi @ X.T @ y)
    h = np.einsum("ij,jk,ik->i", X, XtXi, X)
    meat = (X * (e / (1 - h))[:, None]).T @ (X * (e / (1 - h))[:, None])
    se = np.sqrt(np.diag(XtXi @ meat @ XtXi))
    res = _run(df, dv="y", covariates=["x"], robust="HC3")
    block = _table(res, "Coefficients")
    assert _rows(block)["x"][2] == pytest.approx(se[1], rel=1e-9)
    assert "HC3" in block["footnote"]


def test_weighted_least_squares_and_marginal_means():
    df = _data().assign(w=lambda d: 1 + (d["x"] > 10).astype(float))
    W = df["w"].to_numpy(float)
    y = df["y"].to_numpy(float)
    X = _design(df[["A", "B"]], [A])
    beta = np.linalg.solve((X * W[:, None]).T @ X, (X * W[:, None]).T @ y)
    res = _run(df, dv="y", factors=["A"], weight="w", contrast="sum", emm="A")
    assert _rows(_table(res, "Coefficients"))["A [a1]"][1] == pytest.approx(beta[1], rel=1e-9)
    assert _rows(_table(res, "Estimated Marginal Means"))["a1"][1] == pytest.approx(beta[0] + beta[1], rel=1e-9)


def test_no_intercept_uses_uncorrected_total():
    df = _data()
    res = _run(df, dv="y", covariates=["x"], intercept=False)
    y, x = df["y"].to_numpy(float), df["x"].to_numpy(float)
    b = x @ y / (x @ x)
    assert _rows(_table(res, "Coefficients"))["x"][1] == pytest.approx(b, rel=1e-10)
    rows = _rows(_table(res, "Tests of Model Effects"))
    assert rows["Total (uncorrected)"][1] == pytest.approx(y @ y, rel=1e-10)
    assert rows["Total (uncorrected)"][2] == len(df)
    assert "y = 0" in _table(res, "Model Fit")["footnote"]


def test_missing_values_are_reported_and_names_can_be_awkward():
    df = _data().rename(columns={"A": "my factor", "x": "dose (mg)"})
    df.loc[[0, 5], "dose (mg)"] = np.nan
    df.loc[7, "y"] = np.nan
    res = _run(df, dv="y", factors=["my factor"], covariates=["dose (mg)"],
               terms="`my factor` * `dose (mg)`", emm="`my factor`")
    head = res["blocks"][0]["content"]
    assert f"N used = {len(df) - 3} of {len(df)}" in head and "excluded = 3" in head
    rows = _rows(_table(res, "Tests of Model Effects"))
    assert "my factor × dose (mg)" in rows
    assert "dose (mg)" in _rows(_table(res, "Coefficients"))
    assert "a1" in _rows(_table(res, "Estimated Marginal Means"))


@pytest.mark.parametrize("terms", [
    'system("echo pwned > {flag}")',
    'A + system("echo pwned > {flag}")',
    "A; system('echo pwned > {flag}')",
    "base::log(x) + A",
    "A + x[1]",
    "A + (function(a) a)(x)",
    "A + get('x')",
    "A + I(system('echo pwned > {flag}'))",
    "A + log(x, 2)",
    "A + poly(x, degree = 2)",
    "A + 1",
    "A + notselected",
])
def test_term_expressions_outside_the_allow_list_are_refused(terms, tmp_path):
    flag = tmp_path / "flag.txt"
    res = _run(_data(), dv="y", factors=["A"], covariates=["x"], terms=terms.format(flag=flag.as_posix()))
    assert res["title"] == "Error"
    assert not flag.exists()


def test_allowed_term_forms():
    df = _data()
    y, x = df["y"].to_numpy(float), df["x"].to_numpy(float)
    res = _run(df, dv="y", covariates=["x"], terms="x + I(x^2)")
    X = np.column_stack([np.ones(len(df)), x, x * x])
    assert _rows(_table(res, "Coefficients"))["I(x^2)"][1] == pytest.approx(np.linalg.lstsq(X, y, rcond=None)[0][2], rel=1e-8)
    for terms, source in (("(A + B)^2", "A × B"), ("A/B", "A × B"), ("log(x) + A", "log(x)"), ("poly(x, 2)", "poly(x, 2)")):
        rows = _rows(_table(_run(df, dv="y", factors=["A", "B"], covariates=["x"], terms=terms), "Tests of Model Effects"))
        assert source in rows, terms


def test_empty_cells_refuse_type_iii_but_explain_why():
    df = _data()
    df = df[~((df["A"] == "a1") & (df["B"] == "b1"))]
    res = _run(df, dv="y", factors=["A", "B"])
    msg = res["blocks"][0]["content"]
    assert res["title"] == "Error" and "1 empty cell" in msg and "Remove that interaction" in msg
    typed = _run(df, dv="y", factors=["A", "B"], ss_type="1")
    assert typed["title"] != "Error"
    assert "aliased" in _table(typed, "Coefficients")["footnote"]


def _repeated_measures():
    """Orthodont's shape: four measurements on each subject, subjects nested in sex."""
    rng = np.random.default_rng(5)
    rows = []
    for i in range(12):
        sex = "F" if i < 5 else "M"
        for age in (8, 10, 12, 14):
            rows.append((f"S{i:02d}", sex, age, 20 + 2 * (sex == "M") + 0.6 * (age - 8) + rng.normal(0, 1)))
    return pd.DataFrame(rows, columns=["Subject", "Sex", "age", "distance"])


@pytest.mark.parametrize("ss_type", ["2", "3"])
@pytest.mark.parametrize("terms", ["", "Subject + Sex + age", "Sex/Subject + age"])
def test_nested_factors_are_explained_not_sent_to_type_i(ss_type, terms):
    res = _run(_repeated_measures(), dv="distance", factors=["Sex", "Subject"], covariates=["age"],
               ss_type=ss_type, terms=terms)
    msg = res["blocks"][0]["content"]
    assert res["title"] == "Error"
    assert "'Subject' occurs in only one level of 'Sex'" in msg
    assert "Linear Mixed Model" in msg and "Changing the SS type would not fix this" in msg
    assert "use Type I" not in msg and "empty cell" not in msg


def test_type_i_on_nested_factors_warns_at_the_top():
    res = _run(_repeated_measures(), dv="distance", factors=["Subject", "Sex"], covariates=["age"], ss_type="1")
    assert res["title"] != "Error"
    warned = [b["content"] for b in res["blocks"] if b.get("type") == "warning"]
    assert any("Do not interpret these tests for Subject and Sex" in w and "absorbs" in w for w in warned)


@pytest.mark.parametrize("params", [
    {"factors": ["Subject"], "covariates": ["age"]},  # the advice: keep only one of the two
    {"factors": ["Sex"], "covariates": ["age"]},
])
def test_following_the_advice_gives_a_clean_fit(params):
    res = _run(_repeated_measures(), dv="distance", **params)
    assert res["title"] != "Error"
    assert not any("nested within" in b.get("content", "") for b in res["blocks"])


def test_crossed_factors_with_a_gap_are_not_called_nested():
    df = _data()
    df = df[~((df["A"] == "a1") & (df["B"] == "b1"))]
    res = _run(df, dv="y", factors=["A", "B"], ss_type="1")
    assert not any("nested within" in b.get("content", "") for b in res["blocks"])


@pytest.mark.parametrize("params, expected", [
    ({"factors": []}, "at least one factor or covariate"),
    ({"factors": ["A"], "covariates": ["A"]}, "both as a factor and as a covariate"),
    ({"factors": ["y"]}, "cannot also be a predictor"),
    ({"factors": ["one"]}, "only one level"),
    ({"factors": ["id"]}, "should it be a covariate"),
    ({"factors": ["A"], "covariates": ["label"]}, "must be numeric"),
    ({"factors": ["A"], "emm": "B"}, "not a selected factor"),
    ({"factors": ["A"], "weight": "neg"}, "cannot be negative"),
])
def test_bad_specifications_explain_themselves(params, expected):
    df = _data().assign(one="k", id=[f"p{i:04d}" for i in range(len(_data()))] * 1, label="z", neg=-1.0)
    df = pd.concat([df] * 4, ignore_index=True).assign(id=lambda d: [f"p{i:04d}" for i in range(len(d))])
    assert expected in _run(df, dv="y", **params)["blocks"][0]["content"]


def test_saturated_model_is_refused():
    df = pd.DataFrame({"g": ["a", "b", "c"], "y": [1.0, 2.0, 3.0]})
    assert "no residual variance" in _run(df, dv="y", factors=["g"])["blocks"][0]["content"]


def test_large_dataset_uses_the_binary_path_and_thins_plots():
    rng = np.random.default_rng(3)
    df = pd.DataFrame({"g": rng.choice(["a", "b", "c"], 8000), "x": rng.normal(size=8000)})
    df["y"] = df["x"] + rng.normal(size=8000)
    res = _run(df, dv="y", factors=["g"], covariates=["x"], save_residuals=True)
    assert len(res["save_columns"][0]["values"]) == 8000
    fig = next(b for b in res["blocks"] if b.get("title") == "Residuals vs fitted")
    assert len(fig["plotly"]["data"][0]["y"]) == 5000


@pytest.fixture
def manager(tmp_path):
    return DatasetManager(data_dir=str(tmp_path / "data"))


def test_saving_through_the_engine_adds_undoable_labelled_columns(manager, tmp_path):
    df = _data()
    df.loc[[1, 4], "x"] = np.nan
    csv = tmp_path / "lm.csv"
    df.to_csv(csv, index=False)
    dataset_id = manager.import_file(csv.read_bytes(), "lm.csv")["id"]
    version = manager.version(dataset_id)

    res = analyze("r_linear_model", dataset_id, {"dv": "y", "covariates": ["x"], "save_residuals": True,
                                                 "save_cooks": True}, manager)
    assert res["dataset_changed"] is True and "save_columns" not in res
    assert any("RES_1" in b.get("content", "") and b.get("type") == "success" for b in res["blocks"])
    assert manager.version(dataset_id) != version

    after = manager.get_df(dataset_id)
    assert list(after.columns) == ["A", "B", "x", "y", "RES_1", "COO_1"]
    assert after["RES_1"].isna().tolist() == df["x"].isna().tolist()
    ok = df["x"].notna()
    X = np.column_stack([np.ones(ok.sum()), df.loc[ok, "x"]])
    y = df.loc[ok, "y"].to_numpy(float)
    assert after.loc[ok, "RES_1"].to_numpy() == pytest.approx(y - X @ np.linalg.lstsq(X, y, rcond=None)[0], rel=1e-9)
    labels = {v["name"]: v for v in manager.meta(dataset_id)["variables"]}
    assert labels["RES_1"]["label"] == "Residuals of y" and labels["RES_1"]["measure"] == "scale"
    assert any("RES_1" in entry["syntax"] for entry in manager.syntax_log(dataset_id))

    # A second run gets new names rather than overwriting, and every run saves.
    analyze("r_linear_model", dataset_id, {"dv": "y", "covariates": ["x"], "save_residuals": True}, manager)
    assert "RES_2" in manager.get_df(dataset_id).columns
    manager.undo(dataset_id)
    assert "RES_2" not in manager.get_df(dataset_id).columns and "RES_1" in manager.get_df(dataset_id).columns
    manager.undo(dataset_id)
    assert list(manager.get_df(dataset_id).columns) == ["A", "B", "x", "y"]


def test_saving_is_refused_when_the_dataset_changed_meanwhile(manager, tmp_path):
    csv = tmp_path / "lm.csv"
    _data().to_csv(csv, index=False)
    dataset_id = manager.import_file(csv.read_bytes(), "lm.csv")["id"]
    result = {"blocks": [], "_read_version": manager.version(dataset_id) - 1,
              "save_columns": [{"prefix": "RES", "label": "r", "values": [0.0] * len(_data())}]}
    _save_columns(result, dataset_id, manager)
    assert "changed" in result["blocks"][0]["content"] and "dataset_changed" not in result
    assert "RES_1" not in manager.get_df(dataset_id).columns


def test_nist_handbook_two_way_anova():
    """Published F values for a balanced design (all SS types agree on it)."""
    from validation.reference import _LABS

    df = pd.DataFrame([(f"Lab {a}", f"Material {b}", v) for (a, b), vs in _LABS.items() for v in vs],
                      columns=["lab", "material", "y"])
    for ss_type in "123":
        rows = _rows(_table(_run(df, dv="y", factors=["lab", "material"], ss_type=ss_type), "Tests of Model Effects"))
        assert f"{rows['lab'][4]:.2f}" == "100.28"
        assert f"{rows['material'][4]:.2f}" == "21.81"
        assert f"{rows['lab × material'][4]:.2f}" == "1.34"


def test_saved_values_line_up_with_rows():
    df = _data()
    df.loc[[2, 9], "x"] = np.nan
    res = _run(df, dv="y", covariates=["x"], save_fitted=True, save_residuals=True, save_leverage=True,
               save_cooks=True, save_studentized=True, save_standardized=True, save_deleted=True)
    by = {c["prefix"]: c["values"] for c in res["save_columns"]}
    assert set(by) == {"PRE", "RES", "ZRE", "SRE", "SDR", "HAT", "COO"}
    ok = df["x"].notna().to_numpy()
    X = np.column_stack([np.ones(ok.sum()), df.loc[ok, "x"]])
    y = df.loc[ok, "y"].to_numpy(float)
    H = X @ np.linalg.inv(X.T @ X) @ X.T
    h = np.diag(H)
    e = y - H @ y
    dfe = ok.sum() - 2
    s = np.sqrt(e @ e / dfe)
    sre = e / (s * np.sqrt(1 - h))
    s_i = np.sqrt((e @ e - e * e / (1 - h)) / (dfe - 1))
    expected = {"PRE": y - e, "RES": e, "ZRE": e / s, "SRE": sre, "SDR": e / (s_i * np.sqrt(1 - h)), "HAT": h,
                "COO": sre * sre * h / (1 - h) / 2}
    for prefix, values in expected.items():
        got = by[prefix]
        assert len(got) == len(df)
        assert got[2] is None and got[9] is None
        assert np.array([v for v in got if v is not None]) == pytest.approx(values, rel=1e-9)
