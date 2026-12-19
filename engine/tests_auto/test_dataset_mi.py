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


def test_split_file_is_not_carried_over_and_the_result_says_so(tmp_path):
    manager, ds, _ = _source(tmp_path)
    manager.set_state(ds, "split", "g")
    target, res = _impute(manager, ds)
    assert not manager.get_state(target, "split")
    assert any("Split File by g is not set" in str(b.get("content")) for b in res["blocks"])
