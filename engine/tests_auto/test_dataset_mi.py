"""Multiple imputation as a dataset state: impute once, then every analysis runs on
each imputation and is pooled (``prep_multiple_imputation``, ``case_state``, ``mi_pool``)."""

import numpy as np
import pandas as pd
import pytest
from scipy import stats

import mi_pool
import r_bridge
from analyzer import analyze
from datasets import DatasetManager

pytestmark = pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime not available")


@pytest.fixture()
def imputed(tmp_path):
    rng = np.random.default_rng(8)
    n = 120
    x = rng.normal(0, 1, n)
    df = pd.DataFrame({"x": x, "y": 2 + x + rng.normal(0, 1, n), "post": 0.0,
                       "g": np.where(rng.random(n) < 0.5, "a", "b")})
    df["post"] = df.y + 0.5 + rng.normal(0, 0.5, n)
    df.loc[rng.choice(n, 30, replace=False), "x"] = np.nan
    df.loc[rng.choice(n, 15, replace=False), "post"] = np.nan
    csv = tmp_path / "d.csv"
    df.to_csv(csv, index=False)
    manager = DatasetManager(data_dir=str(tmp_path / "data"))
    ds = manager.import_file(csv.read_bytes(), "d.csv")["id"]
    res = analyze("prep_multiple_imputation", ds, {"variables": ["x", "y", "post", "g"], "m": 5, "seed": 3}, manager)
    assert res.get("title") != "Error", res
    target = next(d["id"] for d in manager.list_datasets() if str(d["id"]).endswith("_imputed"))
    return manager, ds, target


def test_the_new_dataset_stacks_m_completed_copies(imputed):
    manager, ds, target = imputed
    orig, stacked = manager.get_df(ds), manager.get_df(target)
    assert len(stacked) == 5 * len(orig)
    assert sorted(stacked["Imputation_"].unique()) == [1, 2, 3, 4, 5]
    assert not stacked[["x", "post"]].isna().any().any()
    # Observed values are kept.
    first = stacked[stacked.Imputation_ == 1].reset_index(drop=True)
    obs = orig.x.notna()
    np.testing.assert_allclose(first.x[obs], orig.x[obs])
    assert manager.get_state(target, "imputation") == "Imputation_"


def test_paired_t_is_pooled_by_rubins_rules(imputed):
    manager, _, target = imputed
    stacked = manager.get_df(target)
    out = analyze("paired_ttest", target, {"dv1": "post", "dv2": "y"}, manager)
    assert out.get("mi_pooled", {}).get("m") == 5
    q, u = [], []
    for i in range(1, 6):
        d = stacked[stacked.Imputation_ == i]
        diff = (d.post - d.y).to_numpy()
        q.append(diff.mean())
        u.append(diff.var(ddof=1) / len(diff))
    r = mi_pool.rubin(np.array(q), np.array(u), len(stacked) / 5 - 1)
    table = next(b for b in out["blocks"] if str(b.get("title", "")).startswith("Paired Samples Test"))
    rows = {row[0]: row[1] for row in table["data"]}
    assert float(rows["Mean difference"]) == pytest.approx(r["est"], rel=1e-5)
    assert float(rows["SE of differences"]) == pytest.approx(r["se"], rel=1e-5)
    assert float(rows["t"]) == pytest.approx(r["est"] / r["se"], rel=1e-5)
    assert float(rows["p-value"]) == pytest.approx(2 * stats.t.sf(abs(r["est"] / r["se"]), r["df"]), rel=1e-3)


