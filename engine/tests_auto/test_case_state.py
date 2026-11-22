"""Select Cases, Weight Cases and Split File (case_state.py), through the engine.

Each setting must give what running the analysis on the matching rows by hand
gives: the selected rows, the rows repeated by their weights, or each group.
"""

import numpy as np
import pandas as pd
import pytest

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
