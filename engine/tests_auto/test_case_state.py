"""Select Cases, Weight Cases and Split File (case_state.py), through the engine.

Each setting must give what running the analysis on the matching rows by hand
gives: the selected rows, the rows repeated by their weights, or each group.
"""

import numpy as np
import pandas as pd
import pytest

import analyzer
import r_bridge
from analyzer import analyze
from datasets import DatasetManager

pytestmark = pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime not available")


def _stats(res):
    """The one-sample t-test's n, mean and t."""
    tables = {b.get("title"): {r[0]: r[1] for r in b["data"]} for b in res["blocks"] if b.get("type") == "table"}
    return tables["One-Sample Statistics"]["n"], tables["One-Sample Statistics"]["Mean"], tables["One-Sample t-Test"]["t"]


def _data():
    rng = np.random.default_rng(3)
    n = 60
    return pd.DataFrame({"y": rng.normal(2, 1, n).round(3), "x": rng.normal(0, 1, n).round(3),
                         "sex": np.where(np.arange(n) % 3 == 0, "F", "M"),
                         "site": np.where(np.arange(n) < 25, "north", "south"),
                         "count": (np.arange(n) % 4).astype(float), "frac": np.linspace(0.5, 2, n)})


@pytest.fixture()
def engine(tmp_path):
    analyzer._RESULT_CACHE.clear()  # every test makes a dataset with the same id, version and settings
    df = _data()
    csv = tmp_path / "d.csv"
    df.to_csv(csv, index=False)
    manager = DatasetManager(data_dir=str(tmp_path / "data"))
    dataset_id = manager.import_file(csv.read_bytes(), "d.csv")["id"]
    return manager, dataset_id, manager.get_df(dataset_id)


def _ttest(df):
    from scipy import stats

    y = df.y.to_numpy()
    return len(y), y.mean(), stats.ttest_1samp(y, 0).statistic


def test_select_cases_runs_on_the_selected_rows_and_keeps_the_others(engine):
    manager, ds, df = engine
    res = analyze("prep_select_cases", ds, {"expr": "sex = 'F' AND x > -1"}, manager)
    assert "cases where" in res["blocks"][0]["content"]
    out = analyze("one_sample_ttest", ds, {"dv": "y"}, manager)
    n, mean, t = _stats(out)
    expect = _ttest(df[(df.sex == "F") & (df.x > -1)])
    assert int(n) == expect[0] and mean == pytest.approx(expect[1]) and t == pytest.approx(expect[2])
    assert out["blocks"][0]["content"].startswith("Select Cases: sex = 'F' AND x > -1")
    assert len(manager.get_df(ds)) == 60  # nothing deleted
    analyze("prep_select_cases", ds, {"expr": ""}, manager)
    assert int(_stats(analyze("one_sample_ttest", ds, {"dv": "y"}, manager))[0]) == 60


def test_weight_cases_counts_each_row_as_its_weight(engine):
    manager, ds, df = engine
    analyze("prep_weight", ds, {"column": "count"}, manager)
    out = analyze("one_sample_ttest", ds, {"dv": "y"}, manager)
    repeated = df.loc[df.index.repeat(df["count"].astype(int))]
    n, mean, t = _stats(out)
    expect = _ttest(repeated)
    assert int(n) == expect[0] and mean == pytest.approx(expect[1]) and t == pytest.approx(expect[2])
    assert "rows with a missing, zero or negative weight left out" in out["blocks"][0]["content"]


def test_fractional_frequency_weights_are_refused(engine):
    manager, ds, _ = engine
    analyze("prep_weight", ds, {"column": "frac"}, manager)
    out = analyze("one_sample_ttest", ds, {"dv": "y"}, manager)
    assert "needs whole numbers" in out["blocks"][0]["content"]


def test_split_file_runs_each_group(engine):
    manager, ds, df = engine
    analyze("prep_split_file", ds, {"group": ["sex", "site"]}, manager)
    out = analyze("one_sample_ttest", ds, {"dv": "y"}, manager)
    headings = [b["content"] for b in out["blocks"] if str(b.get("content", "")).startswith("**Split File:")]
    assert headings[0].startswith("**Split File: sex = F, site = north**")
    assert len(headings) == 4
    tables = [b for b in out["blocks"] if b.get("title") == "One-Sample Statistics"]
    for (sex, site), table in zip([("F", "north"), ("F", "south"), ("M", "north"), ("M", "south")], tables):
        sub = df[(df.sex == sex) & (df.site == site)]
        assert {r[0]: r[1] for r in table["data"]}["Mean"] == pytest.approx(sub.y.mean())