def test_independent_t_is_pooled_by_rubins_rules_as_mice_pools_it(imputed, tmp_path):
    """Student's column is lm(x ~ g) pooled by mice (Barnard–Rubin df with n − 2); Welch's column is
    Rubin's rules on each imputation's Welch difference and SE, with the first imputation's Welch df."""
    manager, _, target = imputed
    stacked = manager.get_df(target)
    out = analyze("independent_ttest", target, {"dv": "x", "group": "g"}, manager)
    table = next(b for b in out["blocks"] if str(b.get("title", "")).startswith("Test Results"))
    assert "pooled, Rubin's rules" in table["title"]
    rows = {r[0]: r for r in table["data"]}
    stacked = stacked.assign(one="all")
    est, se, df, p = _mice_by_group(tmp_path, stacked, "one", "x ~ g", "")["all"]["gb"]
    g1, g2 = [r[0] for r in next(b for b in out["blocks"] if str(b.get("title", "")).startswith("Group Statistics"))["data"]]
    sign = 1 if (g1, g2) == ("b", "a") else -1  # lm's coefficient gb is mean(b) - mean(a)
    assert float(rows["Difference (G1 - G2)"][1]) == pytest.approx(sign * est, rel=1e-5)
    assert float(rows["SE of Difference"][1]) == pytest.approx(se, rel=1e-5)
    assert float(rows["df"][1]) == pytest.approx(df, rel=1e-3)
    assert float(rows["p-value"][1]) == pytest.approx(p, rel=1e-3)
    lo, hi = float(rows["95% CI Lower"][1]), float(rows["95% CI Upper"][1])
    assert (lo + hi) / 2 == pytest.approx(sign * est, rel=1e-5)
    assert (hi - lo) / 2 == pytest.approx(stats.t.ppf(0.975, df) * se, rel=1e-3)
    q, u, dfs = [], [], []
    for i in range(1, 6):
        d = stacked[stacked.Imputation_ == i]
        a, b = d.x[d.g == g1], d.x[d.g == g2]
        va, vb = a.var(ddof=1) / len(a), b.var(ddof=1) / len(b)
        q.append(a.mean() - b.mean())
        u.append(va + vb)
        dfs.append((va + vb) ** 2 / (va ** 2 / (len(a) - 1) + vb ** 2 / (len(b) - 1)))
    r = mi_pool.rubin(np.array(q), np.array(u), dfs[0])
    assert float(rows["Difference (G1 - G2)"][2]) == pytest.approx(r["est"], rel=1e-5)
    assert float(rows["SE of Difference"][2]) == pytest.approx(r["se"], rel=1e-5)
    assert float(rows["df"][2]) == pytest.approx(r["df"], rel=1e-3)


def test_simple_regression_is_pooled_with_mices_default_df(imputed, tmp_path):
    manager, _, target = imputed
    out = analyze("simple_linear_regression", target, {"dv": "y", "predictor": "x"}, manager)
    coef = next(b for b in out["blocks"] if str(b.get("title", "")).startswith("Regression Coefficients"))
    assert "Barnard & Rubin" in coef["footnote"] and "dfcom" not in out
    ref = _mice_by_group(tmp_path, manager.get_df(target).assign(one="all"), "one", "y ~ x", "")["all"]
    rows = {str(r[0]): r for r in coef["data"]}
    for term, label in (("(Intercept)", "Intercept (β₀)"), ("x", "Slope (β₁, x)")):
        est, se, _, p = ref[term]
        assert rows[label][1] == pytest.approx(est, rel=1e-9)
        assert rows[label][2] == pytest.approx(se, rel=1e-9)
        assert float(rows[label][4]) == pytest.approx(p, rel=1e-6)


def test_rubin_matches_the_textbook_formulas():
    q = np.array([1.0, 1.2, 0.9, 1.1])
    u = np.array([0.04, 0.05, 0.045, 0.05])
    r = mi_pool.rubin(q, u)
    b = q.var(ddof=1)
    t = u.mean() + (1 + 1 / 4) * b
    lam = (1 + 1 / 4) * b / t
    assert r["est"] == pytest.approx(q.mean())
    assert r["se"] == pytest.approx(np.sqrt(t))
    assert r["df"] == pytest.approx(3 / lam ** 2)


def test_tables_without_a_standard_error_show_median_and_range(imputed):
    manager, _, target = imputed
    out = analyze("pearson_correlation", target, {"x_col": "x", "y_col": "y"}, manager)
    titles = [str(b.get("title")) for b in out["blocks"] if b.get("type") == "table"]
    assert any("median and range over 5 imputations" in t for t in titles)
    text = " ".join(str(b.get("footnote", "")) for b in out["blocks"] if b.get("type") == "table")
    assert "Eekhout" in text


