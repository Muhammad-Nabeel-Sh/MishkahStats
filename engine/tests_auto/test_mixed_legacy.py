"""The older mixed-model analyses in r_scripts/mixed.R.

Options may come from a shared project file and column names from a shared dataset,
so neither may run code. Kenward-Roger, asymptotic and Type III results are checked
against closed forms for a balanced design and against r_mixed_model when that
dialog is present.
"""

import json
import subprocess

import numpy as np
import pandas as pd
import pytest
from scipy import stats

import mixed_methods
import r_bridge
from analyzer import TEST_REGISTRY

pytestmark = pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime not available")

needs_mixed_model = pytest.mark.skipif("r_mixed_model" not in TEST_REGISTRY, reason="r_mixed_model is not on this branch")


def _longitudinal():
    """Unbalanced repeated measures: Kenward-Roger and Satterthwaite disagree here."""
    rng = np.random.default_rng(9)
    rows = []
    for s in range(14):
        group = "a" if s % 2 else "b"
        school = f"h{s % 3}"
        klass = f"c{s % 2}"
        u0, u1 = rng.normal(0, 2), rng.normal(0, 0.5)
        for t in range(2 + s % 4):
            y = 10 + 1.2 * t + 1.5 * (group == "b") + u0 + u1 * t + rng.normal(0, 1)
            rows.append((f"s{s:02d}", group, school, klass, f"t{t}", float(t + 1), y,
                         int(y > 12), 1 + min(2, int(y // 6))))
    return pd.DataFrame(rows, columns=["subject", "group", "school", "class", "time", "t", "y", "ybin", "yord"])


def _balanced():
    """12 subjects in 2 groups, each measured at 4 times."""
    rng = np.random.default_rng(14)
    rows = []
    for s in range(12):
        group = "g1" if s < 6 else "g2"
        u = rng.normal(0, 3)
        for t in range(4):
            y = 20 + 2 * (group == "g2") + 1.5 * t + 0.8 * t * (group == "g2") + u + rng.normal(0, 1.5)
            rows.append((f"s{s:02d}", group, f"t{t}", y))
    return pd.DataFrame(rows, columns=["subject", "group", "time", "y"])


def _split_plot_f(df):
    """Mixed ANOVA by hand: group against subjects, time and interaction against the residual."""
    n_time, n_sub, n_group = df["time"].nunique(), df["subject"].nunique(), df["group"].nunique()
    n_per = df.groupby("group")["subject"].nunique().iloc[0]
    grand = df["y"].mean()
    subj = df.groupby("subject")["y"].mean()
    ss_group = n_per * n_time * ((df.groupby("group")["y"].mean() - grand) ** 2).sum()
    ss_time = n_sub * ((df.groupby("time")["y"].mean() - grand) ** 2).sum()
    ss_subj = n_time * ((subj - grand) ** 2).sum() - ss_group
    ss_cells = n_per * ((df.groupby(["group", "time"])["y"].mean() - grand) ** 2).sum()
    ss_inter = ss_cells - ss_group - ss_time
    ss_res = ((df["y"] - grand) ** 2).sum() - ss_group - ss_time - ss_subj - ss_inter
    df_subj, df_res = n_sub - n_group, (n_sub - n_group) * (n_time - 1)
    return {
        "group": (ss_group / (n_group - 1) / (ss_subj / df_subj), df_subj),
        "time": (ss_time / (n_time - 1) / (ss_res / df_res), df_res),
        "inter": (ss_inter / ((n_group - 1) * (n_time - 1)) / (ss_res / df_res), df_res),
    }


def _table(res, title):
    return next(b for b in res["blocks"] if str(b.get("title", "")).startswith(title))


def _column(block, name):
    i = [c["name"] for c in block["columns"]].index(name)
    return [row[i] for row in block["data"]]


def _floats(block, name):
    return np.array([float(x) for x in _column(block, name)])


def _lmm(df, **params):
    full = {"y": "y", "fixed": ["t", "group"], "group": ["subject"], "random": ["t"], **params}
    return TEST_REGISTRY["r_linear_mixed"]["run"](df=df, dataset_id="d", **full)


def _direct(action, df, **roles_and_options):
    """Call the R action directly: the registry forwards only options in the dialog."""
    roles = {k: v for k, v in roles_and_options.items() if isinstance(v, list)}
    options = {k: v for k, v in roles_and_options.items() if not isinstance(v, list)}
    names = [c for cols in roles.values() for c in cols]
    return r_bridge.run_r(action, {"data": {c: df[c].tolist() for c in names}, "roles": roles, **options})


def _no_quotes(path):
    """A payload that runs code without any quote characters, which emmeans would mangle."""
    codes = ",".join(str(b) for b in path.as_posix().encode())
    return f"file.create(rawToChar(as.raw(c({codes}))))"


# ── free text must not run code ─────────────────────────────────────────────

ATTACKS = [
    '(cat("x", file="{flag}") + 1) | subject',
    'cat("x", file="{flag}") | subject',
    '1 | cat("x", file="{flag}")',
    '1 | subject; cat("x", file="{flag}")',
    '1 | subject\ncat("x", file="{flag}")',
    '(1 | subject) + cat("x", file="{flag}")',
    '1 | subject) + cat("x", file="{flag}") + (1 | subject',
    'log(cat("x", file="{flag}")) | subject',
    'I(cat("x", file="{flag}")) | subject',
    'poly(t, cat("x", file="{flag}")) | subject',
    'ar1(cat("x", file="{flag}") | subject)',
    'base::cat("x", file="{flag}") | subject',
    'get("cat")("x", file="{flag}") | subject',
    '`cat`("x", file="{flag}") | subject',
    '(function() cat("x", file="{flag}"))() | subject',
    'x <- cat("x", file="{flag}")',
]

ACTIONS = {
    "linear_mixed": {"y": ["y"], "fixed": ["t"], "group": ["subject"]},
    "glmm": {"y": ["ybin"], "fixed": ["t"], "group": ["subject"]},
    "ordinal_mixed": {"y": ["yord"], "fixed": ["t"], "group": ["subject"]},
    "emmeans_compare": {"y": ["y"], "fixed": ["group"], "group": ["subject"], "spec": "group"},
    "mixed_slopes": {"y": ["y"], "fixed": ["group", "t"], "group": ["subject"], "spec": "group", "trend_var": "t"},
    "mixed_influence": {"y": ["y"], "fixed": ["t"], "group": ["subject"]},
    "mixed_diagnostics": {"y": ["y"], "fixed": ["t"], "group": ["subject"]},
}


@pytest.mark.parametrize("attack", ATTACKS)
def test_random_terms_outside_the_allow_list_are_refused_unevaluated(attack, tmp_path):
    flag = tmp_path / "flag.txt"
    res = _lmm(_longitudinal(), re_terms=attack.format(flag=flag.as_posix()))
    assert res["title"] == "Error", attack
    assert not flag.exists(), attack


@pytest.mark.parametrize("attack", ATTACKS[:1] + ATTACKS[10:11])
def test_random_terms_are_refused_by_the_glmm_too(attack, tmp_path):
    flag = tmp_path / "flag.txt"
    res = TEST_REGISTRY["r_glmm"]["run"](df=_longitudinal(), dataset_id="d", y="ybin", fixed=["t"], group=["subject"],
                                         family="nbinom", re_terms=attack.format(flag=flag.as_posix()))
    assert res["title"] == "Error", attack
    assert not flag.exists(), attack


@pytest.mark.parametrize("action", ACTIONS)
def test_every_analysis_that_shares_the_helpers_refuses_the_term(action, tmp_path):
    flag = tmp_path / "flag.txt"
    with pytest.raises(r_bridge.RComputationError, match="random term"):
        _direct(action, _longitudinal(), **ACTIONS[action],
                re_terms=f'(cat("x", file="{flag.as_posix()}") + 1) | subject')
    assert not flag.exists()


@pytest.mark.parametrize("term", ["1 + secret | subject", "df | subject", "1 | params"])
def test_random_terms_can_only_name_the_selected_columns(term):
    res = _lmm(_longitudinal().assign(secret=1.0), fixed=["t"], random=[], re_terms=term)
    assert res["title"] == "Error"
    # "selected column" before the bar, "selected grouping variable" after it.
    assert "is not a selected" in res["blocks"][0]["content"]


def _fixed_estimates(res):
    return _floats(_table(res, "Coefficient"), "Estimate")


@pytest.mark.parametrize("term, same_as", [
    ("1 + t | subject", {"random": ["t"]}),
    ("(1 + t | subject)", {"random": ["t"]}),
    ("t | subject", {"random": ["t"]}),
    ("1 | subject", {"random": []}),
    ("  1|subject # a comment", {"random": []}),
    ("0 + t | subject; 1 | subject", None),
    ("(0 + t | subject) + (1 | subject)", None),
    ("1 + t || subject", None),
    ("poly(t, 2) | subject", None),
    ("1 + log1p(t) | subject", None),
    ("1 + I(t^2) | subject", None),
])
def test_ordinary_random_terms_still_fit(term, same_as):
    df = _longitudinal()
    res = _lmm(df, random=[], re_terms=term)
    assert res["title"] != "Error", res["blocks"][0].get("content")
    if same_as is not None:
        assert _fixed_estimates(res) == pytest.approx(_fixed_estimates(_lmm(df, **same_as)), abs=1e-3)


def test_nested_groups_and_awkward_column_names_still_fit():
    df = _longitudinal().rename(columns={"t": "my time"})
    res = TEST_REGISTRY["r_linear_mixed"]["run"](
        df=df, dataset_id="d", y="y", fixed=["my time"], group=["school", "class"],
        re_terms="1 + `my time` | school\n1 | school:class")
    assert res["title"] != "Error", res["blocks"][0].get("content")
    note = next(b for b in res["blocks"] if b["type"] == "info")["content"]
    assert "school:class" in note


def test_a_glmmtmb_covariance_structure_still_fits():
    res = TEST_REGISTRY["r_glmm"]["run"](df=_longitudinal().assign(count=lambda d: d["yord"]), dataset_id="d", y="count",
                                         fixed=["t"], group=["subject"], family="nbinom", re_terms="diag(0 + t | subject)")
    assert res["title"] != "Error", res["blocks"][0].get("content")


def test_a_covariance_structure_runs_no_code(tmp_path):
    flag = tmp_path / "flag.txt"
    res = TEST_REGISTRY["r_mmrm"]["run"](df=_longitudinal(), dataset_id="d", outcome="y", time="time", subject="subject",
                                         cov_struct=f'cat("x", file="{flag.as_posix()}") + us')
    assert res["title"] == "Error"
    assert "covariance structure" in res["blocks"][0]["content"]
    assert not flag.exists()


@pytest.mark.parametrize("cov_struct", ["us", "ar1", "cs", "toep", "ad"])
def test_the_offered_covariance_structures_still_fit(cov_struct):
    res = TEST_REGISTRY["r_mmrm"]["run"](df=_balanced(), dataset_id="d", outcome="y", time="time", subject="subject",
                                         group=["group"], cov_struct=cov_struct)
    assert res["title"] != "Error", res["blocks"][0].get("content")


@pytest.mark.parametrize("option", ["trend_var", "spec"])
def test_slope_options_run_no_code(option, tmp_path):
    flag = tmp_path / "flag.txt"
    params = {"trend_var": "t", "spec": "group"}
    params[option] += f" + {_no_quotes(flag)}"
    res = TEST_REGISTRY["r_mixed_slopes"]["run"](df=_longitudinal(), dataset_id="d", y="y", fixed=["group", "t"],
                                                 group=["subject"], **params)
    assert res["title"] == "Error"
    assert "fixed effect" in res["blocks"][0]["content"]
    assert not flag.exists()


@pytest.mark.parametrize("params, expected", [
    ({"spec": "cat(1)"}, "fixed effect"),
    ({"spec": "group", "by": "cat(1)"}, "fixed effect"),
    ({"spec": "group", "contrast": "cat(1)"}, "contrast"),
])
def test_marginal_means_options_are_checked(params, expected):
    res = TEST_REGISTRY["r_emmeans_compare"]["run"](df=_longitudinal(), dataset_id="d", y="y", fixed=["group", "time"],
                                                    group=["subject"], **params)
    assert res["title"] == "Error"
    assert expected in res["blocks"][0]["content"]


def test_simple_slopes_match_the_interaction_model():
    """Slopes come from a model with group × t, so they differ by group, and equal the
    fixed effects of statsmodels' REML fit of the same random-intercept model."""
    import statsmodels.formula.api as smf

    rng = np.random.default_rng(21)
    rows = []
    for s in range(30):
        group = "ctl" if s < 15 else "trt"
        u = rng.normal(0, 1)
        for t in range(5):
            rows.append((f"s{s:02d}", group, float(t), 1 + u + 0.5 * t + 0.4 * t * (group == "trt") + rng.normal(0, 0.5)))
    df = pd.DataFrame(rows, columns=["subject", "group", "t", "y"])
    res = TEST_REGISTRY["r_mixed_slopes"]["run"](df=df, dataset_id="d", y="y", fixed=["group", "t"],
                                                 group=["subject"], spec="group", trend_var="t")
    assert res["title"] != "Error", res["blocks"][0].get("content")
    slopes = next(b for b in res["blocks"] if str(b.get("title", "")).startswith("Slopes of t"))
    got = {row[0]: float(row[1]) for row in slopes["data"]}
    fit = smf.mixedlm("y ~ group * t", df, groups=df["subject"]).fit(reml=True)
    ctl = fit.fe_params["t"]
    trt = ctl + fit.fe_params["group[T.trt]:t"]
    assert got["ctl"] == pytest.approx(ctl, abs=1e-4)
    assert got["trt"] == pytest.approx(trt, abs=1e-4)
    assert all(row[2] not in ("", "—", None) for row in slopes["data"])
    diff = next(b for b in res["blocks"] if b.get("title") == "Pairwise Differences in Slopes")
    assert float(diff["data"][0][1]) == pytest.approx(ctl - trt, abs=1e-4)


def test_gee_does_not_depend_on_row_order():
    """geeglm treats each run of consecutive rows as a cluster; shuffled rows used to split subjects."""
    df = _longitudinal()
    kw = dict(y="y", fixed=["group", "t"], group="subject", corstr="exchangeable")
    a = TEST_REGISTRY["r_gee"]["run"](df=df, dataset_id="d", **kw)
    b = TEST_REGISTRY["r_gee"]["run"](df=df.sample(frac=1, random_state=4).reset_index(drop=True), dataset_id="d", **kw)
    table_a = next(x for x in a["blocks"] if x.get("type") == "table")["data"]
    table_b = next(x for x in b["blocks"] if x.get("type") == "table")["data"]
    # Same fit either way; floating-point summation order may move the last digit.
    assert len(table_a) == len(table_b)
    for row_a, row_b in zip(table_a, table_b):
        assert len(row_a) == len(row_b)
        for cell_a, cell_b in zip(row_a, row_b):
            if isinstance(cell_a, (int, float)) and isinstance(cell_b, (int, float)):
                assert cell_a == pytest.approx(cell_b, rel=1e-9, abs=1e-12)
            else:
                assert cell_a == cell_b
    # Text ids ("s01") used to become NA inside geeglm, collapsing every SE to ~0.
    import statsmodels.api as sm
    import statsmodels.formula.api as smf
    ref = smf.gee("y ~ group + t", "subject", df, cov_struct=sm.cov_struct.Exchangeable()).fit()
    se = {row[0]: float(row[2]) for row in table_a}
    assert se["t"] == pytest.approx(ref.bse["t"], rel=0.01)
    assert se["groupb"] == pytest.approx(ref.bse["group[T.b]"], rel=0.01)


def test_simple_slopes_need_a_categorical_factor():
    df = _longitudinal()
    res = TEST_REGISTRY["r_mixed_slopes"]["run"](df=df, dataset_id="d", y="y", fixed=["group", "t"],
                                                 group=["subject"], spec="t", trend_var="t")
    assert res["title"] == "Error"


def test_slopes_and_marginal_means_still_work():
    df = _longitudinal()
    slopes = TEST_REGISTRY["r_mixed_slopes"]["run"](df=df, dataset_id="d", y="y", fixed=["group", "t"], group=["subject"],
                                                    spec="group", trend_var="t")
    assert slopes["title"] != "Error", slopes["blocks"][0].get("content")
    for contrast in ["pairwise", "trt.vs.ctrl", "eff", "poly", "consec"]:
        emm = TEST_REGISTRY["r_emmeans_compare"]["run"](df=df, dataset_id="d", y="y", fixed=["group", "time"],
                                                        group=["subject"], spec="time", by="group", contrast=contrast)
        assert emm["title"] != "Error", (contrast, emm["blocks"][0].get("content"))


@pytest.mark.parametrize("test_id, role, params", [
    ("r_linear_mixed", "fixed", {"y": "y", "group": ["subject"]}),
    ("r_linear_mixed", "group", {"y": "y", "fixed": ["t"]}),
    ("r_linear_mixed", "random", {"y": "y", "fixed": ["t"], "group": ["subject"]}),
    ("r_glmm", "fixed", {"y": "ybin", "group": ["subject"]}),
    ("r_gee", "fixed", {"y": "y", "group": "subject"}),
    ("r_ordinal_mixed", "fixed", {"y": "yord", "group": ["subject"]}),
    ("r_mmrm", "covariates", {"outcome": "y", "time": "time", "subject": "subject"}),
    ("r_multiple_imputation", "predictors", {"outcome": "y", "m": 2, "maxit": 1}),
])
def test_a_column_name_cannot_break_out_of_a_formula(test_id, role, params, tmp_path):
    flag = tmp_path / "flag.txt"
    column = f"t` + {_no_quotes(flag)} + `t"
    df = _longitudinal()
    df[column] = df["t"]
    res = TEST_REGISTRY[test_id]["run"](df=df, dataset_id="d", **{role: [column]}, **params)
    assert res["title"] == "Error"
    assert "backtick" in res["blocks"][0]["content"]
    assert not flag.exists()


def test_a_column_name_cannot_break_out_of_a_cox_imputation_formula(tmp_path):
    flag = tmp_path / "flag.txt"
    column = f"t` + {_no_quotes(flag)} + `t"
    df = _longitudinal().assign(event=lambda d: d["ybin"])
    df[column] = df["t"]
    res = TEST_REGISTRY["r_multiple_imputation"]["run"](df=df, dataset_id="d", outcome="y", predictors=["group"],
                                                        time=column, status="event", model_type="cox", m=2, maxit=1)
    assert res["title"] == "Error"
    assert not flag.exists()


# ── p_method: Kenward-Roger and asymptotic are what they say ────────────────


def test_kenward_roger_changes_the_df_and_the_inference():
    df = _longitudinal()
    sat = _table(_lmm(df, p_method="satterthwaite"), "Coefficient")
    kr = _table(_lmm(df, p_method="kenward-roger"), "Coefficient")
    assert _floats(kr, "Estimate") == pytest.approx(_floats(sat, "Estimate"), abs=1e-4)
    assert np.abs(_floats(kr, "df") - _floats(sat, "df")).max() > 0.01
    assert _floats(kr, "SE").tolist() != _floats(sat, "SE").tolist()
    assert _column(kr, "p") != _column(sat, "p")


def test_kenward_roger_has_the_exact_df_in_a_balanced_design():
    """Group means differ between subjects, so the group test has n - g = 10 df."""
    res = _lmm(_balanced(), fixed=["time", "group"], random=[], p_method="kenward-roger")
    table = _table(res, "Coefficient")
    term = _column(table, "Term").index("groupg2")
    assert _floats(table, "df")[term] == pytest.approx(10, abs=1e-4)


def test_kenward_roger_needs_reml():
    res = _lmm(_longitudinal(), p_method="kenward-roger", reml=False)
    assert "needs REML" in res["blocks"][0]["content"]


def test_an_unknown_p_method_is_refused():
    assert "p-value method" in _lmm(_longitudinal(), p_method="made-up")["blocks"][0]["content"]


def test_satterthwaite_values_are_unchanged_by_the_new_table():
    """The t-based interval and p from before, reproduced from the same fit."""
    table = _table(_lmm(_longitudinal()), "Coefficient")
    b, se, t, dfs = (_floats(table, n) for n in ("Estimate", "SE", "t", "df"))
    assert t == pytest.approx(b / se, abs=0.02)
    p = np.array(_column(table, "p"), dtype=float)
    assert p == pytest.approx(2 * stats.t.sf(np.abs(b / se), dfs), rel=0.05)


def test_asymptotic_is_a_z_test_with_a_normal_interval():
    df = _longitudinal()
    res = _lmm(df, p_method="asymptotic")
    table = _table(res, "Coefficient")
    b, se, z = (_floats(table, n) for n in ("Estimate", "SE", "z"))
    assert z == pytest.approx(b / se, abs=0.02)
    p = np.array(_column(table, "p"), dtype=float)
    assert p == pytest.approx(2 * stats.norm.sf(np.abs(b / se)), rel=0.05)
    lows = [float(c.strip("[]").split(",")[0]) for c in _column(table, "95% CI")]
    assert lows == pytest.approx(b - stats.norm.ppf(0.975) * se, abs=3e-4)
    assert set(_column(table, "df")) == {"—"}


def test_asymptotic_reports_the_same_model_details_as_the_other_methods():
    res = _lmm(_longitudinal(), p_method="asymptotic")
    assert _table(res, "Random effects")["data"]
    assert _table(res, "Model performance")["data"]
    note = next(b for b in res["blocks"] if b["type"] == "info")["content"]
    assert f"n = {len(_longitudinal())}" in note


def test_a_robust_fit_says_which_p_values_it_reports():
    """CR2 p-values come from clubSandwich's own Satterthwaite df, whatever p_method says."""
    res = _lmm(_longitudinal(), p_method="kenward-roger", robust=True)
    note = next(b for b in res["blocks"] if b["type"] == "info")["content"]
    assert "CR2" in note
    assert "kenward-roger p-values" not in note
    assert _table(res, "Coefficient")["data"]


@needs_mixed_model
@pytest.mark.parametrize("ddf, stat", [("kenward-roger", "t"), ("satterthwaite", "t"), ("asymptotic", "z")])
def test_coefficients_match_the_mixed_model_dialog(ddf, stat):
    df = _longitudinal()
    mine = _table(_lmm(df, p_method=ddf), "Coefficient")
    other = _table(TEST_REGISTRY["r_mixed_model"]["run"](
        df=df, dataset_id="d", dv="y", factors=["group"], covariates=["t"], groups=["subject"], random_slopes=["t"],
        terms="t + group", contrast="treatment", ddf=ddf, random_tests=False), "Fixed Effects")
    assert _floats(mine, "Estimate") == pytest.approx(_floats(other, "B"), abs=1e-3)
    assert _floats(mine, "SE") == pytest.approx(_floats(other, "SE"), abs=1e-3)
    assert _floats(mine, stat) == pytest.approx(_floats(other, stat), abs=0.02)
    if ddf != "asymptotic":
        assert _floats(mine, "df") == pytest.approx(_floats(other, "df"), abs=0.02)


# ── Type III: sum-to-zero coding, and labelled for what it is ───────────────


@pytest.mark.parametrize("p_method, den_df", [("satterthwaite", True), ("kenward-roger", True), ("asymptotic", False)])
def test_type3_follows_the_p_method_and_says_so(p_method, den_df):
    table = _table(_lmm(_longitudinal(), p_method=p_method, type3=True), "Type III")
    names = [c["name"] for c in table["columns"]]
    assert names[0] == "Effect" and names[2:4] == ["df", "p"]
    assert names[1] == ("F" if den_df else "Wald χ²")
    assert ("Den df" in names) == den_df
    assert "sum-to-zero" in table["footnote"].lower()


def test_type3_with_a_factor_in_an_additive_model_is_the_hand_f():
    """In a balanced additive model, the between-subjects F is the split-plot F with n - g df."""
    df = _balanced()
    table = _table(_lmm(df, fixed=["time", "group"], random=[], type3=True, p_method="kenward-roger"), "Type III")
    i = _column(table, "Effect").index("group")
    f_group, df_group = _split_plot_f(df)["group"]
    assert _floats(table, "F")[i] == pytest.approx(f_group, abs=2e-3)
    assert _floats(table, "Den df")[i] == pytest.approx(df_group, abs=1e-2)


def test_glmm_type3_is_labelled_wald():
    table = _table(TEST_REGISTRY["r_glmm"]["run"](df=_longitudinal(), dataset_id="d", y="ybin", fixed=["t", "group"],
                                                  group=["subject"], family="binomial", type3=True), "Type III")
    assert [c["name"] for c in table["columns"]] == ["Effect", "Wald χ²", "df", "p"]
    assert "Wald" in table["footnote"] and "sum-to-zero" in table["footnote"].lower()


def test_a_failed_type3_table_is_explained_without_losing_the_model():
    res = mixed_methods.assemble("linear_mixed", {"model_type": "linear mixed model", "n": 5, "type3_error": "boom",
                                                  "fixed": [{"term": "x", "estimate": 1.0, "se": 0.5, "statistic": 2.0,
                                                             "p": 0.05, "ci_low": 0.0, "ci_high": 2.0, "df": 3.0}]}, {})
    assert any("boom" in str(b.get("content")) for b in res["blocks"])
    assert _table(res, "Coefficient")["data"]


def _in_r(tmp_path, df, code):
    """The dialog offers additive fixed effects only, so interactions are tested on the helpers."""
    data, out = tmp_path / "d.csv", tmp_path / "out.json"
    df.to_csv(data, index=False)
    harness = tmp_path / "harness.R"
    harness.write_text(
        'source("dispatch.R")\n'
        f'd <- read.csv("{data.as_posix()}", stringsAsFactors = FALSE)\n'
        f'res <- local({{\n{code}\n}})\n'
        f'writeLines(jsonlite::toJSON(res, auto_unbox = TRUE, digits = NA, na = "null"), "{out.as_posix()}")\n',
        encoding="utf-8")
    proc = subprocess.run(
        [r_bridge.find_rscript(), "--vanilla", "-e", f'source("{harness.as_posix()}")'],
        cwd=r_bridge.R_SCRIPTS_DIR, env=r_bridge._r_env(), capture_output=True, text=True, timeout=300)
    assert out.exists(), proc.stderr[-2000:]
    return json.loads(out.read_text(encoding="utf-8"))


def test_type3_main_effects_with_an_interaction_are_the_anova_main_effects(tmp_path):
    """Treatment coding would test group at the first time only, which is not the ANOVA's main effect."""
    df = _balanced()
    res = _in_r(tmp_path, df, """
      f <- y ~ group * time + (1 | subject)
      list(sum = .mixed_type3_lmer(f, d, TRUE, "kenward-roger"),
           wald = .mixed_type3_lmer(f, d, TRUE, "asymptotic"),
           old_call = as.data.frame(car::Anova(lmerTest::lmer(f, data = d), type = 3, test.statistic = "F")))
    """)
    hand = _split_plot_f(df)
    rows = {r["term"]: r for r in res["sum"]}
    for term, key in [("group", "group"), ("time", "time"), ("group:time", "inter")]:
        assert rows[term]["statistic"] == pytest.approx(hand[key][0], abs=1e-3), term
        assert rows[term]["den_df"] == pytest.approx(hand[key][1], abs=1e-3), term
    assert rows["group"]["df"] == 1 and rows["time"]["df"] == 3 and rows["group:time"]["df"] == 3
    # car::Anova on the treatment-coded fit, the old call, gives a different "main effect" on the same data.
    # (lmerTest's own anova builds coding-independent Type III contrasts, so it would not show this.)
    old_group = next(row for row in res["old_call"] if row["_row"] == "group")
    assert old_group["F"] != pytest.approx(hand["group"][0], abs=1e-3)
    # The Wald chi-square is F times its numerator df.
    wald = {r["term"]: r for r in res["wald"]}
    assert wald["time"]["statistic"] == pytest.approx(3 * hand["time"][0], abs=1e-2)
    assert wald["time"]["p"] == pytest.approx(stats.chi2.sf(wald["time"]["statistic"], 3), rel=1e-6)
    assert "den_df" not in wald["time"]


def test_glmm_type3_with_an_interaction_is_sum_coded(tmp_path):
    rng = np.random.default_rng(5)
    rows = []
    for s in range(30):
        a = "a1" if s % 2 else "a2"
        u = rng.normal(0, 0.5)
        for b in ("b1", "b2", "b3"):
            for _ in range(4):
                eta = 0.5 + 0.8 * (a == "a2") + 1.0 * (b == "b2") + 1.5 * (a == "a2" and b == "b3") + u
                rows.append((f"s{s}", a, b, int(rng.random() < 1 / (1 + np.exp(-eta)))))
    df = pd.DataFrame(rows, columns=["s", "a", "b", "y"])
    res = _in_r(tmp_path, df, """
      f <- y ~ a * b + (1 | s)
      fit_with <- function(contrasts) lme4::glmer(f, data = d, family = stats::binomial(), contrasts = contrasts)
      sum_rows <- .mixed_type3_car(fit_with, f, d)
      options(contrasts = c("contr.sum", "contr.poly"))
      ref <- as.data.frame(car::Anova(lme4::glmer(f, data = d, family = stats::binomial()), type = 3))
      options(contrasts = c("contr.treatment", "contr.poly"))
      trt <- as.data.frame(car::Anova(lme4::glmer(f, data = d, family = stats::binomial()), type = 3))
      list(rows = sum_rows, ref = ref[["Chisq"]], trt = trt[["Chisq"]], terms = rownames(ref))
    """)
    got = [r["statistic"] for r in res["rows"]]
    assert [r["term"] for r in res["rows"]] == res["terms"]
    assert got == pytest.approx(res["ref"], abs=1e-3)
    main = res["terms"].index("a")
    assert abs(got[main] - res["trt"][main]) > 0.1


@needs_mixed_model
@pytest.mark.parametrize("ddf", ["satterthwaite", "kenward-roger", "asymptotic"])
def test_type3_matches_the_mixed_model_dialog_on_an_additive_model(ddf):
    df = _longitudinal()
    mine = _table(_lmm(df, p_method=ddf, type3=True), "Type III")
    other = _table(TEST_REGISTRY["r_mixed_model"]["run"](
        df=df, dataset_id="d", dv="y", factors=["group"], covariates=["t"], groups=["subject"], random_slopes=["t"],
        terms="t + group", ddf=ddf, ss_type="3", random_tests=False), "Tests of Fixed Effects")
    stat = "Wald χ²" if ddf == "asymptotic" else "F"
    assert _floats(mine, stat) == pytest.approx(_floats(other, stat), abs=2e-3)
    if ddf != "asymptotic":
        assert _floats(mine, "Den df") == pytest.approx(_floats(other, "df₂"), abs=0.02)


@needs_mixed_model
@pytest.mark.parametrize("ddf", ["satterthwaite", "kenward-roger"])
def test_type3_helper_matches_the_mixed_model_dialog_with_an_interaction(ddf, tmp_path):
    df = _longitudinal().assign(trt=lambda d: np.where(d["t"] > 2, "late", "early"))
    res = _in_r(tmp_path, df, f"""
      .mixed_type3_lmer(y ~ group * trt + t + (1 + t | subject), d, TRUE, "{ddf}")
    """)
    other = _table(TEST_REGISTRY["r_mixed_model"]["run"](
        df=df, dataset_id="d", dv="y", factors=["group", "trt"], covariates=["t"], groups=["subject"],
        random_slopes=["t"], terms="group*trt + t", ddf=ddf, ss_type="3", random_tests=False), "Tests of Fixed Effects")
    assert [r["statistic"] for r in res] == pytest.approx(_floats(other, "F").tolist(), abs=2e-3)
    assert [r["den_df"] for r in res] == pytest.approx(_floats(other, "df₂").tolist(), abs=0.02)
