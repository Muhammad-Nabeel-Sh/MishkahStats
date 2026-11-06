"""Mixed Models: r_scripts/mixed_model.R + mixed_model_methods.py.

Balanced designs have closed forms: REML variances equal the ANOVA estimators, and
F tests equal repeated-measures ANOVA with exact df. Those are computed here in
numpy, so they test the model and df method rather than lmer itself. An unbalanced
fit is compared with statsmodels, and the published sleepstudy results (Bates et
al. 2015) are reproduced.
"""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import statsmodels.formula.api as smf
from scipy import stats

import r_bridge
from analyzer import TEST_REGISTRY, analyze
from datasets import DatasetManager

pytestmark = pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime not available")


def _run(df, **params):
    return TEST_REGISTRY["r_mixed_model"]["run"](df=df, dataset_id="d", **params)


def _table(res, title):
    return next(b for b in res["blocks"] if str(b.get("title", "")).startswith(title))


def _rows(block):
    return {r[0]: r for r in block["data"]}


def _split_plot():
    """Balanced: 12 subjects in 2 groups, each measured at 4 times."""
    rng = np.random.default_rng(14)
    rows = []
    for s in range(12):
        group = "g1" if s < 6 else "g2"
        u = rng.normal(0, 3)
        for t in range(4):
            y = 20 + 2 * (group == "g2") + 1.5 * t + 0.8 * t * (group == "g2") + u + rng.normal(0, 1.5)
            rows.append((f"s{s:02d}", group, f"t{t}", y))
    return pd.DataFrame(rows, columns=["subject", "group", "time", "y"])


def _split_plot_anova(df):
    """Mixed ANOVA by hand: between tested against subjects, within against the residual."""
    n_time = df["time"].nunique()
    grand = df["y"].mean()
    subj = df.groupby("subject")["y"].mean()
    group_of = df.groupby("subject")["group"].first()
    n_sub = len(subj)
    n_group = group_of.nunique()
    g_means = df.groupby("group")["y"].mean()
    t_means = df.groupby("time")["y"].mean()
    cell = df.groupby(["group", "time"])["y"].mean()
    n_per_group = n_sub / n_group
    ss_group = n_per_group * n_time * ((g_means - grand) ** 2).sum()
    ss_subject = n_time * ((subj - subj.groupby(group_of).transform("mean")) ** 2).sum()
    ss_time = n_sub * ((t_means - grand) ** 2).sum()
    ss_cell = n_per_group * ((cell - grand) ** 2).sum()
    ss_gt = ss_cell - ss_group - ss_time
    ss_total = ((df["y"] - grand) ** 2).sum()
    ss_error = ss_total - ss_group - ss_subject - ss_time - ss_gt
    df_sub = n_sub - n_group
    df_time = n_time - 1
    df_gt = (n_group - 1) * df_time
    df_err = df_sub * df_time
    ms_sub, ms_err = ss_subject / df_sub, ss_error / df_err
    return {
        "F_group": (ss_group / (n_group - 1)) / ms_sub, "df_group": (n_group - 1, df_sub),
        "F_time": (ss_time / df_time) / ms_err, "df_time": (df_time, df_err),
        "F_gt": (ss_gt / df_gt) / ms_err, "df_gt": (df_gt, df_err),
        "var_error": ms_err, "var_subject": (ms_sub - ms_err) / n_time,
    }


@pytest.mark.parametrize("ddf", ["satterthwaite", "kenward-roger"])
@pytest.mark.parametrize("ss_type", ["1", "2", "3"])
def test_balanced_design_equals_mixed_anova_with_exact_df(ddf, ss_type):
    df = _split_plot()
    a = _split_plot_anova(df)
    res = _run(df, dv="y", factors=["group", "time"], groups=["subject"], ddf=ddf, ss_type=ss_type)
    rows = _rows(_table(res, "Tests of Fixed Effects"))
    for term, f_key, df_key in (("group", "F_group", "df_group"), ("time", "F_time", "df_time"),
                                ("group × time", "F_gt", "df_gt")):
        row = rows[term]
        assert row[1] == pytest.approx(a[f_key], rel=1e-4)
        assert row[2] == a[df_key][0]
        assert row[3] == pytest.approx(a[df_key][1], rel=1e-4)
        assert row[4] == pytest.approx(stats.f.sf(a[f_key], *a[df_key]), rel=1e-3)