def test_the_imputation_number_cannot_be_analysed(imputed):
    manager, _, target = imputed
    out = analyze("one_sample_ttest", target, {"dv": "Imputation_"}, manager)
    assert out.get("title") == "Error" or "numbers the imputations" in str(out)


# --- the setting survives a project file -------------------------------------

def _strip_imputation(raw: bytes, drop_log: bool = False) -> bytes:
    """The same project as a version that did not save the imputation setting wrote it."""
    import io
    import json
    import zipfile

    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(raw)) as src, zipfile.ZipFile(out, "w") as dst:
        for name in src.namelist():
            data = src.read(name)
            if name.startswith("datasets/") and name.endswith(".json"):
                info = json.loads(data)
                info["state"].pop("imputation", None)
                if drop_log:
                    info["syntax"] = []
                data = json.dumps(info)
            dst.writestr(name, data)
    return out.getvalue()


def _tables(res):
    return [b["data"] for b in res["blocks"] if b.get("type") == "table"]


@pytest.mark.parametrize("old_file", [False, True])
def test_an_imputed_dataset_is_still_pooled_after_reopening_a_project(imputed, tmp_path, old_file):
    import project

    manager, _, target = imputed
    params = {"dv1": "post", "dv2": "y"}
    before = analyze("paired_ttest", target, params, manager)
    assert before["mi_pooled"]["m"] == 5
    raw = project.export_project(manager, [target])
    if old_file:
        raw = _strip_imputation(raw)
    other = DatasetManager(data_dir=str(tmp_path / "other"))
    opened = project.import_project(other, raw)
    new = opened["datasets"][target]
    assert other.get_state(new, "imputation") == "Imputation_"
    after = analyze("paired_ttest", new, params, other)
    assert after["mi_pooled"]["m"] == 5
    assert _tables(after) == _tables(before)
    # An old file says that the setting was put back; a new one has nothing to say.
    assert (len(opened["warnings"]) == 1) is old_file
    if old_file:
        assert new in opened["warnings"][0] and "multiply imputed" in opened["warnings"][0]


def test_an_old_file_that_cannot_be_recognised_warns_and_so_does_every_analysis(imputed, tmp_path):
    import project

    manager, _, target = imputed
    raw = _strip_imputation(project.export_project(manager, [target]), drop_log=True)
    other = DatasetManager(data_dir=str(tmp_path / "other"))
    opened = project.import_project(other, raw)
    new = opened["datasets"][target]
    assert not other.get_state(new, "imputation")
    assert "Imputation_" in opened["warnings"][0] and "separate cases" in opened["warnings"][0]
    res = analyze("paired_ttest", new, {"dv1": "post", "dv2": "y"}, other)
    assert any(b["type"] == "warning" and "Imputation_" in b["content"] for b in res["blocks"])
    # One run per imputation is a right way to use it, and a calculator does not read it.
    other.set_state(new, "split", "Imputation_")
    res = analyze("paired_ttest", new, {"dv1": "post", "dv2": "y"}, other)
    assert not any("separate cases" in str(b.get("content")) for b in res["blocks"])


def test_a_lost_imputation_column_is_an_error_not_an_ordinary_analysis(imputed):
    manager, _, target = imputed
    manager.transform(target, [{"op": "drop_columns", "columns": ["Imputation_"]}])
    res = analyze("paired_ttest", target, {"dv1": "post", "dv2": "y"}, manager)
    assert res["title"] == "Error" and "Imputation_" in res["blocks"][0]["content"]


def test_renaming_the_imputation_column_keeps_the_pooling(imputed):
    manager, _, target = imputed
    before = analyze("paired_ttest", target, {"dv1": "post", "dv2": "y"}, manager)
    analyze("prep_rename", target, {"rename_map": "Imputation_ = imp"}, manager)
    assert "imp" in manager._columns(target)
    after = analyze("paired_ttest", target, {"dv1": "post", "dv2": "y"}, manager)
    assert _tables(after) == _tables(before)
    manager.rollback(target)  # "Undo last prep" brings the old name back
    assert "Imputation_" in manager._columns(target)
    assert _tables(analyze("paired_ttest", target, {"dv1": "post", "dv2": "y"}, manager)) == _tables(before)