def test_split_and_select_put_saved_values_on_their_own_rows(engine):
    manager, ds, df = engine
    analyze("prep_select_cases", ds, {"expr": "x > -1.5"}, manager)
    analyze("prep_split_file", ds, {"group": ["sex"]}, manager)
    out = analyze("r_linear_model", ds, {"dv": "y", "covariates": ["x"], "save_fitted": True}, manager)
    assert out["dataset_changed"] is True
    after = manager.get_df(ds)
    for sex in ("F", "M"):
        rows = (df.sex == sex) & (df.x > -1.5)
        b = np.polyfit(df.x[rows], df.y[rows], 1)
        assert after.loc[rows, "PRE_1"].to_numpy() == pytest.approx(np.polyval(b, df.x[rows]), rel=1e-9)
    assert after.loc[df.x <= -1.5, "PRE_1"].isna().all()


def test_weighted_runs_do_not_save_per_row_values(engine):
    manager, ds, _ = engine
    analyze("prep_weight", ds, {"column": "count"}, manager)
    out = analyze("r_linear_model", ds, {"dv": "y", "covariates": ["x"], "save_fitted": True}, manager)
    assert not out.get("dataset_changed")
    assert any("Nothing was saved" in str(b.get("content", "")) for b in out["blocks"])


def test_changing_a_setting_is_not_served_from_the_cache(engine):
    manager, ds, _ = engine
    first = analyze("one_sample_ttest", ds, {"dv": "y"}, manager)
    analyze("prep_select_cases", ds, {"expr": "sex = 'M'"}, manager)
    second = analyze("one_sample_ttest", ds, {"dv": "y"}, manager)
    assert not second.get("cached") and _stats(first)[0] != _stats(second)[0]


def test_a_bad_condition_is_refused_and_unsafe_sql_is_blocked(engine):
    manager, ds, _ = engine
    assert "could not use the condition" in analyze("prep_select_cases", ds, {"expr": "nosuch > 1"}, manager)["blocks"][0]["content"]
    bad = analyze("prep_select_cases", ds, {"expr": "1=1) UNION SELECT * FROM run_history --"}, manager)
    assert bad["blocks"][0]["type"] == "error"


# --- pipelines: a data step runs on a copy, which keeps the settings ---------

STEP = {"kind": "prep", "test_id": "prep_compute", "params": {"column": "z", "expr": "y * 2"}}
TTEST = {"kind": "analysis", "test_id": "one_sample_ttest", "params": {"dv": "y"}}


def _pipe(manager, ds, *steps):
    import pipelines

    return pipelines.run_pipeline({"dataset_id": ds, "steps": list(steps)}, manager)


def _tables(res):
    return [b["data"] for b in res["blocks"] if b.get("type") == "table"]


@pytest.mark.parametrize("key,value", [("select", "sex = 'F'"), ("weight", "count"), ("split", "site")])
def test_a_data_step_first_does_not_lose_a_case_setting(engine, key, value):
    manager, ds, _ = engine
    plain = _tables(analyze("one_sample_ttest", ds, {"dv": "y"}, manager))
    manager.set_state(ds, key, value)
    direct = _tables(analyze("one_sample_ttest", ds, {"dv": "y"}, manager))
    assert direct != plain
    out = _pipe(manager, ds, STEP, TTEST)
    assert out["summary"]["ok"] == 2, out
    assert out["working_dataset_id"] != ds
    assert _tables(out["results"][1]) == direct


def test_a_data_step_first_keeps_user_missing_codes(engine):
    manager, ds, df = engine
    code = float(df.y.iloc[0])
    manager.update_variables(ds, [{"name": "y", "user_missing": [{"lo": code}]}])
    direct = analyze("one_sample_ttest", ds, {"dv": "y"}, manager)
    assert int(_stats(direct)[0]) == int((df.y != code).sum()) < len(df)
    out = _pipe(manager, ds, STEP, TTEST)
    assert _tables(out["results"][1]) == _tables(direct)


def test_a_data_step_first_keeps_the_imputation_setting(tmp_path):
    rng = np.random.default_rng(4)
    one = pd.DataFrame({"y": rng.normal(1, 1, 30)})
    stacked = pd.concat([one.assign(Imputation_=i, y=one.y + i / 50) for i in (1, 2, 3)], ignore_index=True)
    manager = DatasetManager(data_dir=str(tmp_path / "data"))
    ds = manager.register_dataframe(stacked, "imp")
    manager.set_state(ds, "imputation", "Imputation_")
    direct = analyze("one_sample_ttest", ds, {"dv": "y"}, manager)
    assert direct["mi_pooled"]["m"] == 3
    out = _pipe(manager, ds, STEP, TTEST)
    assert _tables(out["results"][1]) == _tables(direct)
    gone = _pipe(manager, ds, {"kind": "prep", "test_id": "prep_drop_vars", "params": {"columns": ["Imputation_"]}},
                 TTEST)
    assert not gone["results"][1]["ok"] and "Imputation_" in gone["results"][1]["error"]