def test_balanced_variances_equal_the_anova_estimators_and_derived_statistics():
    df = _split_plot()
    a = _split_plot_anova(df)
    res = _run(df, dv="y", factors=["group", "time"], groups=["subject"])
    v = _table(res, "Random Effects")["data"]
    assert v[0][0] == "subject" and v[0][1] == "Intercept"
    assert v[0][2] == pytest.approx(a["var_subject"], rel=1e-4)
    assert v[1][0] == "Residual" and v[1][2] == pytest.approx(a["var_error"], rel=1e-4)
    fit = _rows(_table(res, "Model Fit"))
    icc = a["var_subject"] / (a["var_subject"] + a["var_error"])
    assert fit["ICC: subject"][1] == pytest.approx(icc, rel=1e-4)
    assert fit["Groups: subject"][1] == 12
    assert fit["Observations per subject: mean"][1] == 4
    # Nakagawa R2 from the cell means and the variance components.
    mu = df.groupby(["group", "time"])["y"].transform("mean")
    vf = np.var(mu, ddof=1)
    total = vf + a["var_subject"] + a["var_error"]
    assert fit["R² marginal (fixed effects)"][1] == pytest.approx(vf / total, rel=1e-3)
    assert fit["R² conditional (fixed + random)"][1] == pytest.approx((vf + a["var_subject"]) / total, rel=1e-3)


def test_asymptotic_tests_are_chi_square_and_z():
    df = _split_plot()
    a = _split_plot_anova(df)
    res = _run(df, dv="y", factors=["group", "time"], groups=["subject"], ddf="asymptotic")
    block = _table(res, "Tests of Fixed Effects")
    row = _rows(block)["time"]
    assert block["columns"][1]["name"] == "Wald χ²"
    assert row[1] == pytest.approx(a["F_time"] * 3, rel=1e-4)
    assert row[3] == pytest.approx(stats.chi2.sf(a["F_time"] * 3, 3), rel=1e-2)
    assert _table(res, "Fixed Effects")["columns"][3]["name"] == "z"


def _unbalanced():
    rng = np.random.default_rng(31)
    rows = []
    for s in range(30):
        u0, u1 = rng.normal(0, 2), rng.normal(0, 0.5)
        group = "a" if s % 3 else "b"
        for t in range(int(rng.integers(3, 8))):
            rows.append((f"s{s:02d}", group, float(t), 10 + 1.5 * (group == "b") + 0.7 * t + u0 + u1 * t + rng.normal(0, 1)))
    return pd.DataFrame(rows, columns=["subject", "group", "t", "y"])


@pytest.mark.parametrize("reml", [True, False])
def test_unbalanced_random_slopes_match_statsmodels(reml):
    df = _unbalanced()
    ref = smf.mixedlm("y ~ group + t", df, groups=df["subject"], re_formula="~t").fit(
        reml=reml, method="lbfgs", gtol=1e-8, maxiter=5000)
    res = _run(df, dv="y", factors=["group"], covariates=["t"], groups=["subject"], random_slopes=["t"],
               method="reml" if reml else "ml")
    rows = _rows(_table(res, "Fixed Effects"))
    for name, key in (("Intercept", "Intercept"), ("group [b]", "group[T.b]"), ("t", "t")):
        assert rows[name][1] == pytest.approx(ref.fe_params[key], rel=1e-3)
    v = _table(res, "Random Effects")["data"]
    assert v[0][1] == "Intercept" and v[1][1] == "t"
    # SEs from the GLS formula. statsmodels' bse_fe differs by up to 2% here, so
    # it is not the reference for them.
    r = _table(res, "Correlations")["data"][0][2]
    cross = r * v[0][3] * v[1][3]
    g = np.array([[v[0][2], cross], [cross, v[1][2]]])
    V = np.eye(len(df)) * v[2][2]
    for s in df["subject"].unique():
        i = np.where(df["subject"] == s)[0]
        Z = np.column_stack([np.ones(len(i)), df["t"].to_numpy()[i]])
        V[np.ix_(i, i)] += Z @ g @ Z.T
    X = np.column_stack([np.ones(len(df)), df["group"] == "b", df["t"]]).astype(float)
    Vi = np.linalg.inv(V)
    cov = np.linalg.inv(X.T @ Vi @ X)
    beta = cov @ X.T @ Vi @ df["y"].to_numpy()
    for j, name in enumerate(("Intercept", "group [b]", "t")):
        assert rows[name][1] == pytest.approx(beta[j], rel=1e-6)
        assert rows[name][2] == pytest.approx(np.sqrt(cov[j, j]), rel=1e-6)
    assert v[0][2] == pytest.approx(ref.cov_re.iloc[0, 0], rel=5e-3)
    assert v[1][2] == pytest.approx(ref.cov_re.iloc[1, 1], rel=5e-3)
    assert v[2][2] == pytest.approx(ref.scale, rel=2e-3)
    fit = _rows(_table(res, "Model Fit"))
    label = "REML log-likelihood" if reml else "ML log-likelihood"
    assert fit[label][1] == pytest.approx(ref.llf, abs=1e-3)
    assert "Correlations of Random Effects" in [b.get("title") for b in res["blocks"]]