def test_one_imputed_copy_can_be_analysed_on_its_own(imputed):
    """Keep one copy, then delete the numbering: an ordinary dataset, as before."""
    manager, _, target = imputed
    manager.transform(target, [{"op": "filter", "expr": "Imputation_ = 1"},
                               {"op": "drop_columns", "columns": ["Imputation_"]}])
    res = analyze("paired_ttest", target, {"dv1": "post", "dv2": "y"}, manager)
    assert res["title"] != "Error" and "mi_pooled" not in res


# --- Split File on an imputed dataset: each group pooled over the imputations ----

def _mice_by_group(tmp_path, stacked: pd.DataFrame, split: str, formula: str, dfcom: str) -> dict:
    """mice::pool() of lm(formula) fitted to each imputation within each split group (the same
    imputations the app pooled), as {group: {term: (estimate, se, df, p)}}."""
    import json
    import subprocess

    stacked.to_csv(tmp_path / "stacked.csv", index=False)
    code = f'''
suppressMessages(library(mice))
d <- read.csv("stacked.csv", stringsAsFactors = FALSE)
out <- list()
for (g in sort(unique(d${split}))) {{
  fits <- lapply(sort(unique(d$Imputation_)), function(i) lm({formula}, data = d[d$Imputation_ == i & d${split} == g, ]))
  s <- summary(pool(as.mira(fits){dfcom}))
  out[[g]] <- lapply(seq_len(nrow(s)), function(k) list(term = as.character(s$term[k]), est = s$estimate[k],
                     se = s$std.error[k], df = s$df[k], p = s$p.value[k]))
}}
cat("RESULT", jsonlite::toJSON(out, digits = NA, auto_unbox = TRUE), "\\n")
'''
    (tmp_path / "pool.R").write_text(code, encoding="utf-8")
    run = subprocess.run([r_bridge.find_rscript(), "--vanilla", "pool.R"], cwd=tmp_path, capture_output=True,
                         text=True, timeout=900)
    assert run.returncode == 0, run.stderr[-3000:]
    raw = json.loads(next(x for x in run.stdout.splitlines() if x.startswith("RESULT"))[len("RESULT"):])
    return {g: {r["term"]: (r["est"], r["se"], r["df"], r["p"]) for r in rows} for g, rows in raw.items()}


def _group_tables(out: dict, split: str) -> dict:
    """{group value: [tables]} from the Split File headings of a result."""
    groups, current = {}, None
    for b in out["blocks"]:
        content = str(b.get("content", ""))
        if b.get("type") == "info" and content.startswith(f"**Split File: {split} = "):
            current = content.split(" = ", 1)[1].split("**")[0]
            groups[current] = []
        elif b.get("type") == "table" and current is not None:
            groups[current].append(b)
    return groups


@pytest.fixture()
def imputed_split(tmp_path):
    rng = np.random.default_rng(21)
    n = 240
    x = rng.normal(0, 1, n)
    s = np.where(rng.random(n) < 0.5, "north", "south")
    df = pd.DataFrame({"x": x, "y": 1 + np.where(s == "north", 0.5, 1.5) * x + rng.normal(0, 1, n), "s": s,
                       "g": np.where(rng.random(n) < 0.5, "a", "b")})
    df["post"] = df.y + np.where(s == "north", 0.3, 0.8) + rng.normal(0, 0.6, n)
    # A split variable with missing values, imputed too (related to s, not a copy of it).
    df["region"] = np.where(rng.random(n) < 0.8, df.s, np.where(df.s == "north", "south", "north"))
    df.loc[rng.choice(n, 60, replace=False), "x"] = np.nan
    df.loc[rng.choice(n, 40, replace=False), "post"] = np.nan
    df.loc[rng.choice(n, 30, replace=False), "region"] = np.nan
    df.to_csv(tmp_path / "d.csv", index=False)
    manager = DatasetManager(data_dir=str(tmp_path / "data"))
    ds = manager.import_file((tmp_path / "d.csv").read_bytes(), "d.csv")["id"]
    res = analyze("prep_multiple_imputation", ds,
                  {"variables": ["x", "y", "post", "s", "g", "region"], "m": 5, "seed": 4}, manager)
    assert res.get("title") != "Error", res
    target = next(d["id"] for d in manager.list_datasets() if str(d["id"]).endswith("_imputed"))
    return manager, target