@pytest.mark.parametrize("key,value,column", [
    ("select", "sex = 'F'", "sex"), ("weight", "count", "count"), ("split", "site", "site")])
@pytest.mark.parametrize("how", ["drop", "rename"])
def test_a_step_that_removes_or_renames_a_settings_column_stops_the_analysis(engine, key, value, column, how):
    manager, ds, _ = engine
    manager.set_state(ds, key, value)
    step = ({"kind": "prep", "test_id": "prep_drop_vars", "params": {"columns": [column]}} if how == "drop" else
            {"kind": "prep", "test_id": "prep_rename", "params": {"rename_map": f"{column} = other"}})
    out = _pipe(manager, ds, step, TTEST)
    assert out["results"][0]["ok"] and not out["results"][1]["ok"]
    assert column in out["results"][1]["error"]
    assert manager.get_state(ds, key) == value  # the source keeps its setting


def test_a_copy_has_its_own_settings(engine):
    manager, ds, _ = engine
    manager.set_state(ds, "select", "sex = 'F'")
    copy = manager.clone_dataset(ds, "copy")
    manager.set_state(copy, "select", "")
    assert manager.get_state(ds, "select") == "sex = 'F'"


# --- scripts: analyze() on the dataset honours its settings -------------------

def _script(source):
    return {"kind": "script", "language": "python", "source": source}


SCRIPT_TTEST = _script("analyze('one_sample_ttest', dv='y')")


@pytest.mark.parametrize("key,value", [("select", "sex = 'F'"), ("weight", "count"), ("split", "site")])
@pytest.mark.parametrize("source", [
    "analyze('one_sample_ttest', dv='y')",
    "analyze('one_sample_ttest', data=data, dv='y')",
])
def test_a_script_step_analyses_under_the_case_settings(engine, key, value, source):
    manager, ds, _ = engine
    manager.set_state(ds, key, value)
    direct = _tables(analyze("one_sample_ttest", ds, {"dv": "y"}, manager))
    for steps in ([_script(source)], [STEP, _script(source)]):
        out = _pipe(manager, ds, *steps)
        assert out["summary"]["ok"] == len(steps), out
        assert _tables(out["results"][-1]) == direct


def test_a_script_step_pools_an_imputed_dataset(tmp_path):
    rng = np.random.default_rng(4)
    one = pd.DataFrame({"y": rng.normal(1, 1, 30)})
    stacked = pd.concat([one.assign(Imputation_=i, y=one.y + i / 50) for i in (1, 2, 3)], ignore_index=True)
    manager = DatasetManager(data_dir=str(tmp_path / "data"))
    ds = manager.register_dataframe(stacked, "imp")
    manager.set_state(ds, "imputation", "Imputation_")
    direct = analyze("one_sample_ttest", ds, {"dv": "y"}, manager)
    out = _pipe(manager, ds, SCRIPT_TTEST)
    assert out["summary"]["ok"] == 1, out
    assert _tables(out["results"][0]) == _tables(direct)


def test_a_frame_the_script_made_is_analysed_as_given_and_says_so(engine):
    manager, ds, df = engine
    manager.set_state(ds, "select", "sex = 'F'")
    out = _pipe(manager, ds, _script("analyze('one_sample_ttest', data=data[data.x > 0], dv='y')"))
    res = out["results"][0]
    assert res["ok"], res
    n, _, _ = _stats(res)
    assert int(n) == int((df.x > 0).sum())
    assert any("Select Cases" in str(b.get("content")) and "not applied" in str(b.get("content"))
               for b in res["blocks"])


def test_a_script_sees_the_case_settings(engine):
    manager, ds, df = engine
    manager.set_state(ds, "select", "sex = 'F'")
    manager.set_state(ds, "weight", "count")
    out = _pipe(manager, ds, _script(
        "print(case_settings['select'], case_settings['weight'], sum(case_settings['selected']))"))
    assert out["results"][0]["ok"], out
    assert out["results"][0]["stdout"].split() == ["sex", "=", "'F'", "count", str(int((df.sex == "F").sum()))]