def test_published_sleepstudy_results():
    """Bates, Mächler, Bolker & Walker (2015), J Stat Softw 67(1)."""
    df = pd.read_csv(Path(__file__).parent / "data" / "sleepstudy.csv")
    res = _run(df, dv="Reaction", covariates=["Days"], groups=["Subject"], random_slopes=["Days"])
    rows = _rows(_table(res, "Fixed Effects"))
    assert f"{rows['Intercept'][1]:.3f}" == "251.405" and f"{rows['Intercept'][2]:.3f}" == "6.825"
    assert f"{rows['Days'][1]:.3f}" == "10.467" and f"{rows['Days'][2]:.3f}" == "1.546"
    assert f"{rows['Days'][4]:.3f}" == "6.771"
    assert rows["Days"][3] == pytest.approx(17, abs=0.5)
    v = _table(res, "Random Effects")["data"]
    assert f"{v[0][2]:.2f}" == "612.10" and f"{v[0][3]:.2f}" == "24.74"
    assert f"{v[1][2]:.2f}" == "35.07" and f"{v[1][3]:.3f}" == "5.922"
    assert f"{v[2][2]:.2f}" == "654.94" and f"{v[2][3]:.2f}" == "25.59"
    assert f"{_table(res, 'Correlations')['data'][0][2]:.3f}" == "0.066"
    assert f"{_rows(_table(res, 'Model Fit'))['REML deviance'][1]:.1f}" == "1743.6"


def test_random_term_tests_are_likelihood_ratios():
    df = _unbalanced()
    res = _run(df, dv="y", factors=["group"], covariates=["t"], groups=["subject"], random_slopes=["t"], method="ml")
    block = _table(res, "Tests of Random Effects")
    row = block["data"][0]
    assert row[1] == "slopes removed" and row[3] == 2
    full = smf.mixedlm("y ~ group + t", df, groups=df["subject"], re_formula="~t").fit(reml=False, method="lbfgs", gtol=1e-8)
    reduced = smf.mixedlm("y ~ group + t", df, groups=df["subject"]).fit(reml=False, method="lbfgs", gtol=1e-8)
    chi2 = 2 * (full.llf - reduced.llf)
    assert row[2] == pytest.approx(chi2, abs=2e-3)
    assert row[4] == pytest.approx(stats.chi2.sf(chi2, 2), rel=1e-2)
    assert "conservative" in block["footnote"]

    single = _run(df, dv="y", factors=["group"], covariates=["t"], groups=["subject"], method="ml")
    row = _table(single, "Tests of Random Effects")["data"][0]
    ols = smf.ols("y ~ group + t", df).fit()
    ri = smf.mixedlm("y ~ group + t", df, groups=df["subject"]).fit(reml=False, method="lbfgs", gtol=1e-8)
    assert row[1] == "term removed" and row[3] == 1
    assert row[2] == pytest.approx(2 * (ri.llf - ols.llf), abs=2e-3)


def test_nested_and_crossed_groups_and_typed_terms():
    rng = np.random.default_rng(6)
    rows = []
    for school in range(8):
        us = rng.normal(0, 2)
        for klass in range(3):
            uc = rng.normal(0, 1)
            for _ in range(5):
                x = rng.normal()
                rows.append((f"sch{school}", f"c{klass}", x, 50 + 2 * x + us + uc + rng.normal(0, 1)))
    df = pd.DataFrame(rows, columns=["school", "class", "x", "y"])
    res = _run(df, dv="y", covariates=["x"], groups=["school", "class"], random="(1 | school/class)")
    groups = [r[0] for r in _table(res, "Random Effects")["data"]]
    assert "class:school" in " ".join(groups).replace(" × ", ":") or "class × school" in groups
    assert "school" in groups and "Residual" in groups
    assert "(1 | school/class)" in res["blocks"][0]["content"]
    # Uncorrelated slope and intercept.
    res = _run(_unbalanced(), dv="y", covariates=["t"], groups=["subject"], random="(1 + t || subject)")
    assert res["title"] != "Error"
    assert not any(b.get("title") == "Correlations of Random Effects" for b in res["blocks"])