@pytest.mark.parametrize("split", ["s", "region"])
def test_split_regression_is_pooled_per_group_as_mice_pools_it(imputed_split, tmp_path, split):
    """Each group's coefficients: Rubin's rules over the imputations, as mice::pool() with its default
    df (Barnard & Rubin, with the residual df of the first imputation's fit)."""
    manager, target = imputed_split
    manager.set_state(target, "split", split)
    out = analyze("multiple_linear_regression", target, {"dv": "y", "predictors": ["x"]}, manager)
    assert out.get("mi_pooled", {}).get("m") == 5, out
    ref = _mice_by_group(tmp_path, manager.get_df(target), split, "y ~ x", "")
    groups = _group_tables(out, split)
    assert sorted(groups) == sorted(ref)
    for g, tables in groups.items():
        coef = next(t for t in tables if t["title"].startswith("Regression Coefficients"))
        assert coef["title"].endswith("(pooled, Rubin's rules)"), coef["title"]
        rows = {str(r[0]): r for r in coef["data"]}
        for term, label in (("(Intercept)", "Intercept (β₀)"), ("x", "x")):
            est, se, df_, p = ref[g][term]
            _, e, s_, t, pv = rows[label]
            assert e == pytest.approx(est, rel=1e-9)
            assert s_ == pytest.approx(se, rel=1e-9)
            assert t == pytest.approx(est / se, rel=1e-9)
            assert pv == pytest.approx(p, rel=1e-6)


@pytest.mark.parametrize("split", ["s", "region"])
def test_split_paired_t_is_pooled_per_group_with_barnard_rubin_df(imputed_split, tmp_path, split):
    """The paired t-test table gives its complete-data df (n - 1), so the pooled df is Barnard &
    Rubin's (1999): mice::pool() of lm(post - y ~ 1), whose df.residual is n - 1."""
    manager, target = imputed_split
    manager.set_state(target, "split", split)
    out = analyze("paired_ttest", target, {"dv1": "post", "dv2": "y"}, manager)
    assert out.get("mi_pooled", {}).get("m") == 5, out
    ref = _mice_by_group(tmp_path, manager.get_df(target), split, "I(post - y) ~ 1", "")
    groups = _group_tables(out, split)
    assert sorted(groups) == sorted(ref)
    for g, tables in groups.items():
        test = next(t for t in tables if t["title"].startswith("Paired Samples Test"))
        assert "(pooled, Rubin's rules)" in test["title"]
        rows = {row[0]: row[1] for row in test["data"]}
        est, se, df_, p = ref[g]["(Intercept)"]
        assert float(rows["Mean difference"]) == pytest.approx(est, rel=1e-5)
        assert float(rows["SE of differences"]) == pytest.approx(se, rel=1e-5)
        assert float(rows["df"]) == pytest.approx(df_, rel=1e-3)
        assert float(rows["p-value"]) == pytest.approx(p, rel=1e-3)


def test_split_analyses_that_cannot_be_pooled_say_so_in_each_group(imputed_split):
    """Tables with no standard error are the median and range over the imputations, per group, as
    unsplit; none is shown as one imputation's table."""
    manager, target = imputed_split
    manager.set_state(target, "split", "s")
    out = analyze("pearson_correlation", target, {"x_col": "x", "y_col": "y"}, manager)
    groups = _group_tables(out, "s")
    assert sorted(groups) == ["north", "south"]
    for g, tables in groups.items():
        assert tables, g
        for t in tables:
            assert "median and range over 5 imputations" in t["title"], (g, t["title"])
            assert "differ between imputations" not in t["title"]
    text = " ".join(str(b.get("content", "")) for b in out["blocks"])
    assert text.count("**Multiple imputation:**") == 1
    assert "Split File by s: 2 groups" in text