def test_awkward_column_names():
    df = _unbalanced().rename(columns={"subject": "subject id", "t": "time (days)", "group": "my group"})
    res = _run(df, dv="y", factors=["my group"], covariates=["time (days)"], groups=["subject id"],
               random="(1 + `time (days)` | `subject id`)", emm="`my group`")
    assert res["title"] != "Error", res["blocks"][0]["content"]
    assert "time (days)" in _rows(_table(res, "Fixed Effects"))
    assert _table(res, "Random Effects")["data"][0][0] == "subject id"


def test_marginal_means_tukey_and_simple_effects_on_a_balanced_design():
    df = _split_plot()
    a = _split_plot_anova(df)
    res = _run(df, dv="y", factors=["group", "time"], groups=["subject"], emm="time, group | time")
    means = _rows(_table(res, "Estimated Marginal Means: time"))
    assert means["t0"][1] == pytest.approx(df[df["time"] == "t0"]["y"].mean(), rel=1e-8)
    # Tukey on time: SE = sqrt(2 MSE / n), error df.
    pairs = _rows(_table(res, "Pairwise Comparisons: time"))
    diff = df[df["time"] == "t0"]["y"].mean() - df[df["time"] == "t1"]["y"].mean()
    se = np.sqrt(2 * a["var_error"] / 12)
    row = pairs["t0 - t1"]
    assert row[1] == pytest.approx(diff, rel=1e-6)
    assert row[2] == pytest.approx(se, rel=1e-4)
    assert row[3] == pytest.approx(a["df_time"][1], rel=1e-3)
    p = stats.studentized_range.sf(abs(diff / se) * np.sqrt(2), 4, a["df_time"][1])
    assert row[5] == pytest.approx(p, rel=1e-2)
    # Simple effect of group at t0: a two-group comparison with pooled variance.
    simple = _rows(_table(res, "Simple Effects of group within time"))
    t0 = df[df["time"] == "t0"]
    gd = t0[t0["group"] == "g1"]["y"].mean() - t0[t0["group"] == "g2"]["y"].mean()
    pooled = a["var_subject"] + a["var_error"]
    assert simple["t0"][3] == pytest.approx(gd ** 2 / (pooled * 2 / 6), rel=1e-3)
    assert simple["t0"][3] != round(simple["t0"][3], 3) or simple["t0"][3] == 0  # not rounded by emmeans
    assert any(b.get("title") == "Means: group | time" for b in res["blocks"])


def test_type_iii_uses_sum_coding_whatever_the_table_shows():
    df = _unbalanced()
    df = df.assign(c=np.where(df["t"] % 2 == 0, "even", "odd"))
    base = _table(_run(df, dv="y", factors=["group", "c"], groups=["subject"], contrast="sum"), "Tests of Fixed Effects")["data"]
    other = _table(_run(df, dv="y", factors=["group", "c"], groups=["subject"], contrast="treatment"), "Tests of Fixed Effects")["data"]
    assert [r[1] for r in other] == pytest.approx([r[1] for r in base], rel=1e-5)


def test_the_test_types_differ_on_unbalanced_data():
    df = _unbalanced()
    df = df.assign(c=np.where(df["t"] < 2, "early", "late"))
    values = {t: _rows(_table(_run(df, dv="y", factors=["group", "c"], groups=["subject"], ss_type=t), "Tests of Fixed Effects"))["group"][1]
              for t in "123"}
    assert len({round(v, 4) for v in values.values()}) == 3


def test_kenward_roger_really_differs_from_satterthwaite_when_it_should():
    df = _unbalanced()
    sat = _table(_run(df, dv="y", factors=["group"], covariates=["t"], groups=["subject"], random_slopes=["t"]), "Fixed Effects")
    kr = _table(_run(df, dv="y", factors=["group"], covariates=["t"], groups=["subject"], random_slopes=["t"],
                     ddf="kenward-roger"), "Fixed Effects")
    assert _rows(sat)["t"][3] != _rows(kr)["t"][3] or _rows(sat)["t"][2] != _rows(kr)["t"][2]
    assert "Kenward" in _table(_run(df, dv="y", covariates=["t"], groups=["subject"], ddf="kenward-roger"),
                               "Tests of Fixed Effects")["footnote"]


def test_missing_values_lose_only_that_observation():
    df = _split_plot()
    df.loc[[1, 9], "y"] = np.nan
    res = _run(df, dv="y", factors=["time"], groups=["subject"])
    assert f"N used = {len(df) - 2} of {len(df)}; excluded = 2" in res["blocks"][0]["content"]
    fit = _rows(_table(res, "Model Fit"))
    assert fit["Groups: subject"][1] == 12
    assert fit["Observations per subject: minimum"][1] == 3


def test_singular_fit_is_warned_about():
    rng = np.random.default_rng(2)
    df = pd.DataFrame({"s": np.repeat([f"s{i}" for i in range(10)], 5), "y": rng.normal(size=50)})
    # No between-subject variation at all.
    df["y"] = df["y"] - df.groupby("s")["y"].transform("mean")
    df["x"] = rng.normal(size=50)
    res = _run(df, dv="y", covariates=["x"], groups=["s"])
    assert any("Singular fit" in b.get("content", "") for b in res["blocks"])


def test_profile_intervals_bracket_the_estimates():
    df = _split_plot()
    v = _table(_run(df, dv="y", factors=["time"], groups=["subject"], vc_ci=True), "Random Effects")
    for row in v["data"]:
        assert row[4][0] < row[3] < row[4][1]
    assert "profile" in v["footnote"].lower()


def test_blups_sum_to_about_zero_and_are_listed():
    df = _split_plot()
    b = _table(_run(df, dv="y", factors=["time"], groups=["subject"], blups=True), "Random Effect Estimates")
    assert len(b["data"]) == 12
    assert sum(r[3] for r in b["data"]) == pytest.approx(0, abs=1e-6)


@pytest.mark.parametrize("random", [
    '(1 | system("echo pwned > {flag}"))',
    '(system("echo pwned > {flag}") | subject)',
    '(1 | subject) + system("echo pwned > {flag}")',
    "(1 | subject); system('echo pwned > {flag}')",
    "(base::log(t) | subject)",
    "(I(t^2) | subject)",
    "(t[1] | subject)",
    "(1 | group)",
    "(2 | subject)",
    "(notselected | subject)",
    "1 + t",
    "subject",
])
def test_random_terms_outside_the_allow_list_are_refused_unevaluated(random, tmp_path):
    flag = tmp_path / "flag.txt"
    res = _run(_unbalanced(), dv="y", factors=["group"], covariates=["t"], groups=["subject"],
               random=random.format(flag=flag.as_posix()))
    assert res["title"] == "Error", random
    assert not flag.exists()


@pytest.mark.parametrize("params, expected", [
    ({"groups": []}, "at least one grouping variable"),
    ({"factors": ["subject"]}, "cannot also be a fixed effect"),
    ({"groups": ["one"]}, "only one group"),
    ({"random_slopes": ["z"]}, "must also be selected"),
    ({"random_slopes": ["t"], "random": "(1 | subject)"}, "not both"),
    ({"ddf": "kenward-roger", "method": "ml"}, "needs REML"),
    ({"emm": "subject"}, "not a selected factor"),
])
def test_bad_specifications_explain_themselves(params, expected):
    df = _unbalanced().assign(one="k", z=1.0)
    full = {"dv": "y", "covariates": ["t"], "groups": ["subject"], **params}
    assert expected in _run(df, **full)["blocks"][0]["content"]


def test_more_random_effects_than_data_is_explained():
    df = pd.DataFrame({"s": [f"s{i}" for i in range(12)], "y": np.arange(12.0), "x": np.arange(12.0) % 3})
    msg = _run(df, dv="y", covariates=["x"], groups=["s"])["blocks"][0]["content"]
    assert "repeated observations" in msg or "could not be fitted" in msg


def test_a_fixed_effect_that_cannot_be_estimated_is_refused():
    df = _split_plot().assign(copy=lambda d: d["group"])
    msg = _run(df, dv="y", factors=["group", "copy"], groups=["subject"], terms="group + copy")["blocks"][0]["content"]
    assert "cannot be estimated" in msg