def test_split_groups_are_counted_per_imputation(imputed_split):
    """With an imputed split variable, a group's size can differ between imputations; say so."""
    manager, target = imputed_split
    manager.set_state(target, "split", "region")
    out = analyze("paired_ttest", target, {"dv1": "post", "dv2": "y"}, manager)
    stacked = manager.get_df(target)
    sizes = stacked.groupby(["region", "Imputation_"]).size()
    for g in ("north", "south"):
        head = next(str(b["content"]) for b in out["blocks"]
                    if str(b.get("content", "")).startswith(f"**Split File: region = {g}**"))
        lo, hi = int(sizes[g].min()), int(sizes[g].max())
        assert (f"{lo:,} to {hi:,} cases" if lo != hi else f"{lo:,} cases") in head, head


# --- the new dataset keeps the source's definitions and settings --------------

def _source(tmp_path):
    rng = np.random.default_rng(11)
    n = 80
    x = rng.normal(0, 1, n)
    df = pd.DataFrame({"x": x, "y": 2 + x + rng.normal(0, 1, n), "g": np.where(np.arange(n) % 2, 1, 2),
                       "w": (np.arange(n) % 3 + 1).astype(float)})
    df.loc[rng.choice(n, 20, replace=False), "x"] = np.nan
    csv = tmp_path / "s.csv"
    df.to_csv(csv, index=False)
    manager = DatasetManager(data_dir=str(tmp_path / "data"))
    ds = manager.import_file(csv.read_bytes(), "s.csv")["id"]
    return manager, ds, manager.get_df(ds)


def _impute(manager, ds, name="s_mi"):
    res = analyze("prep_multiple_imputation", ds,
                  {"variables": ["x", "y"], "m": 3, "seed": 5, "new_dataset_name": name}, manager)
    assert res.get("title") != "Error", res
    return name, res


def test_the_imputed_dataset_keeps_the_variable_definitions(tmp_path):
    manager, ds, _ = _source(tmp_path)
    manager.update_variables(ds, [
        {"name": "x", "label": "Exposure score", "measure": "scale", "user_missing": [{"lo": -99}]},
        {"name": "g", "label": "Group", "measure": "nominal", "value_labels": {"1": "Control", "2": "Treated"}}])
    target, _ = _impute(manager, ds)
    before, after = manager.variable_metadata(ds), manager.variable_metadata(target)
    for col in ("x", "y", "g", "w"):
        assert after[col] == before[col], col
    assert manager.user_missing(target) == manager.user_missing(ds)
    assert after["Imputation_"]["label"] == "Imputation number"


def test_select_cases_imputes_only_the_selected_cases(tmp_path):
    manager, ds, df = _source(tmp_path)
    manager.set_state(ds, "select", "g = 1")
    target, res = _impute(manager, ds)
    stacked = manager.get_df(target)
    assert len(stacked) == 3 * int((df.g == 1).sum())
    assert set(stacked.g) == {1}
    assert not manager.get_state(target, "select")
    assert any("Select Cases" in str(b.get("content")) for b in res["blocks"])


def test_weight_cases_carries_over_to_the_imputed_dataset(tmp_path):
    manager, ds, df = _source(tmp_path)
    manager.set_state(ds, "weight", "w")
    target, res = _impute(manager, ds)
    assert manager.get_state(target, "weight") == "w"
    assert manager.get_state(target, "imputation") == "Imputation_"
    assert any("Weight Cases by w" in str(b.get("content")) for b in res["blocks"])
    out = analyze("one_sample_ttest", target, {"dv": "y"}, manager)
    assert out["mi_pooled"]["m"] == 3
    stats_table = next(b for b in out["blocks"] if str(b.get("title", "")).startswith("One-Sample Statistics"))
    assert int(dict(stats_table["data"])["n"]) == int(df.w.sum())  # weighted cases in each imputation


def test_split_file_carries_over_and_each_group_is_pooled(tmp_path):
    manager, ds, df = _source(tmp_path)
    manager.set_state(ds, "split", "g")
    target, res = _impute(manager, ds)
    assert manager.get_state(target, "split") == "g"
    assert any("Split File by g carries over" in str(b.get("content")) for b in res["blocks"])
    out = analyze("one_sample_ttest", target, {"dv": "y"}, manager)
    assert out["mi_pooled"]["m"] == 3
    heads = [str(b["content"]) for b in out["blocks"] if str(b.get("content", "")).startswith("**Split File: g = ")]
    assert [h.split("**")[1] for h in heads] == ["Split File: g = 1", "Split File: g = 2"]