def test_saving_through_the_engine_lines_up_with_rows(tmp_path):
    df = _unbalanced()
    df.loc[[0, 5], "y"] = np.nan
    csv = tmp_path / "mixed.csv"
    df.to_csv(csv, index=False)
    manager = DatasetManager(data_dir=str(tmp_path / "data"))
    dataset_id = manager.import_file(csv.read_bytes(), "mixed.csv")["id"]
    res = analyze("r_mixed_model", dataset_id,
                  {"dv": "y", "covariates": ["t"], "groups": ["subject"], "save_fitted": True, "save_marginal": True,
                   "save_residuals": True, "save_marginal_residuals": True, "save_standardized": True}, manager)
    assert res["dataset_changed"] is True
    after = manager.get_df(dataset_id)
    ok = df["y"].notna().to_numpy()
    assert after["PRE_1"].isna().tolist() == (~ok).tolist()
    y = df.loc[ok, "y"].to_numpy()
    assert after.loc[ok, "PRE_1"].to_numpy() + after.loc[ok, "RES_1"].to_numpy() == pytest.approx(y, rel=1e-9)
    assert after.loc[ok, "PRM_1"].to_numpy() + after.loc[ok, "REM_1"].to_numpy() == pytest.approx(y, rel=1e-9)
    sigma = next(r for r in _table(res, "Model Fit")["data"] if r[0] == "Residual SD")[1]
    assert after.loc[ok, "ZRE_1"].to_numpy() == pytest.approx(after.loc[ok, "RES_1"].to_numpy() / sigma, rel=1e-8)
    # Marginal fits are a line in t, the same for every subject.
    design = np.column_stack([np.ones(ok.sum()), df.loc[ok, "t"]])
    line = np.linalg.lstsq(design, after.loc[ok, "PRM_1"].to_numpy(), rcond=None)[0]
    assert design @ line == pytest.approx(after.loc[ok, "PRM_1"].to_numpy(), rel=1e-8)


def test_the_options_the_dialog_always_sends_work_together():
    """Every default the dialog sends, as it sends them.

    `params$random` in R once partially matched the random_tests checkbox, which
    broke every run from the app while calls that left the option out still passed.
    """
    spec = TEST_REGISTRY["r_mixed_model"]["spec"]
    defaults = {o["name"]: o["default"] for o in spec["options"] if "default" in o}
    assert defaults["random_tests"] is True
    df = _unbalanced()
    res = _run(df, dv="y", factors=["group"], covariates=["t"], groups=["subject"], random_slopes=[], **defaults)
    assert res["title"] != "Error", res["blocks"][0]["content"]
    assert "(1 | subject)" in res["blocks"][0]["content"]
    assert _table(res, "Tests of Random Effects")["data"]


def test_one_save_option_does_not_trigger_a_similarly_named_one():
    res = _run(_unbalanced(), dv="y", covariates=["t"], groups=["subject"], save_marginal_residuals=True)
    assert [c["prefix"] for c in res["save_columns"]] == ["REM"]


@pytest.mark.parametrize("test_id", ["r_linear_model", "r_generalized_linear_model"])
def test_the_other_model_builders_accept_their_dialog_defaults(test_id):
    spec = TEST_REGISTRY[test_id]["spec"]
    defaults = {o["name"]: o["default"] for o in spec["options"] if "default" in o}
    df = pd.DataFrame({"y": [0.0, 1, 0, 1, 1, 0, 1, 1, 0, 0, 1, 0, 1, 1, 0, 1], "g": list("ab") * 8,
                       "x": [1.0, 3, 2, 5, 4, 2, 6, 7, 1, 2, 5, 3, 6, 4, 2, 8]})
    res = TEST_REGISTRY[test_id]["run"](df=df, dataset_id="d", dv="y", factors=["g"], covariates=["x"], **defaults)
    assert res["title"] != "Error", res["blocks"][0]["content"]


def test_large_dataset_uses_the_binary_path():
    rng = np.random.default_rng(1)
    s = np.repeat(np.arange(400), 15)
    df = pd.DataFrame({"s": [f"p{i}" for i in s], "x": rng.normal(size=s.size)})
    df["y"] = df["x"] + rng.normal(0, 1, 400)[s] + rng.normal(size=s.size)
    res = _run(df, dv="y", covariates=["x"], groups=["s"], random_tests=False, save_fitted=True)
    assert len(res["save_columns"][0]["values"]) == 6000
    fig = next(b for b in res["blocks"] if b.get("title") == "Residuals vs fitted")
    assert len(fig["plotly"]["data"][0]["y"]) == 5000
    assert _rows(_table(res, "Fixed Effects"))["x"][1] == pytest.approx(1, abs=0.05)
